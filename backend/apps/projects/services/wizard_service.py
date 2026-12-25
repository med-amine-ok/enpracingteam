"""
ProjectWizardService — dual-path Project Creation Wizard engine.

Supports two strictly isolated workflows (project_type locked to workflow_type):
  - Workflow A (Club Project, 4 data steps + review):
      basics -> org_structure -> roles -> members_assignments -> validate/commit
      • Locked to project_type='club', hierarchy_role=None, optional related_technical_project.
  - Workflow B (Technical Project, 6 data steps + review):
      basics -> org_structure -> child_departments -> subsystems
      -> roles -> members_assignments -> validate/commit
      • Locked to project_type='technical', explicit Program or Part hierarchy
        (with mandatory parent Program for Part, auto-locking Step 2 to the parent Program's team,
        and full support for executable Programs owning departments & subsystems directly).
      • Supports BOTH 'Use existing org unit' and 'Create new org unit' end-to-end with
        automatic downstream stale-state pruning.

Guarantees:
  - Resumable JSONB staging (`ProjectWizardDraft`) with optimistic locking (`version`, 409 on conflict).
  - Strict cross-step read-only dry-run validation (`/validate/`) returning machine-readable
    `{step_key, item_ref, field, message}` pointers, warnings, creation_summary, and full `preview_tree`.
  - Structural verifications + early Charter Art. 13/14 checks. A Program needs its Team Lead, an active
    project its manager, a new department of a Part (or a new club pole) its head and a member. Everything
    else (departments, subsystems, members) can be added after the launch and only gives a warning.
  - A Program always creates its own unit; a Part uses its Program's unit, season and departments. The heads
    and admins of the departments it chooses are taken as they are, and its subsystems are its own.
  - Open to everyone who may create a project, within the same limits (`_check_creator_limits`).
  - Deterministic temp-ID resolution (`tmp-org-*`, `tmp-lc-*`, `tmp-sub-*`, `tmp-clone-sub-*`,
    `tmp-role-*`, `tmp-mem-*`).
  - Single `@transaction.atomic` commit (`/commit/`) with `SELECT ... FOR UPDATE` on the draft,
    Subsystems created BEFORE Roles so subsystem-scoped roles resolve cleanly, idempotent
    double-commit (`200 OK`), and `transaction.on_commit()` welcome emails.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Any

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied, ValidationError as DRFValidationError

from apps.communication.models import Notification, NotificationKind
from apps.members.access import is_club_system_admin
from apps.members.models import (
    CLUB_UNIT_TYPES,
    PREPARATORY_LEVELS,
    Member,
    MemberLevel,
    MemberRoleType,
    MemberStatus,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
    RoleScopeLevel,
)
from apps.members.rules import BUSINESS_UNIT, MEDIA_UNIT, PROJECT_UNIT, unit_codes_up
from apps.members.services import (
    GroupSyncService,
    MemberService,
    MembershipService,
    OrgUnitService,
    RoleService,
)
from apps.members.services.group_sync_service import (
    PREDEFINED_PERMISSION_GROUPS,
    RANKING_GROUPS,
    ROLE_TYPE_TO_GROUP,
)
from apps.members.services.org_unit_service import ALLOWED_PARENT_TYPES
from apps.projects.models import (
    Project,
    ProjectHierarchyRole,
    ProjectMember,
    ProjectMemberScope,
    ProjectStatus,
    ProjectType,
    ProjectWizardDraft,
    WizardDraftStatus,
    WizardWorkflowType,
)
from apps.projects.services.project_member_service import ProjectMemberService, _notify_project_member
from apps.projects.services.project_service import ProjectService
from apps.subsystems.models import (
    LifecycleStep,
    MemberLevel as SubsystemMemberLevel,
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
)
from apps.subsystems.services import LifecycleService, MemberSubsystemService, SubsystemService
from apps.task_management.models import ProjectDepartment, Season

MAX_SUBSYSTEM_DEPTH = 3

PROGRAM_TEAM_BOARD_TEMP_ID = "tmp-org-team-board"
PROGRAM_TEAM_LEAD_ROLE_TEMP_ID = "tmp-role-team-lead"
PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID = "tmp-role-team-manager"

CLUB_WORKFLOW_STEPS: tuple[str, ...] = (
    "basics",
    "org_structure",
    "roles",
    "members_assignments",
)
TECHNICAL_WORKFLOW_STEPS: tuple[str, ...] = (
    "basics",
    "org_structure",
    "child_departments",
    "subsystems",
    "roles",
    "members_assignments",
)
# Legacy step keys still accepted for backward compatibility with older drafts/clients.
LEGACY_ASSIGNMENT_STEP_KEYS: frozenset[str] = frozenset({"roster", "assignments"})

WORKFLOW_STEPS_BY_TYPE: dict[str, tuple[str, ...]] = {
    WizardWorkflowType.CLUB: CLUB_WORKFLOW_STEPS,
    WizardWorkflowType.TECHNICAL: TECHNICAL_WORKFLOW_STEPS,
}
WIZARD_ALLOWED_TARGET_STATUSES: frozenset[str] = frozenset(
    {ProjectStatus.PLANNED, ProjectStatus.ACTIVE}
)

GROUP_TO_DEFAULT_ROLE_TYPE: dict[str, str] = {
    "Admins": MemberRoleType.ADMIN,
    "Department Heads": MemberRoleType.HEAD_OF_DEPARTMENT,
    "Project Managers": MemberRoleType.HEAD_OF_DEPARTMENT,
    "Members": MemberRoleType.MEMBER,
}


def _team_board_has_no_head(unit_name: str) -> str:
    return _("“%(unit)s” is led by its Team Lead: it has no head of department.") % {"unit": unit_name}


def _role_not_on_subsystem() -> str:
    return _("A role belongs to a department, never to a subsystem.")


class WizardConflictError(Exception):
    """Raised on optimistic lock version mismatch or conflicting idempotency key (HTTP 409)."""

    def __init__(self, detail: str, *, current_version: int | None = None, extra: dict | None = None):
        super().__init__(detail)
        self.detail = detail
        self.current_version = current_version
        self.extra = extra or {}


class WizardValidationFailedError(Exception):
    """Raised when dry-run validation fails prior to atomic commit (HTTP 400)."""

    def __init__(self, validation_result: dict):
        super().__init__("Wizard draft validation failed.")
        self.validation_result = validation_result


def _parse_iso_date(raw: Any) -> tuple[date | None, str | None]:
    if raw is None or raw == "":
        return None, None
    if isinstance(raw, date):
        return raw, None
    if not isinstance(raw, str):
        return None, "Expected ISO date string (YYYY-MM-DD)."
    try:
        return date.fromisoformat(raw.strip()), None
    except ValueError:
        return None, f"Invalid date '{raw}'. Expected YYYY-MM-DD."


def _is_temp_id(ref: Any, prefix: str) -> bool:
    return isinstance(ref, str) and ref.startswith(prefix) and len(ref) > len(prefix)


def _as_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, str) and val.strip().isdigit():
        return int(val.strip())
    return None


def _norm_ref(val: Any) -> int | str | None:
    if val is None or val == "":
        return None
    ival = _as_int(val)
    if ival is not None:
        return ival
    if isinstance(val, str):
        cleaned = val.strip()
        return cleaned or None
    return None


def creation_rights(actor: Member) -> dict[str, Any]:
    """What this member may create with the wizard (same people and limits as `WorkAccess.can_create_project`)."""
    from apps.members.access import MemberAdding
    from apps.projects.access import WorkAccess

    access = WorkAccess(actor)
    is_admin = is_club_system_admin(actor)
    leads_team = bool(access.ctx.team_admin_root_ids)
    return {
        "can_create_programs": is_admin,
        "can_create_parts": is_admin or leads_team,
        "can_create_club_projects": is_admin or bool(access.ctx.club_headed_unit_ids),
        "can_create_units": is_admin,
        "can_create_roles": is_admin,
        "can_name_manager": is_admin or leads_team,
        "unit_ids": sorted(access.project_unit_ids()),
        "member_unit_ids": sorted(MemberAdding(actor).unit_ids),
        "assignable_role_ids": sorted(MemberAdding(actor).roles().values_list("id", flat=True)),
    }


def can_use_wizard(actor: Member) -> bool:
    from apps.projects.access import WorkAccess

    return is_club_system_admin(actor) or WorkAccess(actor).can_create_project()


def _check_creator_limits(
    actor: Member,
    *,
    add_err,
    is_tech: bool,
    is_part: bool,
    mode: str,
    owning_unit: OrgUnit | None,
    org_step: dict,
    roles_step: dict,
    assignments: dict[str, Any],
    step_key: str,
    names_manager: bool,
) -> None:
    """
    A leader who is not a club admin creates Parts in the technical team they manage, or club projects in the
    units they lead, and only gives the roles they may already give in the "Add a member" form.
    """
    rights = creation_rights(actor)
    if is_tech and not is_part:
        add_err("basics", "hierarchy_role", _("Only the club admins create Programs."))
    if mode == "new" or org_step.get("new_child_poles"):
        add_err("org_structure", "mode", _("Only the club admins create a new unit for a project."))
    elif owning_unit is not None and owning_unit.id not in rights["unit_ids"]:
        add_err(
            "org_structure",
            "existing_org_unit_id",
            _("You may only create projects for a unit you lead."),
        )
    if roles_step.get("new_roles"):
        add_err("roles", "new_roles", _("Only the club admins create new roles."))
    if names_manager and not (is_tech and rights["can_name_manager"]):
        add_err(step_key, "project_manager_ref", _("Only club admins name a project manager."))

    units, role_ids = set(rights["member_unit_ids"]), set(rights["assignable_role_ids"])
    for row in [*assignments["org_memberships"], *assignments["project_members"]]:
        if not isinstance(row, dict):
            continue
        member_id, unit_id, role_id = (_as_int(row.get(k)) for k in ("member_ref", "org_unit_ref", "role_ref"))
        if member_id is not None and unit_id is not None and role_id is not None and Membership.objects.filter(
            member_id=member_id, org_unit_id=unit_id, role_id=role_id, end_date__isnull=True
        ).exists():
            continue  # Already theirs: the project only takes them as they are.
        if unit_id is not None and unit_id not in units:
            add_err(step_key, "org_unit_ref", _("You may only add members to a unit you lead."))
        if row.get("role_ref") is not None and role_id not in role_ids:
            add_err(step_key, "role_ref", _("You may not give this role."))


def _global_lifecycle_steps() -> list[LifecycleStep]:
    return LifecycleService.default_template_steps()


def _normalize_basics_classification(
    basics: dict,
    *,
    workflow_type: str,
) -> tuple[str, str | None]:
    """
    Resolve `(project_type, hierarchy_role)` from wizard `basics`.
    `project_type` preserves any explicit invalid value so validation can reject attempts
    to switch a locked draft workflow; defaults to `workflow_type` when omitted.
    For Club drafts, `hierarchy_role` defaults to `None` (preserving explicit non-empty invalid
    values so validation rejects them). For Technical drafts, defaults to `'part'` if
    `parent_project_id` is set, otherwise `'program'`.
    """
    raw_type = (basics.get("project_type") or "").strip()
    legacy_cat = (basics.get("category") or "").strip()
    legacy_kind = (basics.get("project_kind") or "").strip()

    if raw_type:
        project_type = raw_type
    elif legacy_cat == "club_project" or legacy_kind == "club":
        project_type = ProjectType.CLUB
    elif legacy_cat in ("formula_student", "ic", "ev", "complementary_competition") or legacy_kind in (
        "technical_program",
        "technical_part",
        "technical_standalone",
    ):
        project_type = ProjectType.TECHNICAL
    else:
        project_type = (
            ProjectType.TECHNICAL
            if workflow_type == WizardWorkflowType.TECHNICAL
            else ProjectType.CLUB
        )

    raw_role_val = basics.get("hierarchy_role")
    raw_role = raw_role_val.strip() if isinstance(raw_role_val, str) else (
        str(raw_role_val).strip() if raw_role_val is not None else ""
    )
    has_parent = _as_int(basics.get("parent_project_id")) is not None
    if workflow_type == WizardWorkflowType.CLUB:
        hierarchy_role: str | None = raw_role if raw_role else None
    elif raw_role:
        hierarchy_role = raw_role
    elif legacy_kind == "technical_program" or legacy_cat == "formula_student":
        hierarchy_role = ProjectHierarchyRole.PROGRAM
    elif has_parent:
        hierarchy_role = ProjectHierarchyRole.PART
    else:
        hierarchy_role = ProjectHierarchyRole.PROGRAM

    return project_type, hierarchy_role


def _extract_members_and_assignments(payload: dict) -> dict[str, Any]:
    """
    Read unified `members_assignments` step data, falling back seamlessly to legacy
    `roster` + `assignments` steps so older drafts and API clients stay 100% compatible.
    """
    unified = payload.get("members_assignments")
    if isinstance(unified, dict) and unified:
        return {
            "step_key": "members_assignments",
            "existing_member_ids": list(unified.get("existing_member_ids") or []),
            "import_from_org_unit_ids": list(unified.get("import_from_org_unit_ids") or []),
            "new_members": list(unified.get("new_members") or []),
            "project_manager_ref": unified.get("project_manager_ref"),
            "project_manager_role_ref": unified.get("project_manager_role_ref"),
            "org_memberships": list(unified.get("org_memberships") or []),
            "project_members": list(unified.get("project_members") or []),
            "subsystem_assignments": list(unified.get("subsystem_assignments") or []),
        }

    roster = payload.get("roster") or {}
    assign = payload.get("assignments") or {}
    has_legacy = bool(roster or assign)
    return {
        "step_key": "assignments" if has_legacy else "members_assignments",
        "roster_step_key": "roster" if has_legacy else "members_assignments",
        "existing_member_ids": list(roster.get("existing_member_ids") or []),
        "import_from_org_unit_ids": list(roster.get("import_from_org_unit_ids") or []),
        "new_members": list(roster.get("new_members") or []),
        "project_manager_ref": assign.get("project_manager_ref"),
        "project_manager_role_ref": assign.get("project_manager_role_ref"),
        "org_memberships": list(assign.get("org_memberships") or []),
        "project_members": list(assign.get("project_members") or []),
        "subsystem_assignments": list(assign.get("subsystem_assignments") or []),
    }


def _is_staged_team_board_dept(dspec: Any) -> bool:
    return isinstance(dspec, dict) and (
        bool(dspec.get("is_team_board"))
        or (dspec.get("temp_id") or "").strip() == PROGRAM_TEAM_BOARD_TEMP_ID
    )


def _is_staged_team_lead_role(rspec: Any) -> bool:
    return isinstance(rspec, dict) and (
        bool(rspec.get("is_team_board_lead"))
        or (rspec.get("temp_id") or "").strip() == PROGRAM_TEAM_LEAD_ROLE_TEMP_ID
    )


def _is_staged_team_manager_role(rspec: Any) -> bool:
    return isinstance(rspec, dict) and (
        bool(rspec.get("is_team_board_manager"))
        or (rspec.get("temp_id") or "").strip() == PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID
    )


def _ensure_program_team_board_in_payload(
    payload: dict,
    workflow_type: str,
    *,
    seed_optional_team_manager: bool = False,
) -> dict:
    """
    Backend source-of-truth initializer for Technical Programs:
      - Automatically ensures every Technical Program has a mandatory Team Board department
        and its predefined Team Lead (mandatory) + optional Team Manager roles (resolved
        dynamically from `ProjectService.resolve_team_board_config()`).
      - When switching a Technical draft to `part`, cleanly strips auto-seeded Program Team Board
        placeholders so Part projects stay unaffected.
    """
    if workflow_type != WizardWorkflowType.TECHNICAL:
        return payload

    basics = payload.get("basics") or {}
    _ptype, hierarchy_role = _normalize_basics_classification(basics, workflow_type=workflow_type)

    if hierarchy_role != ProjectHierarchyRole.PROGRAM:
        child_depts = payload.get("child_departments")
        if isinstance(child_depts, dict) and isinstance(child_depts.get("new_departments"), list):
            child_depts["new_departments"] = [
                d for d in child_depts["new_departments"] if not _is_staged_team_board_dept(d)
            ]
        roles_step = payload.get("roles")
        if isinstance(roles_step, dict) and isinstance(roles_step.get("new_roles"), list):
            roles_step["new_roles"] = [
                r
                for r in roles_step["new_roles"]
                if not (_is_staged_team_lead_role(r) or _is_staged_team_manager_role(r))
            ]
        return payload

    cfg = ProjectService.resolve_team_board_config()
    dept_cfg = cfg["department"]
    lead_cfg = cfg["team_lead_role"]
    mgr_cfg = cfg["team_manager_role"]

    org_step = payload.get("org_structure") or {}
    mode = (org_step.get("mode") or "").strip().lower()
    owning_existing = None
    if mode == "existing":
        ex_id = _as_int(org_step.get("existing_org_unit_id"))
        if ex_id is not None:
            owning_existing = OrgUnit.objects.filter(pk=ex_id, is_active=True).first()

    existing_board = (
        ProjectService.find_team_board(owning_existing)
        if owning_existing is not None
        else None
    )

    child_depts = payload.setdefault("child_departments", {})
    if not isinstance(child_depts, dict):
        child_depts = {}
        payload["child_departments"] = child_depts
    existing_ids = list(child_depts.get("existing_org_unit_ids") or [])
    new_depts = list(child_depts.get("new_departments") or [])

    roles_step = payload.get("roles")
    roles_was_empty = not isinstance(roles_step, dict) or (
        not roles_step.get("new_roles") and not roles_step.get("selected_roles")
    )
    if not isinstance(roles_step, dict):
        roles_step = {}
        payload["roles"] = roles_step
    new_roles = list(roles_step.get("new_roles") or [])

    if existing_board is not None:
        # Existing technical team already has a canonical Team Board (e.g. fs-team-board):
        # auto-include it and drop any placeholder new Team Board entries.
        if existing_board.id not in existing_ids:
            existing_ids.insert(0, existing_board.id)
        new_depts = [d for d in new_depts if not _is_staged_team_board_dept(d)]
        new_roles = [
            r
            for r in new_roles
            if not (_is_staged_team_lead_role(r) or _is_staged_team_manager_role(r))
        ]
        child_depts["existing_org_unit_ids"] = existing_ids
        child_depts["new_departments"] = new_depts
        roles_step["new_roles"] = new_roles
        return payload

    # New Technical Program (or existing technical team without a Team Board yet):
    # guarantee mandatory Team Board department + mandatory Team Lead role (+ optional Team Manager).
    board_entry = next((d for d in new_depts if _is_staged_team_board_dept(d)), None)
    if board_entry is None:
        board_entry = {
            "temp_id": PROGRAM_TEAM_BOARD_TEMP_ID,
            "name": dept_cfg["name"],
            "short_name": dept_cfg["short_name"],
            "type": OrgUnitType.TECHNICAL_DEPARTMENT,
            "is_team_board": True,
        }
        new_depts.insert(0, board_entry)
    else:
        board_entry["temp_id"] = (board_entry.get("temp_id") or PROGRAM_TEAM_BOARD_TEMP_ID).strip()
        board_entry["name"] = (board_entry.get("name") or dept_cfg["name"]).strip()
        board_entry["short_name"] = (board_entry.get("short_name") or dept_cfg["short_name"]).strip()
        board_entry["type"] = OrgUnitType.TECHNICAL_DEPARTMENT
        board_entry["is_team_board"] = True

    board_ref = board_entry["temp_id"]
    child_depts["existing_org_unit_ids"] = existing_ids
    child_depts["new_departments"] = new_depts

    lead_entry = next((r for r in new_roles if _is_staged_team_lead_role(r)), None)
    if lead_entry is None:
        lead_entry = {
            "temp_id": PROGRAM_TEAM_LEAD_ROLE_TEMP_ID,
            "name": lead_cfg["name"],
            "scope": RoleScope.TECHNICAL,
            "role_type": MemberRoleType.ADMIN,
            "permission_group_id": lead_cfg["permission_group_id"],
            "default_scope_level": lead_cfg["default_scope_level"],
            "org_unit_ref": board_ref,
            "subsystem_ref": None,
            "can_be_project_manager": True,
            "is_leadership": True,
            "grants_executive_bureau": False,
            "is_project_specific": True,
            "is_team_board_lead": True,
        }
        new_roles.insert(0, lead_entry)
    else:
        lead_entry["org_unit_ref"] = board_ref
        lead_entry["subsystem_ref"] = None
        lead_entry["can_be_project_manager"] = True
        lead_entry["is_leadership"] = True
        lead_entry["role_type"] = MemberRoleType.ADMIN
        lead_entry["is_team_board_lead"] = True

    if seed_optional_team_manager or roles_was_empty:
        mgr_entry = next((r for r in new_roles if _is_staged_team_manager_role(r)), None)
        if mgr_entry is None:
            mgr_entry = {
                "temp_id": PROGRAM_TEAM_MANAGER_ROLE_TEMP_ID,
                "name": mgr_cfg["name"],
                "scope": RoleScope.TECHNICAL,
                "role_type": MemberRoleType.ADMIN,
                "permission_group_id": mgr_cfg["permission_group_id"],
                "default_scope_level": mgr_cfg["default_scope_level"],
                "org_unit_ref": board_ref,
                "subsystem_ref": None,
                "can_be_project_manager": False,
                "is_leadership": True,
                "grants_executive_bureau": False,
                "is_project_specific": True,
                "is_team_board_manager": True,
            }
            insert_at = 1 if len(new_roles) >= 1 else len(new_roles)
            new_roles.insert(insert_at, mgr_entry)
        else:
            mgr_entry["org_unit_ref"] = board_ref
            mgr_entry["subsystem_ref"] = None
            mgr_entry["can_be_project_manager"] = False
            mgr_entry["is_leadership"] = True
            mgr_entry["role_type"] = MemberRoleType.ADMIN
            mgr_entry["is_team_board_manager"] = True

    roles_step["new_roles"] = new_roles
    if mode == "new" and "selected_roles" not in roles_step:
        roles_step["selected_roles"] = []

    return payload


def _prune_downstream_payload(payload: dict, workflow_type: str) -> dict:
    """
    Remove stale downstream references whenever `org_structure`, `child_departments`,
    or `subsystems` change (e.g. switching `mode="existing"` -> `mode="new"` or changing
    the owning technical team). Guarantees invisible stale IDs never linger in a draft.
    """
    is_tech = workflow_type == WizardWorkflowType.TECHNICAL
    org_step = payload.get("org_structure")
    if not isinstance(org_step, dict):
        return payload

    mode = (org_step.get("mode") or "").strip().lower()
    owning_existing_org: OrgUnit | None = None
    owning_ref: int | str | None = None

    if mode == "new":
        org_step["existing_org_unit_id"] = None
        new_spec = org_step.get("new_org_unit")
        if isinstance(new_spec, dict):
            if isinstance(new_spec.get("name"), str):
                new_spec["name"] = new_spec["name"].strip()
            if isinstance(new_spec.get("short_name"), str):
                new_spec["short_name"] = new_spec["short_name"].strip()
            owning_ref = (new_spec.get("temp_id") or "").strip() or None
    elif mode == "existing":
        ex_id = _as_int(org_step.get("existing_org_unit_id"))
        if ex_id is not None:
            owning_existing_org = OrgUnit.objects.filter(pk=ex_id, is_active=True).first()
            owning_ref = owning_existing_org.id if owning_existing_org else ex_id

    valid_org_refs: set[int | str] = set()
    valid_dept_refs: set[int | str] = set()
    if owning_ref is not None:
        valid_org_refs.add(owning_ref)

    if not is_tech:
        if owning_ref is not None:
            valid_dept_refs.add(owning_ref)
        for pole in org_step.get("new_child_poles") or []:
            if isinstance(pole, dict) and pole.get("temp_id"):
                tid = str(pole["temp_id"]).strip()
                valid_org_refs.add(tid)
                valid_dept_refs.add(tid)
        for extra_ref in org_step.get("participating_org_unit_ids") or []:
            nref = _norm_ref(extra_ref)
            if nref is not None:
                valid_org_refs.add(nref)
                valid_dept_refs.add(nref)
    else:
        child_depts = payload.get("child_departments")
        if isinstance(child_depts, dict):
            if mode == "new":
                child_depts["existing_org_unit_ids"] = []
            elif mode == "existing":
                allowed_desc = (
                    set(owning_existing_org.descendant_ids())
                    if owning_existing_org is not None
                    else set()
                )
                child_depts["existing_org_unit_ids"] = [
                    did
                    for raw_did in (child_depts.get("existing_org_unit_ids") or [])
                    if (did := _as_int(raw_did)) is not None and did in allowed_desc
                ]
            for did in child_depts.get("existing_org_unit_ids") or []:
                valid_org_refs.add(did)
                valid_dept_refs.add(did)
            for dspec in child_depts.get("new_departments") or []:
                if isinstance(dspec, dict) and dspec.get("temp_id"):
                    tid = str(dspec["temp_id"]).strip()
                    valid_org_refs.add(tid)
                    valid_dept_refs.add(tid)

    # Prune subsystems referencing removed departments (Technical workflow)
    valid_sub_refs: set[str] = set()
    if is_tech and isinstance(payload.get("subsystems"), dict):
        subs_step = payload["subsystems"]
        raw_sel = subs_step.get("selected_existing_subsystems") or []
        if raw_sel:
            src_ids = [
                sid
                for item in raw_sel
                if isinstance(item, dict) and (sid := _as_int(item.get("source_subsystem_id"))) is not None
            ]
            src_org_by_id = dict(
                Subsystem.objects.filter(id__in=src_ids).values_list("id", "org_unit_id")
            )
            kept_sel = []
            for item in raw_sel:
                if not isinstance(item, dict):
                    continue
                sid = _as_int(item.get("source_subsystem_id"))
                ou_ref = _norm_ref(item.get("org_unit_ref"))
                if ou_ref is None and sid is not None:
                    ou_ref = src_org_by_id.get(sid)
                if ou_ref in valid_dept_refs:
                    cref = (item.get("clone_ref") or (f"tmp-clone-sub-{sid}" if sid else "")).strip()
                    if cref:
                        valid_sub_refs.add(cref)
                    kept_sel.append(item)
            subs_step["selected_existing_subsystems"] = kept_sel

        raw_new_subs = subs_step.get("new_subsystems") or []
        if raw_new_subs:
            kept_new = [
                s
                for s in raw_new_subs
                if isinstance(s, dict) and _norm_ref(s.get("org_unit_ref")) in valid_dept_refs
            ]
            kept_tids = {
                str(s["temp_id"]).strip()
                for s in kept_new
                if s.get("temp_id")
            }
            valid_sub_refs.update(kept_tids)
            for s in kept_new:
                pref = s.get("parent_subsystem_ref")
                if pref and str(pref).strip() not in valid_sub_refs:
                    s["parent_subsystem_ref"] = None
            subs_step["new_subsystems"] = kept_new

        # Keep legacy clones' matched clone_refs valid too if still mapped to valid_dept_refs
        raw_clones = subs_step.get("clones") or []
        if raw_clones:
            kept_clones = []
            for cspec in raw_clones:
                if not isinstance(cspec, dict):
                    continue
                src_pid = _as_int(cspec.get("source_project_id"))
                if src_pid is None:
                    continue
                raw_map = cspec.get("org_unit_mapping") or {}
                norm_map = {
                    ki: _norm_ref(v)
                    for k, v in raw_map.items()
                    if (ki := _as_int(k)) is not None
                }
                qs = Subsystem.objects.filter(project_id=src_pid)
                if cspec.get("source_subsystem_ids") is not None:
                    cids = [i for i in (_as_int(x) for x in cspec["source_subsystem_ids"]) if i is not None]
                    qs = qs.filter(id__in=cids)
                matched = list(qs.values_list("id", "org_unit_id"))
                if matched and all(norm_map.get(oid, oid) in valid_dept_refs for _, oid in matched):
                    kept_clones.append(cspec)
                    for sid, _ in matched:
                        valid_sub_refs.add(f"tmp-clone-sub-{sid}")
            subs_step["clones"] = kept_clones

    # Prune roles referencing removed departments/subsystems
    if isinstance(payload.get("roles"), dict):
        roles_step = payload["roles"]
        if isinstance(roles_step.get("selected_roles"), list):
            kept_sel_roles = []
            for item in roles_step["selected_roles"]:
                if not isinstance(item, dict):
                    continue
                ou_ref = _norm_ref(item.get("org_unit_ref"))
                sub_ref = (item.get("subsystem_ref") or "").strip() or None
                if ou_ref is not None and ou_ref not in valid_org_refs:
                    continue
                if sub_ref is not None and sub_ref not in valid_sub_refs:
                    continue
                kept_sel_roles.append(item)
            roles_step["selected_roles"] = kept_sel_roles

        if isinstance(roles_step.get("new_roles"), list):
            for rspec in roles_step["new_roles"]:
                if not isinstance(rspec, dict):
                    continue
                ou_ref = _norm_ref(rspec.get("org_unit_ref"))
                sub_ref = (rspec.get("subsystem_ref") or "").strip() or None
                if ou_ref is not None and ou_ref not in valid_org_refs:
                    rspec["org_unit_ref"] = None
                    rspec["subsystem_ref"] = None
                elif sub_ref is not None and sub_ref not in valid_sub_refs:
                    rspec["subsystem_ref"] = None

    # Prune assignments referencing removed org units / subsystems
    for key in ("members_assignments", "assignments"):
        block = payload.get(key)
        if not isinstance(block, dict):
            continue
        if isinstance(block.get("org_memberships"), list):
            block["org_memberships"] = [
                oms
                for oms in block["org_memberships"]
                if isinstance(oms, dict) and _norm_ref(oms.get("org_unit_ref")) in valid_org_refs
            ]
        if isinstance(block.get("project_members"), list):
            kept_pms = []
            for pms in block["project_members"]:
                if not isinstance(pms, dict):
                    continue
                ou_ref = _norm_ref(pms.get("org_unit_ref"))
                sub_ref = (pms.get("subsystem_ref") or "").strip() or None
                if ou_ref is not None and ou_ref not in valid_org_refs:
                    continue
                if sub_ref is not None and sub_ref not in valid_sub_refs:
                    continue
                kept_pms.append(pms)
            block["project_members"] = kept_pms
        if isinstance(block.get("subsystem_assignments"), list):
            block["subsystem_assignments"] = [
                sa
                for sa in block["subsystem_assignments"]
                if isinstance(sa, dict) and (sa.get("subsystem_ref") or "").strip() in valid_sub_refs
            ]

    return payload


def _build_subsystem_tree(project_id: int) -> list[dict]:
    return SubsystemService.build_tree(project_id=project_id)


def _clone_subsystems_into_project(
    *,
    actor: Member,
    source_project_id: int,
    target_project: Project,
    source_subsystem_ids: list[int] | None,
    org_unit_mapping: dict[int, int],
    include_members: bool,
    code_prefix: str | None,
    lifecycle_steps: Any,
) -> tuple[list[Subsystem], dict[int, Subsystem], dict[str, list[int]]]:
    cloned, cloned_by_src = SubsystemService.clone_from_project_with_map(
        actor=actor,
        source_project_id=source_project_id,
        target_project_id=target_project.id,
        source_subsystem_ids=source_subsystem_ids,
        org_unit_mapping=org_unit_mapping,
        include_members=include_members,
        code_prefix=code_prefix,
        lifecycle_steps=lifecycle_steps,
        bypass_dept_permission=True,
    )
    step_map: dict[str, list[int]] = {}
    for csub in cloned:
        rows = LifecycleService.applicable_steps_for_subsystem(csub)
        step_map[str(csub.id)] = [r.lifecycle_step_id for r in rows]
    return cloned, cloned_by_src, step_map


def _create_subsystem_for_wizard(
    *,
    actor: Member,
    project: Project,
    target_dept: OrgUnit,
    parent_sub: Subsystem | None,
    sspec: dict,
    effective_lc_spec: Any,
) -> tuple[Subsystem, list[int]]:
    sub_data: dict[str, Any] = {
        "name": sspec["name"].strip(),
        "description": (sspec.get("description") or "").strip(),
        "project_id": project.id,
        "org_unit_id": target_dept.id,
        "parent_subsystem_id": parent_sub.id if parent_sub else None,
        "status": sspec.get("status") or SubsystemStatus.PLANNED,
        "lifecycle_steps": effective_lc_spec,
    }
    if sspec.get("code"):
        sub_data["code"] = sspec["code"].strip()
    created_sub = SubsystemService.create(actor, sub_data, bypass_dept_permission=True)
    rows = LifecycleService.applicable_steps_for_subsystem(created_sub)
    return created_sub, [r.lifecycle_step_id for r in rows]


def _assign_subsystem_member_for_wizard(
    *,
    actor: Member,
    subsystem: Subsystem,
    member: Member,
    member_level: str,
    note: str,
) -> MemberSubsystem:
    return MemberSubsystemService.assign(
        actor=actor,
        subsystem_id=subsystem.id,
        member_id=member.id,
        member_level=member_level,
        note=note,
        bypass_dept_permission=True,
    )


def _topological_sort_subsystems(items: list[dict]) -> tuple[list[dict], list[str]]:
    """Order staged `new_subsystems` parents-before-children. Returns `(ordered, cyclic_ids)`."""
    by_tid: dict[str, dict] = {}
    for item in items:
        tid = item.get("temp_id")
        if isinstance(tid, str) and tid:
            by_tid[tid] = item

    ordered: list[dict] = []
    placed: set[str] = set()
    cyclic: list[str] = []

    def _visit(item: dict, stack: set[str]) -> None:
        tid = item.get("temp_id") or ""
        if tid and tid in placed:
            return
        if tid and tid in stack:
            cyclic.append(tid)
            return
        if tid:
            stack.add(tid)
        parent_ref = item.get("parent_subsystem_ref")
        if isinstance(parent_ref, str) and parent_ref in by_tid:
            if parent_ref in stack:
                cyclic.append(tid or parent_ref)
            else:
                _visit(by_tid[parent_ref], stack)
        if tid:
            stack.discard(tid)
            placed.add(tid)
        ordered.append(item)

    for item in items:
        _visit(item, set())

    return ordered, cyclic


def _preview_lifecycle_steps_for_spec(
    raw_spec: Any,
    global_steps: list[LifecycleStep],
) -> list[dict]:
    """Produce ordered read-only lifecycle step labels for the Review Tree preview."""
    by_id = {s.id: s for s in global_steps}
    if raw_spec is None:
        return [
            {
                "step_order": idx,
                "name": s.display_name,
                "is_validation_step": bool(s.is_validation_step or s.requires_validation),
                "is_custom": False,
            }
            for idx, s in enumerate(global_steps, start=1)
        ]

    if isinstance(raw_spec, list):
        spec = {"mode": "custom", "selected_steps": raw_spec}
    elif isinstance(raw_spec, dict):
        spec = raw_spec
    else:
        return []

    custom_defs = spec.get("custom_steps") or []
    custom_by_tid: dict[str, dict] = {}
    for cspec in custom_defs:
        if isinstance(cspec, dict) and cspec.get("temp_id"):
            custom_by_tid[str(cspec["temp_id"]).strip()] = cspec

    raw_sel = spec.get("selected_steps")
    if raw_sel is None:
        raw_sel = spec.get("steps")
    mode = (spec.get("mode") or "").strip().lower()
    use_default = spec.get("use_default")
    if use_default is None:
        if mode == "default":
            use_default = True
        elif mode == "custom":
            use_default = False
        else:
            use_default = raw_sel is None and not custom_defs

    out: list[dict] = []
    if use_default and not raw_sel:
        for idx, s in enumerate(global_steps, start=1):
            out.append(
                {
                    "step_order": idx,
                    "name": s.display_name,
                    "is_validation_step": bool(s.is_validation_step or s.requires_validation),
                    "is_custom": False,
                }
            )
        for cspec in custom_defs:
            if isinstance(cspec, dict) and (cspec.get("name") or "").strip():
                out.append(
                    {
                        "step_order": len(out) + 1,
                        "name": cspec["name"].strip(),
                        "is_validation_step": bool(cspec.get("is_validation_step", False)),
                        "is_custom": True,
                    }
                )
        return out

    if raw_sel:
        entries = []
        for idx, entry in enumerate(raw_sel, start=1):
            if not isinstance(entry, dict):
                continue
            order = entry.get("step_order", idx)
            if isinstance(order, bool) or not isinstance(order, int):
                order = idx
            sid = _as_int(entry.get("lifecycle_step_id"))
            tid = (entry.get("temp_id") or "").strip() or None
            inline_name = (entry.get("name") or "").strip() or None
            override = entry.get("is_validation_step_override")
            if sid is not None and sid in by_id:
                s = by_id[sid]
                is_val = bool(override) if override is not None else bool(s.is_validation_step or s.requires_validation)
                entries.append((order, s.display_name, is_val, False))
            elif tid is not None and tid in custom_by_tid:
                c = custom_by_tid[tid]
                is_val = bool(override) if override is not None else bool(c.get("is_validation_step", False))
                entries.append((order, (c.get("name") or tid).strip(), is_val, True))
            elif inline_name:
                is_val = bool(override) if override is not None else bool(entry.get("is_validation_step", False))
                entries.append((order, inline_name, is_val, True))
        entries.sort(key=lambda t: t[0])
        return [
            {
                "step_order": idx,
                "name": name,
                "is_validation_step": is_val,
                "is_custom": is_custom,
            }
            for idx, (_ord, name, is_val, is_custom) in enumerate(entries, start=1)
        ]

    for idx, cspec in enumerate(custom_defs, start=1):
        if isinstance(cspec, dict) and (cspec.get("name") or "").strip():
            out.append(
                {
                    "step_order": idx,
                    "name": cspec["name"].strip(),
                    "is_validation_step": bool(cspec.get("is_validation_step", False)),
                    "is_custom": True,
                }
            )
    return out


class ProjectWizardService:
    """Orchestration engine for the Dual-Path Project Creation Wizard."""

    # ------------------------------------------------------------------
    # 1. Bootstrap Metadata
    # ------------------------------------------------------------------

    @classmethod
    def get_bootstrap_payload(cls, actor: Member) -> dict:
        """Single-shot read of all catalogs needed to drive the Club & Technical wizards."""
        if not can_use_wizard(actor):
            raise PermissionDenied(_("Only club admins and unit leaders can create projects."))
        rights = creation_rights(actor)
        actor_is_admin = is_club_system_admin(actor)

        from apps.members.serializers import OrgUnitSerializer, RoleSerializer
        from apps.subsystems.serializers import LifecycleStepSerializer

        seasons = list(
            Season.objects.order_by("-is_active", "-year").values(
                "id", "code", "year", "label", "is_active"
            )[:10]
        )

        active_units = list(
            OrgUnit.objects.filter(is_active=True)
            .select_related("parent", "head_member")
            .order_by("id")
        )
        org_tree = OrgUnitService.build_tree(active_units, OrgUnitSerializer)

        dept_projet = next((u for u in active_units if u.code == "dept-projet"), None)
        root_unit = next((u for u in active_units if u.type == OrgUnitType.ROOT), None)

        programs = list(
            Project.objects.filter(
                project_type=ProjectType.TECHNICAL,
                hierarchy_role=ProjectHierarchyRole.PROGRAM,
            )
            .select_related("org_unit", "season")
            .order_by("-id")
            .values(
                "id",
                "code",
                "name",
                "project_type",
                "hierarchy_role",
                "org_unit_id",
                "org_unit__code",
                "org_unit__name",
                "season_id",
                "status",
            )
        )
        # All Technical projects (Programs -> Parts grouped under each Program)
        # for Club projects' optional "Related to" selector and parent-Program containment lookup.
        all_tech_rows = list(
            Project.objects.filter(project_type=ProjectType.TECHNICAL)
            .select_related("org_unit", "parent_project")
            .prefetch_related("departments")
            .order_by("name", "id")
        )
        parts_by_program: dict[int, list[Project]] = defaultdict(list)
        tech_program_objs: list[Project] = []
        program_by_child_id: dict[int, int] = {}
        for proj in all_tech_rows:
            if proj.hierarchy_role == ProjectHierarchyRole.PROGRAM:
                tech_program_objs.append(proj)
            elif proj.hierarchy_role == ProjectHierarchyRole.PART and proj.parent_project_id:
                parts_by_program[proj.parent_project_id].append(proj)
                program_by_child_id[proj.id] = proj.parent_project_id

        # Batch-compute contained department_ids, role_ids, and member_ids per Technical Program
        # (union of the Program's own assignments + its child Parts' assignments) in O(1) queries.
        program_ids = [p["id"] for p in programs]
        prog_scope_project_ids = list(set(program_ids) | set(program_by_child_id.keys()))
        prog_dept_sets: dict[int, set[int]] = defaultdict(set)
        prog_role_sets: dict[int, set[int]] = defaultdict(set)
        prog_member_sets: dict[int, set[int]] = defaultdict(set)

        for p_obj in all_tech_rows:
            root_pid = p_obj.id if p_obj.hierarchy_role == ProjectHierarchyRole.PROGRAM else p_obj.parent_project_id
            if root_pid is None:
                continue
            for dept in p_obj.departments.all():
                prog_dept_sets[root_pid].add(dept.id)
            if p_obj.project_manager_id is not None:
                prog_member_sets[root_pid].add(p_obj.project_manager_id)

        if prog_scope_project_ids:
            for pid, ou_id in ProjectDepartment.objects.filter(
                project_id__in=prog_scope_project_ids
            ).values_list("project_id", "org_unit_id"):
                root_pid = program_by_child_id.get(pid, pid)
                prog_dept_sets[root_pid].add(ou_id)
            for pid, rid in Role.objects.filter(
                project_id__in=prog_scope_project_ids
            ).values_list("project_id", "id"):
                root_pid = program_by_child_id.get(pid, pid)
                prog_role_sets[root_pid].add(rid)
            for pid, mid, rid in ProjectMember.objects.filter(
                project_id__in=prog_scope_project_ids,
                is_active=True,
                end_date__isnull=True,
            ).values_list("project_id", "member_id", "role_ref_id"):
                root_pid = program_by_child_id.get(pid, pid)
                prog_member_sets[root_pid].add(mid)
                if rid is not None:
                    prog_role_sets[root_pid].add(rid)

        for p_dict in programs:
            pid = p_dict["id"]
            p_dict["department_ids"] = sorted(prog_dept_sets.get(pid, set()))
            p_dict["role_ids"] = sorted(prog_role_sets.get(pid, set()))
            p_dict["member_ids"] = sorted(prog_member_sets.get(pid, set()))

        # Strictly Technical Programs only for Technical Part parent selection.
        technical_programs = [
            p for p in programs if actor_is_admin or p["org_unit_id"] in rights["unit_ids"]
        ]

        ordered_tech_projects: list[Project] = []
        for prog in tech_program_objs:
            ordered_tech_projects.append(prog)
            ordered_tech_projects.extend(parts_by_program.get(prog.id, []))

        technical_projects = [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "project_type": p.project_type,
                "hierarchy_role": p.hierarchy_role,
                "parent_project_id": p.parent_project_id,
                "parent_project_name": p.parent_project.name if p.parent_project_id and p.parent_project else None,
                "org_unit_id": p.org_unit_id,
                "org_unit_name": p.org_unit.name,
                "status": p.status,
            }
            for p in ordered_tech_projects
        ]

        # All Technical projects (Programs and Parts) eligible as subsystem blueprint sources
        blueprint_projects = [
            {
                "id": bp.id,
                "code": bp.code,
                "name": bp.name,
                "project_type": bp.project_type,
                "hierarchy_role": bp.hierarchy_role,
                "org_unit_id": bp.org_unit_id,
                "org_unit_name": bp.org_unit.name,
                "subsystems_tree": _build_subsystem_tree(bp.id),
            }
            for bp in ordered_tech_projects
        ]

        # All existing subsystems with inherited lifecycle steps & active member assignments (3 SQL queries total)
        all_subs = list(
            Subsystem.objects.select_related("project", "org_unit")
            .order_by("org_unit_id", "project_id", "parent_subsystem_id", "id")
        )
        sub_ids = [s.id for s in all_subs]
        steps_by_sub = LifecycleService.applicable_steps_by_subsystems(sub_ids)
        members_by_sub: dict[int, list[dict]] = defaultdict(list)
        if sub_ids:
            for ms_sub_id, ms_mem_id, ms_lvl in MemberSubsystem.objects.filter(
                subsystem_id__in=sub_ids,
                end_date__isnull=True,
                member__is_active=True,
            ).values_list("subsystem_id", "member_id", "member_level"):
                members_by_sub[ms_sub_id].append(
                    {"member_id": ms_mem_id, "member_level": ms_lvl}
                )

        existing_subsystems = [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "description": s.description,
                "project_id": s.project_id,
                "project_name": s.project.name,
                "org_unit_id": s.org_unit_id,
                "org_unit_name": s.org_unit.name,
                "parent_subsystem_id": s.parent_subsystem_id,
                "status": s.status,
                "lifecycle_steps": [
                    {
                        "id": row.lifecycle_step_id,
                        "step_order": row.step_order,
                        "name": row.lifecycle_step.display_name,
                        "is_validation_step": row.effective_is_validation_step,
                        "is_custom": row.lifecycle_step.is_custom,
                    }
                    for row in steps_by_sub.get(s.id, [])
                ],
                "active_members": members_by_sub.get(s.id, []),
            }
            for s in all_subs
        ]

        # Dynamically discover roles linked to each existing org unit (via active Memberships,
        # active scoped ProjectMembers, and Role.org_unit_id). Zero hardcoding!
        dept_roles_sets: dict[int, set[int]] = defaultdict(set)
        linked_role_ids: set[int] = set()
        for ou_id, r_id in Membership.objects.filter(end_date__isnull=True).values_list(
            "org_unit_id", "role_id"
        ):
            dept_roles_sets[ou_id].add(r_id)
            linked_role_ids.add(r_id)
        for ou_id, r_id in ProjectMember.objects.filter(
            is_active=True, end_date__isnull=True, org_unit__isnull=False, role_ref__isnull=False
        ).values_list("org_unit_id", "role_ref_id"):
            dept_roles_sets[ou_id].add(r_id)
            linked_role_ids.add(r_id)
        for ou_id, r_id in Role.objects.filter(org_unit__isnull=False).values_list(
            "org_unit_id", "id"
        ):
            dept_roles_sets[ou_id].add(r_id)
            linked_role_ids.add(r_id)

        department_roles = {str(ou_id): sorted(rids) for ou_id, rids in dept_roles_sets.items()}

        # Active non-alumni member roster per existing org unit (authoritative 1-click load source, zero hardcoding)
        dept_members_map: dict[int, list[dict]] = defaultdict(list)
        for ms in (
            Membership.objects.filter(end_date__isnull=True, member__is_active=True)
            .exclude(member__status=MemberStatus.ALUMNI)
            .select_related("member", "role")
            .order_by(
                "-role__can_be_project_manager",
                "-role__is_leadership",
                "member__first_name",
                "member__last_name",
                "id",
            )
        ):
            dept_members_map[ms.org_unit_id].append(
                {
                    "member_id": ms.member_id,
                    "first_name": ms.member.first_name,
                    "last_name": ms.member.last_name,
                    # Other members' addresses stay with the club admins.
                    "email": ms.member.email if actor_is_admin else "",
                    "role_id": ms.role_id,
                    "role_name": ms.role.name,
                    "role_type": ms.role.role_type,
                    "member_level": ms.member_level or None,
                }
            )
        department_members = {str(ou_id): entries for ou_id, entries in dept_members_map.items()}

        global_steps = _global_lifecycle_steps()
        catalog_role_ids = set(
            Role.objects.filter(
                Q(project__isnull=True) | Q(project__hierarchy_role=ProjectHierarchyRole.PROGRAM)
            ).values_list("id", flat=True)
        )
        catalog_roles = list(
            Role.objects.filter(id__in=catalog_role_ids | linked_role_ids)
            .select_related("permission_group")
            .order_by("scope", "name")
        )

        return {
            "rights": rights,
            "seasons": seasons,
            "org_units": org_tree,
            "defaults": {
                "root_org_unit_id": root_unit.id if root_unit else None,
                "project_department_id": dept_projet.id if dept_projet else None,
                "default_technical_parent_id": dept_projet.id if dept_projet else None,
            },
            "program_team_board_defaults": ProjectService.resolve_team_board_config(),
            "programs": programs,
            "technical_programs": technical_programs,
            "technical_projects": technical_projects,
            "blueprint_projects": blueprint_projects,
            "existing_subsystems": existing_subsystems,
            "department_roles": department_roles,
            "department_members": department_members,
            "lifecycle_steps": LifecycleStepSerializer(global_steps, many=True).data,
            "roles": RoleSerializer(catalog_roles, many=True).data,
            "permission_groups": RoleService.list_permission_groups(),
            "workflow_steps": {
                WizardWorkflowType.CLUB: list(CLUB_WORKFLOW_STEPS),
                WizardWorkflowType.TECHNICAL: list(TECHNICAL_WORKFLOW_STEPS),
            },
        }

    # ------------------------------------------------------------------
    # 2. Draft Lifecycle & Per-Step Save with Optimistic Locking
    # ------------------------------------------------------------------

    @classmethod
    def create_draft(
        cls,
        actor: Member,
        workflow_type: str = WizardWorkflowType.CLUB,
        initial_payload: dict | None = None,
    ) -> ProjectWizardDraft:
        if not can_use_wizard(actor):
            raise PermissionDenied(_("Only club admins and unit leaders can create projects."))
        if workflow_type not in WizardWorkflowType.values:
            raise DRFValidationError(
                {
                    "workflow_type": _(
                        "Invalid workflow_type '%(wt)s'. Expected 'club' or 'technical'."
                    )
                    % {"wt": workflow_type}
                }
            )
        payload = dict(initial_payload or {})
        if workflow_type == WizardWorkflowType.TECHNICAL:
            payload = _ensure_program_team_board_in_payload(
                payload, workflow_type, seed_optional_team_manager=True
            )
        return ProjectWizardDraft.objects.create(
            created_by=actor,
            workflow_type=workflow_type,
            status=WizardDraftStatus.IN_PROGRESS,
            current_step="basics",
            version=1,
            payload=payload,
        )

    @classmethod
    def discard_draft(cls, actor: Member, draft: ProjectWizardDraft) -> ProjectWizardDraft:
        if draft.status == WizardDraftStatus.COMMITTED:
            raise DRFValidationError(
                {"detail": _("Cannot discard a draft that has already been committed.")}
            )
        if draft.status != WizardDraftStatus.DISCARDED:
            draft.status = WizardDraftStatus.DISCARDED
            draft.save(update_fields=["status", "updated_at"])
        return draft

    @classmethod
    def save_step(
        cls,
        actor: Member,
        draft_id,
        step_key: str,
        *,
        expected_version: int,
        data: dict,
    ) -> tuple[ProjectWizardDraft, list[dict], list[dict]]:
        if not isinstance(data, dict):
            raise DRFValidationError({"data": _("Step data must be a JSON object.")})

        with transaction.atomic():
            draft = ProjectWizardDraft.objects.select_for_update().get(pk=draft_id)
            if draft.status != WizardDraftStatus.IN_PROGRESS:
                raise DRFValidationError(
                    {"detail": _("Cannot modify draft in status '%(status)s'.") % {"status": draft.status}}
                )
            if draft.version != expected_version:
                raise WizardConflictError(
                    f"Draft version conflict: expected {expected_version}, current version is {draft.version}.",
                    current_version=draft.version,
                )

            allowed_steps = set(WORKFLOW_STEPS_BY_TYPE.get(draft.workflow_type, CLUB_WORKFLOW_STEPS))
            allowed_with_legacy = allowed_steps | LEGACY_ASSIGNMENT_STEP_KEYS
            if step_key not in allowed_with_legacy:
                raise DRFValidationError(
                    {
                        "step_key": (
                            f"Step '{step_key}' is not valid for workflow '{draft.workflow_type}'. "
                            f"Allowed steps: {', '.join(WORKFLOW_STEPS_BY_TYPE.get(draft.workflow_type, CLUB_WORKFLOW_STEPS))}."
                        )
                    }
                )

            payload = dict(draft.payload or {})
            cleaned_data = dict(data)

            # Workflow type is strictly locked: never switch club <-> technical.
            if step_key == "basics":
                norm_type, norm_role = _normalize_basics_classification(
                    cleaned_data, workflow_type=draft.workflow_type
                )
                if not cleaned_data.get("project_type"):
                    cleaned_data["project_type"] = norm_type
                if draft.workflow_type == WizardWorkflowType.CLUB:
                    if cleaned_data.get("hierarchy_role") in (None, ""):
                        cleaned_data["hierarchy_role"] = None
                    cleaned_data["parent_project_id"] = None
                else:
                    if not cleaned_data.get("hierarchy_role"):
                        cleaned_data["hierarchy_role"] = norm_role
                    cleaned_data["related_technical_project_id"] = None

                payload["basics"] = cleaned_data

                # For Technical Part: automatically lock Step 2 org_structure to parent Program's team
                # and prune downstream selections if the owning team changed!
                if (
                    draft.workflow_type == WizardWorkflowType.TECHNICAL
                    and norm_role == ProjectHierarchyRole.PART
                ):
                    parent_id = _as_int(cleaned_data.get("parent_project_id"))
                    parent_prog = (
                        Project.objects.filter(
                            pk=parent_id,
                            project_type=ProjectType.TECHNICAL,
                            hierarchy_role=ProjectHierarchyRole.PROGRAM,
                        ).first()
                        if parent_id is not None
                        else None
                    )
                    if parent_prog is not None:
                        if _as_int(cleaned_data.get("season_id")) is None:
                            cleaned_data["season_id"] = parent_prog.season_id
                        prev_org = payload.get("org_structure") or {}
                        prev_mode = (prev_org.get("mode") or "").strip().lower()
                        prev_oid = _as_int(prev_org.get("existing_org_unit_id"))
                        payload["org_structure"] = {
                            "mode": "existing",
                            "existing_org_unit_id": parent_prog.org_unit_id,
                            "new_org_unit": None,
                            "participating_org_unit_ids": [],
                        }
                        if prev_mode != "existing" or prev_oid != parent_prog.org_unit_id:
                            payload = _prune_downstream_payload(payload, draft.workflow_type)
                    payload = _ensure_program_team_board_in_payload(payload, draft.workflow_type)
                    payload = _prune_downstream_payload(payload, draft.workflow_type)
                elif (
                    draft.workflow_type == WizardWorkflowType.TECHNICAL
                    and norm_role == ProjectHierarchyRole.PROGRAM
                ):
                    payload = _ensure_program_team_board_in_payload(payload, draft.workflow_type)

            elif step_key == "org_structure":
                mode = (cleaned_data.get("mode") or "").strip().lower()
                if mode == "new":
                    cleaned_data["existing_org_unit_id"] = None
                    if isinstance(cleaned_data.get("new_org_unit"), dict):
                        ns = dict(cleaned_data["new_org_unit"])
                        if isinstance(ns.get("name"), str):
                            ns["name"] = ns["name"].strip()
                        if isinstance(ns.get("short_name"), str):
                            ns["short_name"] = ns["short_name"].strip()
                        cleaned_data["new_org_unit"] = ns
                elif mode == "existing":
                    cleaned_data["new_org_unit"] = None
                payload["org_structure"] = cleaned_data
                payload = _ensure_program_team_board_in_payload(payload, draft.workflow_type)
                payload = _prune_downstream_payload(payload, draft.workflow_type)

            elif step_key in ("child_departments", "subsystems"):
                payload[step_key] = cleaned_data
                if step_key == "child_departments":
                    payload = _ensure_program_team_board_in_payload(payload, draft.workflow_type)
                payload = _prune_downstream_payload(payload, draft.workflow_type)

            elif step_key == "roles":
                payload["roles"] = cleaned_data
                payload = _ensure_program_team_board_in_payload(
                    payload, draft.workflow_type, seed_optional_team_manager=False
                )

            elif step_key == "members_assignments":
                payload["members_assignments"] = cleaned_data
                payload.pop("roster", None)
                payload.pop("assignments", None)

            else:
                payload[step_key] = cleaned_data

            draft.payload = payload
            draft.current_step = step_key if step_key in allowed_steps else "members_assignments"
            draft.version += 1
            draft.save(update_fields=["payload", "current_step", "version", "updated_at"])

        validation = cls.validate_draft(actor, draft)
        step_errors = validation["errors_by_step"].get(step_key, [])
        if step_key == "members_assignments":
            # Also include any errors attributed to legacy keys if any
            step_errors = (
                validation["errors_by_step"].get("members_assignments", [])
                + validation["errors_by_step"].get("roster", [])
                + validation["errors_by_step"].get("assignments", [])
            )
        step_warnings = [w for w in validation["warnings"] if w["step_key"] == step_key]
        return draft, step_errors, step_warnings

    @classmethod
    def check_draft_emails(
        cls, draft: ProjectWizardDraft, emails: list[str] | None = None
    ) -> dict:
        if emails is None:
            ma = _extract_members_and_assignments(draft.payload or {})
            staged = ma["new_members"]
            emails = [m.get("email", "") for m in staged if isinstance(m, dict)]
        return MemberService.check_emails(emails)

    # ------------------------------------------------------------------
    # 3. Comprehensive Read-Only Dry-Run Validation & Tree Preview
    # ------------------------------------------------------------------

    @classmethod
    def validate_draft(
        cls, actor: Member, draft: ProjectWizardDraft, *, target_status: str | None = None
    ) -> dict:
        """
        Read-only cross-step validation over `draft.payload`, for a launch with `target_status` when given
        (an active project needs its manager, a planned one can wait).
        Produces `{is_valid, errors, errors_by_step, warnings, creation_summary, preview_tree}`
        without mutating any database table.
        """
        errors: list[dict] = []
        warnings: list[dict] = []

        def add_err(step_key: str, field: str, message: str, item_ref: str | None = None) -> None:
            errors.append(
                {
                    "step_key": step_key,
                    "item_ref": item_ref,
                    "field": field,
                    "message": message,
                }
            )

        def add_warn(step_key: str, field: str, message: str, item_ref: str | None = None) -> None:
            warnings.append(
                {
                    "step_key": step_key,
                    "item_ref": item_ref,
                    "field": field,
                    "message": message,
                }
            )

        payload = draft.payload or {}
        workflow = draft.workflow_type
        is_tech = workflow == WizardWorkflowType.TECHNICAL

        # --------------------------------------------------------------
        # Step 1: basics
        # --------------------------------------------------------------
        basics = payload.get("basics") or {}
        proj_name = (basics.get("name") or "").strip()
        if not proj_name:
            add_err("basics", "name", _("Give the project a name."))

        raw_code = (basics.get("code") or "").strip()
        if raw_code:
            slug = slugify(raw_code)
            if not slug:
                add_err("basics", "code", _("The code needs letters or digits."))
            elif Project.objects.filter(code=slug).exists():
                add_err("basics", "code", _("The code “%(code)s” is already used.") % {"code": slug})

        raw_key = (basics.get("key") or "").strip().upper()
        if raw_key:
            if not re.fullmatch(r"[A-Z0-9]{2,10}", raw_key):
                add_err("basics", "key", _("Give 2 to 10 capital letters or digits, e.g. EV27."))
            elif re.fullmatch(r"P\d+", raw_key):
                add_err("basics", "key", _("P followed by digits is reserved for projects without a key."))
            elif Project.objects.filter(key=raw_key).exists():
                add_err("basics", "key", _("The prefix “%(key)s” is already used.") % {"key": raw_key})

        project_type, hierarchy_role = _normalize_basics_classification(
            basics, workflow_type=workflow
        )
        if is_tech:
            if project_type != ProjectType.TECHNICAL:
                add_err(
                    "basics",
                    "project_type",
                    "Technical project drafts are locked to project_type='technical' and cannot be switched to 'club'.",
                )
            if hierarchy_role not in ProjectHierarchyRole.values:
                add_err(
                    "basics",
                    "hierarchy_role",
                    f"Invalid hierarchy_role '{hierarchy_role}'. Expected 'program' or 'part'.",
                )
        else:
            if project_type != ProjectType.CLUB:
                add_err(
                    "basics",
                    "project_type",
                    "Club project drafts are locked to project_type='club' and cannot be switched to 'technical'.",
                )
            if hierarchy_role is not None:
                add_err(
                    "basics",
                    "hierarchy_role",
                    "Club projects cannot have a hierarchy_role (must be null); "
                    "use 'Related to' to associate it with a technical project.",
                )

        # Related technical project (Club projects only)
        related_tech_project: Project | None = None
        raw_rel_id = basics.get("related_technical_project_id")
        rel_id = _as_int(raw_rel_id)
        if raw_rel_id is not None and raw_rel_id != "":
            if is_tech:
                add_err(
                    "basics",
                    "related_technical_project_id",
                    "Only Club projects can link a related_technical_project.",
                )
            elif rel_id is None:
                add_err(
                    "basics",
                    "related_technical_project_id",
                    "related_technical_project_id must be an integer.",
                )
            else:
                related_tech_project = (
                    Project.objects.select_related("org_unit").filter(pk=rel_id).first()
                )
                if related_tech_project is None:
                    add_err(
                        "basics",
                        "related_technical_project_id",
                        "Selected related technical project does not exist.",
                    )
                elif related_tech_project.project_type != ProjectType.TECHNICAL:
                    add_err(
                        "basics",
                        "related_technical_project_id",
                        "Related project must be a Technical project (Program or Part).",
                    )

        # Parent Program (Technical Part only)
        parent_project: Project | None = None
        parent_project_id = _as_int(basics.get("parent_project_id"))
        if basics.get("parent_project_id") is not None and basics.get("parent_project_id") != "" and parent_project_id is None:
            add_err("basics", "parent_project_id", "parent_project_id must be an integer.")
        elif parent_project_id is not None:
            parent_project = (
                Project.objects.select_related("org_unit").filter(pk=parent_project_id).first()
            )
            if not is_tech:
                add_err(
                    "basics",
                    "parent_project_id",
                    "Club project wizard does not support parent_project_id; use related_technical_project_id instead.",
                )
            elif parent_project is None:
                add_err("basics", "parent_project_id", _("Choose a Program that exists."))
            elif parent_project.hierarchy_role != ProjectHierarchyRole.PROGRAM:
                add_err(
                    "basics",
                    "parent_project_id",
                    "Parent project must be a Technical Program (hierarchy_role='program'), not a Part project.",
                )
            elif parent_project.project_type != ProjectType.TECHNICAL:
                add_err(
                    "basics",
                    "parent_project_id",
                    "Selected parent Program must be a Technical Program.",
                )

        if is_tech:
            if hierarchy_role == ProjectHierarchyRole.PART and parent_project_id is None:
                add_err(
                    "basics",
                    "parent_project_id",
                    _("Choose the Program this Part belongs to."),
                )
            elif hierarchy_role != ProjectHierarchyRole.PART and parent_project_id is not None:
                add_err(
                    "basics",
                    "hierarchy_role",
                    "A project with a parent Program must use hierarchy_role='part'.",
                )

        season_id = _as_int(basics.get("season_id"))
        if basics.get("season_id") is not None and basics.get("season_id") != "":
            if season_id is None or not Season.objects.filter(pk=season_id).exists():
                add_err("basics", "season_id", _("The chosen season does not exist."))
            elif (
                is_tech
                and hierarchy_role == ProjectHierarchyRole.PART
                and parent_project is not None
                and season_id != parent_project.season_id
            ):
                add_err("basics", "season_id", _("A Part has the same season as its Program."))

        start_dt, start_err = _parse_iso_date(basics.get("start_date"))
        end_dt, end_err = _parse_iso_date(basics.get("end_date"))
        if start_err:
            add_err("basics", "start_date", start_err)
        if end_err:
            add_err("basics", "end_date", end_err)
        if start_dt and end_dt and end_dt < start_dt:
            add_err("basics", "end_date", _("The end date cannot be before the start date."))

        # --------------------------------------------------------------
        # Step 2: org_structure
        # --------------------------------------------------------------
        org_step = payload.get("org_structure") or {}
        mode = (org_step.get("mode") or "").strip().lower()
        if not mode:
            if parent_project is not None:
                mode = "existing"
            elif org_step.get("new_org_unit"):
                mode = "new"
            elif org_step.get("existing_org_unit_id") is not None:
                mode = "existing"

        owning_existing_org: OrgUnit | None = None
        owning_new_org_spec: dict | None = None
        owning_org_ref: int | str | None = None
        owning_org_name: str = ""
        owning_org_type: str = ""
        owning_org_parent_name: str | None = None

        staged_orgs_by_tid: dict[str, dict] = {}
        org_meta_by_ref: dict[int | str, dict] = {}
        staged_org_name_keys: set[tuple[Any, str]] = set()
        staged_org_codes: set[str] = set()
        participating_dept_refs: list[int | str] = []
        participating_dept_set: set[int | str] = set()
        tech_subtree_refs: set[int | str] = set()

        def _register_participating_dept(ref: int | str) -> None:
            if ref not in participating_dept_set:
                participating_dept_set.add(ref)
                participating_dept_refs.append(ref)

        def _register_existing_org_meta(u: OrgUnit) -> None:
            org_meta_by_ref[u.id] = {
                "ref": u.id,
                "name": u.name,
                "type": u.type,
                "is_new": False,
                "parent_ref": u.parent_id,
                "parent_name": u.parent.name if u.parent_id and u.parent else None,
                "ancestor_codes": unit_codes_up(u),
            }

        def _validate_new_org_spec(
            step_key: str,
            spec: dict,
            *,
            expected_types: frozenset[str],
            parent_ref: int | str | None,
            parent_obj: OrgUnit | None,
            parent_type_known: str | None,
            default_type: str,
        ) -> str | None:
            tid = (spec.get("temp_id") or "").strip()
            if not _is_temp_id(tid, "tmp-org-"):
                add_err(
                    step_key,
                    "temp_id",
                    "New org unit requires temp_id starting with 'tmp-org-'.",
                    item_ref=tid or None,
                )
                return None
            if tid in staged_orgs_by_tid:
                add_err(step_key, "temp_id", f"Duplicate temp_id '{tid}'.", item_ref=tid)
                return None

            oname = (spec.get("name") or "").strip()
            if not oname:
                add_err(step_key, "name", _("Give the unit a name."), item_ref=tid)

            otype = (spec.get("type") or default_type).strip()
            if otype not in expected_types:
                add_err(
                    step_key,
                    "type",
                    f"Org unit type '{otype}' is not allowed here (allowed: {', '.join(sorted(expected_types))}).",
                    item_ref=tid,
                )

            if parent_type_known is not None and otype in ALLOWED_PARENT_TYPES:
                if parent_type_known not in ALLOWED_PARENT_TYPES[otype]:
                    add_err(
                        step_key,
                        "parent_id",
                        f"Unit type '{otype}' cannot have parent of type '{parent_type_known}'.",
                        item_ref=tid,
                    )

            if oname:
                key = (parent_ref, oname.lower())
                if key in staged_org_name_keys:
                    add_err(
                        step_key,
                        "name",
                        _("The name “%(name)s” is used twice.") % {"name": oname},
                        item_ref=tid,
                    )
                staged_org_name_keys.add(key)

                if isinstance(parent_ref, int):
                    if OrgUnit.objects.filter(
                        is_active=True, parent_id=parent_ref, name__iexact=oname
                    ).exists():
                        add_err(
                            step_key,
                            "name",
                            _("“%(name)s” already exists here. Choose it, or give another name.") % {"name": oname},
                            item_ref=tid,
                        )

            ocode = (spec.get("code") or "").strip()
            if ocode:
                oslug = slugify(ocode)
                if not oslug:
                    add_err(step_key, "code", "Org unit code must be alphanumeric.", item_ref=tid)
                elif oslug in staged_org_codes or OrgUnit.objects.filter(code=oslug).exists():
                    add_err(
                        step_key,
                        "code",
                        f"Org unit code '{oslug}' is already in use.",
                        item_ref=tid,
                    )
                else:
                    staged_org_codes.add(oslug)

            anc_codes: set[str] = set()
            p_name: str | None = None
            if parent_obj is not None:
                anc_codes = set(unit_codes_up(parent_obj))
                p_name = parent_obj.name
            elif isinstance(parent_ref, str) and parent_ref in org_meta_by_ref:
                anc_codes = set(org_meta_by_ref[parent_ref]["ancestor_codes"])
                p_name = org_meta_by_ref[parent_ref]["name"]
            if ocode and slugify(ocode):
                anc_codes.add(slugify(ocode))

            staged_orgs_by_tid[tid] = {
                **spec,
                "temp_id": tid,
                "name": oname,
                "type": otype,
                "resolved_parent_ref": parent_ref,
            }
            org_meta_by_ref[tid] = {
                "ref": tid,
                "name": oname or tid,
                "type": otype,
                "is_new": True,
                "parent_ref": parent_ref,
                "parent_name": p_name,
                "ancestor_codes": anc_codes,
            }
            return tid

        if mode == "existing":
            ex_id = _as_int(org_step.get("existing_org_unit_id"))
            if ex_id is None and parent_project is not None:
                ex_id = parent_project.org_unit_id
            if ex_id is None:
                add_err("org_structure", "existing_org_unit_id", _("Choose the unit in charge of the project."))
            else:
                owning_existing_org = (
                    OrgUnit.objects.select_related("parent").filter(pk=ex_id).first()
                )
                if owning_existing_org is None:
                    add_err("org_structure", "existing_org_unit_id", "Selected org unit does not exist.")
                elif not owning_existing_org.is_active:
                    add_err("org_structure", "existing_org_unit_id", "Selected org unit is inactive.")
                else:
                    owning_org_ref = owning_existing_org.id
                    owning_org_name = owning_existing_org.name
                    owning_org_type = owning_existing_org.type
                    owning_org_parent_name = (
                        owning_existing_org.parent.name if owning_existing_org.parent_id else None
                    )
                    _register_existing_org_meta(owning_existing_org)
                    if not is_tech:
                        if owning_existing_org.type not in CLUB_UNIT_TYPES:
                            add_err(
                                "org_structure",
                                "existing_org_unit_id",
                                f"Club projects must belong to a club_department or club_pole (got '{owning_existing_org.type}').",
                            )
                        else:
                            _register_participating_dept(owning_existing_org.id)
                    else:
                        if owning_existing_org.type != OrgUnitType.TECHNICAL_TEAM:
                            add_err(
                                "org_structure",
                                "existing_org_unit_id",
                                f"Technical projects must belong to a technical_team (got '{owning_existing_org.type}').",
                            )
                        else:
                            proj_dept = OrgUnitService.get_project_department()
                            if proj_dept is not None and owning_existing_org.parent_id != proj_dept.id:
                                add_err(
                                    "org_structure",
                                    "existing_org_unit_id",
                                    f"Technical team '{owning_existing_org.name}' must be directly under "
                                    f"'{proj_dept.name}' (code='{proj_dept.code}').",
                                )
                        if (
                            parent_project is not None
                            and owning_existing_org.id != parent_project.org_unit_id
                        ):
                            add_err(
                                "org_structure",
                                "existing_org_unit_id",
                                "A Part project must share its parent Program's owning team org unit.",
                            )
                        elif hierarchy_role == ProjectHierarchyRole.PROGRAM:
                            add_err(
                                "org_structure",
                                "mode",
                                _("A Program always has its own new unit, under the Project Department."),
                            )
                        tech_subtree_refs.add(owning_existing_org.id)

        elif mode == "new":
            if parent_project is not None:
                add_err(
                    "org_structure",
                    "mode",
                    "Part projects (with parent_project_id) must reuse their parent Program's owning org unit.",
                )
            new_spec = org_step.get("new_org_unit")
            if not isinstance(new_spec, dict):
                add_err("org_structure", "new_org_unit", "new_org_unit specification is required when mode='new'.")
            else:
                proj_dept = OrgUnitService.get_project_department()
                if not is_tech:
                    # Club mode='new': allow ANY active club_department or club_pole as parent
                    # (matching OrgUnitService.ALLOWED_PARENT_TYPES, defaulting to dept-projet).
                    parent_id = _as_int(new_spec.get("parent_id")) or (
                        proj_dept.id if proj_dept else None
                    )
                    parent_obj = (
                        OrgUnit.objects.select_related("parent").filter(pk=parent_id, is_active=True).first()
                        if parent_id
                        else None
                    )
                    if parent_obj is None:
                        add_err(
                            "org_structure",
                            "parent_id",
                            "A valid active parent Club Department or Club Pole is required.",
                        )
                    elif parent_obj.type not in ALLOWED_PARENT_TYPES[OrgUnitType.CLUB_POLE]:
                        add_err(
                            "org_structure",
                            "parent_id",
                            f"A new club pole must be placed under an active club_department or club_pole (got '{parent_obj.type}').",
                        )
                    tid = _validate_new_org_spec(
                        "org_structure",
                        new_spec,
                        expected_types=frozenset({OrgUnitType.CLUB_POLE}),
                        parent_ref=parent_obj.id if parent_obj else None,
                        parent_obj=parent_obj,
                        parent_type_known=parent_obj.type if parent_obj else None,
                        default_type=OrgUnitType.CLUB_POLE,
                    )
                    if tid:
                        owning_new_org_spec = staged_orgs_by_tid[tid]
                        owning_org_ref = tid
                        owning_org_name = owning_new_org_spec["name"]
                        owning_org_type = owning_new_org_spec["type"]
                        owning_org_parent_name = parent_obj.name if parent_obj else None
                        _register_participating_dept(tid)
                else:
                    parent_id = _as_int(new_spec.get("parent_id")) or (
                        proj_dept.id if proj_dept else None
                    )
                    parent_obj = (
                        OrgUnit.objects.select_related("parent").filter(pk=parent_id, is_active=True).first()
                        if parent_id
                        else None
                    )
                    if parent_obj is None:
                        add_err(
                            "org_structure",
                            "parent_id",
                            "Active Project Department ('dept-projet') is required as parent of a technical_team.",
                        )
                    elif proj_dept is not None and parent_obj.id != proj_dept.id:
                        add_err(
                            "org_structure",
                            "parent_id",
                            f"Every technical_team org unit must have '{proj_dept.name}' "
                            f"(code='{proj_dept.code}') as its parent.",
                        )
                    tid = _validate_new_org_spec(
                        "org_structure",
                        new_spec,
                        expected_types=frozenset({OrgUnitType.TECHNICAL_TEAM}),
                        parent_ref=parent_obj.id if parent_obj else None,
                        parent_obj=parent_obj,
                        parent_type_known=parent_obj.type if parent_obj else None,
                        default_type=OrgUnitType.TECHNICAL_TEAM,
                    )
                    if tid:
                        owning_new_org_spec = staged_orgs_by_tid[tid]
                        owning_org_ref = tid
                        owning_org_name = owning_new_org_spec["name"]
                        owning_org_type = owning_new_org_spec["type"]
                        owning_org_parent_name = parent_obj.name if parent_obj else None
                        tech_subtree_refs.add(tid)
        else:
            add_err("org_structure", "mode", "org_structure.mode must be 'existing' or 'new'.")

        if not is_tech:
            for pole in org_step.get("new_child_poles") or []:
                if not isinstance(pole, dict):
                    add_err("org_structure", "new_child_poles", "Each child pole must be an object.")
                    continue
                p_ref = _norm_ref(pole.get("parent_ref")) or owning_org_ref
                p_obj = None
                p_type = None
                if isinstance(p_ref, int):
                    p_obj = OrgUnit.objects.select_related("parent").filter(pk=p_ref, is_active=True).first()
                    p_type = p_obj.type if p_obj else None
                elif isinstance(p_ref, str) and p_ref in staged_orgs_by_tid:
                    p_type = staged_orgs_by_tid[p_ref]["type"]
                tid = _validate_new_org_spec(
                    "org_structure",
                    pole,
                    expected_types=frozenset({OrgUnitType.CLUB_POLE}),
                    parent_ref=p_ref,
                    parent_obj=p_obj,
                    parent_type_known=p_type,
                    default_type=OrgUnitType.CLUB_POLE,
                )
                if tid:
                    _register_participating_dept(tid)

            for extra_ref in org_step.get("participating_org_unit_ids") or []:
                ex_id = _as_int(extra_ref)
                if ex_id is not None:
                    u = OrgUnit.objects.select_related("parent").filter(pk=ex_id, is_active=True).first()
                    if u is None:
                        add_err(
                            "org_structure",
                            "participating_org_unit_ids",
                            f"Participating org unit id={ex_id} does not exist or is inactive.",
                            item_ref=str(ex_id),
                        )
                    elif u.type not in CLUB_UNIT_TYPES:
                        add_err(
                            "org_structure",
                            "participating_org_unit_ids",
                            f"Club project cannot link non-club org unit '{u.name}' (type='{u.type}').",
                            item_ref=str(ex_id),
                        )
                    else:
                        _register_existing_org_meta(u)
                        _register_participating_dept(u.id)
                elif isinstance(extra_ref, str) and extra_ref in staged_orgs_by_tid:
                    _register_participating_dept(extra_ref)
                else:
                    add_err(
                        "org_structure",
                        "participating_org_unit_ids",
                        f"Unknown participating org unit reference '{extra_ref}'.",
                        item_ref=str(extra_ref),
                    )

        # --------------------------------------------------------------
        # Step 3: child_departments (Workflow B only)
        # --------------------------------------------------------------
        if is_tech:
            child_depts_step = payload.get("child_departments") or {}
            existing_desc_ids: set[int] = (
                set(owning_existing_org.descendant_ids()) if owning_existing_org is not None else set()
            )
            for raw_did in child_depts_step.get("existing_org_unit_ids") or []:
                did = _as_int(raw_did)
                if did is None:
                    add_err(
                        "child_departments",
                        "existing_org_unit_ids",
                        f"Invalid department ID '{raw_did}'.",
                        item_ref=str(raw_did),
                    )
                    continue
                dept = OrgUnit.objects.select_related("parent").filter(pk=did, is_active=True).first()
                if dept is None:
                    add_err(
                        "child_departments",
                        "existing_org_unit_ids",
                        f"Department id={did} does not exist or is inactive.",
                        item_ref=str(did),
                    )
                elif dept.type != OrgUnitType.TECHNICAL_DEPARTMENT:
                    add_err(
                        "child_departments",
                        "existing_org_unit_ids",
                        f"Org unit '{dept.name}' must be a technical department (technical_department).",
                        item_ref=str(did),
                    )
                elif owning_existing_org is None or dept.id not in existing_desc_ids:
                    add_err(
                        "child_departments",
                        "existing_org_unit_ids",
                        f"Department '{dept.name}' does not belong to this project's owning technical team subtree.",
                        item_ref=str(did),
                    )
                else:
                    _register_existing_org_meta(dept)
                    _register_participating_dept(dept.id)
                    tech_subtree_refs.add(dept.id)

            owning_team_type = (
                owning_existing_org.type
                if owning_existing_org is not None
                else (owning_new_org_spec["type"] if owning_new_org_spec else OrgUnitType.TECHNICAL_TEAM)
            )
            allowed_child_types = frozenset({OrgUnitType.TECHNICAL_DEPARTMENT})
            default_child_type = OrgUnitType.TECHNICAL_DEPARTMENT

            for dspec in child_depts_step.get("new_departments") or []:
                if not isinstance(dspec, dict):
                    add_err("child_departments", "new_departments", "Each new department must be an object.")
                    continue
                tid = _validate_new_org_spec(
                    "child_departments",
                    dspec,
                    expected_types=allowed_child_types,
                    parent_ref=owning_org_ref,
                    parent_obj=owning_existing_org,
                    parent_type_known=owning_team_type,
                    default_type=default_child_type,
                )
                if tid:
                    _register_participating_dept(tid)
                    tech_subtree_refs.add(tid)

            if not participating_dept_refs:
                add_warn(
                    "child_departments",
                    "departments",
                    _("No department yet. You can add them after the launch."),
                )

        is_program_draft = is_tech and hierarchy_role == ProjectHierarchyRole.PROGRAM
        is_part_draft = is_tech and hierarchy_role == ProjectHierarchyRole.PART
        program_team_board_ref: int | str | None = None
        if is_program_draft:
            child_depts_check = payload.get("child_departments") or {}
            for dspec in child_depts_check.get("new_departments") or []:
                if _is_staged_team_board_dept(dspec):
                    cand_tid = (dspec.get("temp_id") or "").strip()
                    if cand_tid in participating_dept_set:
                        program_team_board_ref = cand_tid
                        break
            if program_team_board_ref is None and owning_existing_org is not None:
                ex_board = ProjectService.find_team_board(owning_existing_org)
                if ex_board is not None and ex_board.id in participating_dept_set:
                    program_team_board_ref = ex_board.id
            if program_team_board_ref is None:
                add_err(
                    "child_departments",
                    "team_board",
                    "Every Technical Program must include a Team Board department.",
                )

        # All org unit refs valid for roles/memberships (participating depts + owning team)
        valid_org_refs: set[int | str] = set(participating_dept_set)
        if owning_org_ref is not None:
            valid_org_refs.add(owning_org_ref)

        # --------------------------------------------------------------
        # Step 4: subsystems & per-subsystem lifecycle steps (Workflow B only)
        # --------------------------------------------------------------
        staged_subs_by_tid: dict[str, dict] = {}
        cloned_subs_by_ref: dict[str, dict] = {}
        all_subsystems_by_ref: dict[str, dict] = {}
        planned_clone_count = 0
        staged_custom_lc_names: set[str] = set()
        total_subsystem_lifecycle_steps = 0

        if is_tech:
            subs_step = payload.get("subsystems") or {}
            global_step_objs = _global_lifecycle_steps()
            allowed_step_templates = {s.id: s for s in global_step_objs}
            if parent_project is not None:
                for pstep in LifecycleStep.objects.filter(project_id=parent_project.id):
                    allowed_step_templates[pstep.id] = pstep
            global_templates = allowed_step_templates

            def _validate_lc_spec(raw_spec: Any, *, ref_label: str) -> int:
                if raw_spec is None:
                    return len(global_templates)
                if isinstance(raw_spec, list):
                    spec = {"mode": "custom", "selected_steps": raw_spec}
                elif isinstance(raw_spec, dict):
                    spec = raw_spec
                else:
                    add_err(
                        "subsystems",
                        "lifecycle_steps",
                        "lifecycle_steps must be an object or list of step specs.",
                        item_ref=ref_label,
                    )
                    return 0

                custom_defs = spec.get("custom_steps") or []
                raw_sel = spec.get("selected_steps")
                if raw_sel is None:
                    raw_sel = spec.get("steps")

                lc_mode = (spec.get("mode") or "").strip().lower()
                if not lc_mode:
                    if spec.get("use_default") is True:
                        lc_mode = "default"
                    elif raw_sel is not None or custom_defs:
                        lc_mode = "custom"
                    else:
                        lc_mode = "default"

                if lc_mode not in ("default", "custom"):
                    add_err(
                        "subsystems",
                        "lifecycle_steps",
                        f"Invalid lifecycle mode '{lc_mode}'. Allowed: 'default', 'custom'.",
                        item_ref=ref_label,
                    )
                    return 0

                local_custom_by_tid: dict[str, dict] = {}
                local_custom_names: set[str] = set()
                for cspec in custom_defs:
                    if not isinstance(cspec, dict):
                        add_err(
                            "subsystems",
                            "lifecycle_steps",
                            "Each custom step must be an object.",
                            item_ref=ref_label,
                        )
                        continue
                    tid = (cspec.get("temp_id") or "").strip()
                    if tid:
                        if not _is_temp_id(tid, "tmp-lc-"):
                            add_err(
                                "subsystems",
                                "lifecycle_steps",
                                "Custom lifecycle step temp_id must start with 'tmp-lc-'.",
                                item_ref=tid,
                            )
                            continue
                        if tid in local_custom_by_tid:
                            add_err(
                                "subsystems",
                                "lifecycle_steps",
                                f"Duplicate temp_id '{tid}'.",
                                item_ref=tid,
                            )
                            continue
                    cname = (cspec.get("name") or "").strip()
                    if not cname:
                        add_err(
                            "subsystems",
                            "lifecycle_steps",
                            _("Give the step a name."),
                            item_ref=tid or ref_label,
                        )
                    elif cname.lower() in local_custom_names:
                        add_err(
                            "subsystems",
                            "lifecycle_steps",
                            f"Duplicate custom lifecycle step name '{cname}' on subsystem.",
                            item_ref=tid or ref_label,
                        )
                    else:
                        local_custom_names.add(cname.lower())
                        staged_custom_lc_names.add(cname.lower())
                    if tid:
                        local_custom_by_tid[tid] = {**cspec, "temp_id": tid, "name": cname}

                if lc_mode == "custom":
                    sel = raw_sel or []
                    if not sel and not custom_defs:
                        add_err(
                            "subsystems",
                            "lifecycle_steps",
                            _("Choose or add at least one lifecycle step."),
                            item_ref=ref_label,
                        )
                        return 0
                    if sel:
                        seen_refs: set[int | str] = set()
                        seen_orders: set[int] = set()
                        for idx, entry in enumerate(sel, start=1):
                            if not isinstance(entry, dict):
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    "Each selected step must be an object.",
                                    item_ref=ref_label,
                                )
                                continue
                            sid = _as_int(entry.get("lifecycle_step_id"))
                            tid = (entry.get("temp_id") or "").strip() or None
                            inline_name = (entry.get("name") or "").strip() or None
                            provided = sum(1 for v in (sid, tid, inline_name) if v is not None)
                            if provided != 1:
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    "Provide exactly one of 'lifecycle_step_id', 'temp_id', or inline 'name'.",
                                    item_ref=ref_label,
                                )
                                continue
                            ref: int | str = sid if sid is not None else (tid or f"name:{inline_name.lower()}")  # type: ignore[union-attr]
                            if ref in seen_refs:
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    f"Duplicate lifecycle step reference '{ref}'.",
                                    item_ref=ref_label,
                                )
                                continue
                            seen_refs.add(ref)

                            if sid is not None and sid not in global_templates:
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    f"LifecycleStep id={sid} is not a global default template step.",
                                    item_ref=ref_label,
                                )
                            if tid is not None and tid not in local_custom_by_tid:
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    f"Referenced custom lifecycle step '{tid}' is not defined in custom_steps.",
                                    item_ref=ref_label,
                                )
                            if inline_name is not None:
                                staged_custom_lc_names.add(inline_name.lower())

                            order = entry.get("step_order", idx)
                            if isinstance(order, bool) or not isinstance(order, int) or order < 1:
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    "step_order must be a positive integer.",
                                    item_ref=ref_label,
                                )
                            elif order in seen_orders:
                                add_err(
                                    "subsystems",
                                    "lifecycle_steps",
                                    f"Duplicate step_order {order} in subsystem lifecycle steps.",
                                    item_ref=ref_label,
                                )
                            else:
                                seen_orders.add(order)
                        return len(seen_refs)
                    return len(custom_defs)

                cnt = len(global_templates) + len(custom_defs)
                if cnt == 0:
                    add_warn(
                        "subsystems",
                        "lifecycle_steps",
                        "No global default template lifecycle steps exist yet.",
                        item_ref=ref_label,
                    )
                return cnt

            default_lc_spec = subs_step.get("default_lifecycle_steps")
            default_lc_count = _validate_lc_spec(
                default_lc_spec, ref_label="default_lifecycle_steps"
            )

            # Technical Programs AND Parts may both own subsystems directly.
            # 4a. Selected existing subsystems (individual blueprint selection per department)
            seen_src_sub_ids: set[int] = set()
            selected_existing_raw = subs_step.get("selected_existing_subsystems") or []
            if selected_existing_raw:
                req_src_ids = [
                    sid
                    for item in selected_existing_raw
                    if isinstance(item, dict) and (sid := _as_int(item.get("source_subsystem_id"))) is not None
                ]
                src_sub_objs = {
                    s.id: s
                    for s in Subsystem.objects.filter(id__in=req_src_ids).select_related("project", "org_unit")
                }
                src_steps_map = LifecycleService.applicable_steps_by_subsystems(list(src_sub_objs.keys()))

                for idx, item in enumerate(selected_existing_raw):
                    iref = f"sel-sub-{idx + 1}"
                    if not isinstance(item, dict):
                        add_err("subsystems", "selected_existing_subsystems", "Each selected subsystem must be an object.", item_ref=iref)
                        continue
                    sid = _as_int(item.get("source_subsystem_id"))
                    if sid is None or sid not in src_sub_objs:
                        add_err(
                            "subsystems",
                            "selected_existing_subsystems",
                            f"Selected existing subsystem id={item.get('source_subsystem_id')} does not exist.",
                            item_ref=iref,
                        )
                        continue
                    if sid in seen_src_sub_ids:
                        add_err(
                            "subsystems",
                            "selected_existing_subsystems",
                            f"Subsystem '{src_sub_objs[sid].name}' is selected more than once.",
                            item_ref=f"tmp-clone-sub-{sid}",
                        )
                        continue
                    seen_src_sub_ids.add(sid)
                    src_sub = src_sub_objs[sid]
                    cref = (item.get("clone_ref") or f"tmp-clone-sub-{sid}").strip()
                    target_ou = _norm_ref(item.get("org_unit_ref"))
                    if target_ou is None:
                        target_ou = src_sub.org_unit_id
                    if target_ou not in participating_dept_set:
                        add_err(
                            "subsystems",
                            "selected_existing_subsystems",
                            f"Selected subsystem '{src_sub.name}' maps to department '{target_ou}', "
                            "which is not in this project's participating technical departments.",
                            item_ref=cref,
                        )
                        continue

                    inherited_steps = [
                        {
                            "step_order": r.step_order,
                            "name": r.lifecycle_step.display_name,
                            "is_validation_step": r.effective_is_validation_step,
                            "is_custom": r.lifecycle_step.is_custom,
                        }
                        for r in src_steps_map.get(sid, [])
                    ] or _preview_lifecycle_steps_for_spec(None, global_step_objs)

                    entry_meta = {
                        "ref": cref,
                        "source": "existing_clone",
                        "source_subsystem_id": sid,
                        "source_project_id": src_sub.project_id,
                        "source_project_name": src_sub.project.name,
                        "source_parent_id": src_sub.parent_subsystem_id,
                        "name": src_sub.name,
                        "resolved_org_ref": target_ou,
                        "parent_ref": None,  # linked right after all clones are indexed
                        "lifecycle_steps_preview": inherited_steps,
                    }
                    cloned_subs_by_ref[cref] = entry_meta
                    all_subsystems_by_ref[cref] = entry_meta
                    planned_clone_count += 1
                    total_subsystem_lifecycle_steps += len(inherited_steps)

                # Resolve parent-child relationships among selected existing clones sharing target dept
                clone_ref_by_src_id = {
                    meta["source_subsystem_id"]: ref for ref, meta in cloned_subs_by_ref.items()
                }
                for _cref, meta in cloned_subs_by_ref.items():
                    spid = meta["source_parent_id"]
                    if spid is not None and spid in clone_ref_by_src_id:
                        pref = clone_ref_by_src_id[spid]
                        if cloned_subs_by_ref[pref]["resolved_org_ref"] == meta["resolved_org_ref"]:
                            meta["parent_ref"] = pref

            # 4b. Legacy blueprint clones (`clones: [{source_project_id, ...}]`)
            for cidx, clone_spec in enumerate(subs_step.get("clones") or []):
                cref_err = f"clone-{cidx + 1}"
                if not isinstance(clone_spec, dict):
                    add_err("subsystems", "clones", "Each clone entry must be an object.", item_ref=cref_err)
                    continue
                if clone_spec.get("lifecycle_steps") is not None:
                    _validate_lc_spec(clone_spec.get("lifecycle_steps"), ref_label=cref_err)
                src_pid = _as_int(clone_spec.get("source_project_id"))
                if src_pid is None or not Project.objects.filter(pk=src_pid).exists():
                    add_err(
                        "subsystems",
                        "source_project_id",
                        "Blueprint source_project_id does not exist.",
                        item_ref=cref_err,
                    )
                    continue
                src_qs = Subsystem.objects.filter(project_id=src_pid).select_related("project", "org_unit")
                src_ids = clone_spec.get("source_subsystem_ids")
                if src_ids is not None:
                    clean_ids = [i for i in (_as_int(x) for x in src_ids) if i is not None]
                    src_qs = src_qs.filter(id__in=clean_ids)
                matched_src = list(src_qs)
                if not matched_src:
                    add_err(
                        "subsystems",
                        "source_subsystem_ids",
                        "No matching source subsystems found to clone.",
                        item_ref=cref_err,
                    )
                    continue
                raw_mapping = clone_spec.get("org_unit_mapping") or {}
                norm_mapping: dict[int, int | str] = {}
                for k, v in raw_mapping.items():
                    ki = _as_int(k)
                    if ki is None:
                        continue
                    nval = _norm_ref(v)
                    if nval is not None:
                        norm_mapping[ki] = nval

                mapping_valid = True
                for src_sub in matched_src:
                    mapped_target = norm_mapping.get(src_sub.org_unit_id, src_sub.org_unit_id)
                    if mapped_target not in participating_dept_set:
                        add_err(
                            "subsystems",
                            "org_unit_mapping",
                            f"Cloned subsystem '{src_sub.name}' maps to department '{mapped_target}', "
                            "which is not in this project's participating technical departments.",
                            item_ref=cref_err,
                        )
                        mapping_valid = False
                        break
                if not mapping_valid:
                    continue

                src_steps_map = LifecycleService.applicable_steps_by_subsystems([s.id for s in matched_src])
                local_src_refs: dict[int, str] = {}
                for src_sub in matched_src:
                    if src_sub.id in seen_src_sub_ids:
                        continue
                    seen_src_sub_ids.add(src_sub.id)
                    mapped_target = norm_mapping.get(src_sub.org_unit_id, src_sub.org_unit_id)
                    sub_ref = f"tmp-clone-sub-{src_sub.id}"
                    local_src_refs[src_sub.id] = sub_ref
                    lc_preview = (
                        _preview_lifecycle_steps_for_spec(clone_spec.get("lifecycle_steps"), global_step_objs)
                        if clone_spec.get("lifecycle_steps") is not None
                        else [
                            {
                                "step_order": r.step_order,
                                "name": r.lifecycle_step.display_name,
                                "is_validation_step": r.effective_is_validation_step,
                                "is_custom": r.lifecycle_step.is_custom,
                            }
                            for r in src_steps_map.get(src_sub.id, [])
                        ]
                        or _preview_lifecycle_steps_for_spec(None, global_step_objs)
                    )
                    entry_meta = {
                        "ref": sub_ref,
                        "source": "existing_clone",
                        "source_subsystem_id": src_sub.id,
                        "source_project_id": src_sub.project_id,
                        "source_project_name": src_sub.project.name,
                        "source_parent_id": src_sub.parent_subsystem_id,
                        "name": src_sub.name,
                        "resolved_org_ref": mapped_target,
                        "parent_ref": None,
                        "lifecycle_steps_preview": lc_preview,
                    }
                    cloned_subs_by_ref[sub_ref] = entry_meta
                    all_subsystems_by_ref[sub_ref] = entry_meta
                    planned_clone_count += 1
                    total_subsystem_lifecycle_steps += len(lc_preview)

                for src_sub in matched_src:
                    sref = local_src_refs.get(src_sub.id)
                    pref = local_src_refs.get(src_sub.parent_subsystem_id) if src_sub.parent_subsystem_id else None
                    if sref and pref and cloned_subs_by_ref[pref]["resolved_org_ref"] == cloned_subs_by_ref[sref]["resolved_org_ref"]:
                        cloned_subs_by_ref[sref]["parent_ref"] = pref

            # 4c. Newly created subsystems (must configure lifecycle steps — default or custom)
            staged_sub_codes: set[str] = set()
            for sspec in subs_step.get("new_subsystems") or []:
                if not isinstance(sspec, dict):
                    add_err("subsystems", "new_subsystems", "Each staged subsystem must be an object.")
                    continue
                tid = (sspec.get("temp_id") or "").strip()
                if not _is_temp_id(tid, "tmp-sub-"):
                    add_err(
                        "subsystems",
                        "temp_id",
                        "New subsystem requires temp_id starting with 'tmp-sub-'.",
                        item_ref=tid or None,
                    )
                    continue
                if tid in staged_subs_by_tid:
                    add_err("subsystems", "temp_id", f"Duplicate temp_id '{tid}'.", item_ref=tid)
                    continue
                sname = (sspec.get("name") or "").strip()
                if not sname:
                    add_err("subsystems", "name", _("Give the subsystem a name."), item_ref=tid)

                scode = (sspec.get("code") or "").strip()
                if scode:
                    if scode in staged_sub_codes or Subsystem.objects.filter(code=scode).exists():
                        add_err(
                            "subsystems",
                            "code",
                            f"Subsystem code '{scode}' is already in use.",
                            item_ref=tid,
                        )
                    else:
                        staged_sub_codes.add(scode)

                raw_ou = sspec.get("org_unit_ref")
                ou_ref = _norm_ref(raw_ou)
                if ou_ref not in participating_dept_set:
                    add_err(
                        "subsystems",
                        "org_unit_ref",
                        _("Choose one of the project's departments for this subsystem."),
                        item_ref=tid,
                    )

                sstatus = sspec.get("status") or SubsystemStatus.PLANNED
                if sstatus not in SubsystemStatus.values:
                    add_err(
                        "subsystems",
                        "status",
                        f"Invalid subsystem status '{sstatus}'.",
                        item_ref=tid,
                    )

                eff_lc = sspec.get("lifecycle_steps") if sspec.get("lifecycle_steps") is not None else default_lc_spec
                if sspec.get("lifecycle_steps") is not None:
                    total_subsystem_lifecycle_steps += _validate_lc_spec(
                        sspec.get("lifecycle_steps"), ref_label=tid
                    )
                else:
                    total_subsystem_lifecycle_steps += default_lc_count

                lc_preview = _preview_lifecycle_steps_for_spec(eff_lc, global_step_objs)
                entry_meta = {
                    **sspec,
                    "ref": tid,
                    "temp_id": tid,
                    "source": "new",
                    "source_project_name": None,
                    "name": sname,
                    "resolved_org_ref": ou_ref,
                    "parent_ref": (sspec.get("parent_subsystem_ref") or "").strip() or None,
                    "lifecycle_steps_preview": lc_preview,
                }
                staged_subs_by_tid[tid] = entry_meta
                all_subsystems_by_ref[tid] = entry_meta

            _unused, cyclic_tids = _topological_sort_subsystems(list(staged_subs_by_tid.values()))
            for ctid in set(cyclic_tids):
                add_err("subsystems", "parent_subsystem_ref", "Circular subsystem hierarchy detected.", item_ref=ctid)

            for tid, sspec in staged_subs_by_tid.items():
                pref = sspec.get("parent_ref")
                if not pref:
                    continue
                if pref == tid:
                    add_err("subsystems", "parent_subsystem_ref", "A subsystem cannot be its own parent.", item_ref=tid)
                    continue
                if pref not in all_subsystems_by_ref:
                    add_err(
                        "subsystems",
                        "parent_subsystem_ref",
                        f"Parent subsystem '{pref}' was not found in selected or new subsystems.",
                        item_ref=tid,
                    )
                    continue
                if all_subsystems_by_ref[pref]["resolved_org_ref"] != sspec["resolved_org_ref"]:
                    add_err(
                        "subsystems",
                        "parent_subsystem_ref",
                        _("The parent subsystem must be in the same department."),
                        item_ref=tid,
                    )
                    continue
                depth = 0
                cur: str | None = pref
                seen = {tid}
                while cur and cur in all_subsystems_by_ref and cur not in seen:
                    seen.add(cur)
                    depth += 1
                    cur = all_subsystems_by_ref[cur].get("parent_ref")
                if depth >= MAX_SUBSYSTEM_DEPTH:
                    add_err(
                        "subsystems",
                        "parent_subsystem_ref",
                        f"Subsystem hierarchy cannot exceed max depth {MAX_SUBSYSTEM_DEPTH}.",
                        item_ref=tid,
                    )

        # Each project has its own subsystems, so one name is used once per department within it.
        seen_sub_names: set[tuple[Any, str]] = set()
        for sref, meta in all_subsystems_by_ref.items():
            name_key = (meta.get("resolved_org_ref"), (meta.get("name") or "").strip().lower())
            if name_key[1] and name_key in seen_sub_names:
                add_err(
                    "subsystems",
                    "name",
                    _("This project already has a subsystem named “%(name)s” in this department.")
                    % {"name": meta["name"]},
                    item_ref=sref,
                )
            seen_sub_names.add(name_key)

        # --------------------------------------------------------------
        # Step 5: roles (Predefined Operational Permission Groups + Dept/Subsystem Scoping)
        # --------------------------------------------------------------
        roles_step = payload.get("roles") or {}
        selected_roles_meta: list[dict] = []

        allowed_role_project_ids = {None}
        if parent_project is not None:
            allowed_role_project_ids.add(parent_project.id)

        # Backward-compatible flat selected_role_ids
        for raw_rid in roles_step.get("selected_role_ids") or []:
            rid = _as_int(raw_rid)
            r_obj = Role.objects.filter(pk=rid).first() if rid is not None else None
            if r_obj is None:
                add_err(
                    "roles",
                    "selected_role_ids",
                    f"Selected role id={raw_rid} does not exist.",
                    item_ref=str(raw_rid),
                )
            elif r_obj.project_id not in allowed_role_project_ids:
                add_err(
                    "roles",
                    "selected_role_ids",
                    f"Role '{r_obj.name}' belongs to another project and cannot be reused here.",
                    item_ref=str(raw_rid),
                )
            else:
                selected_roles_meta.append(
                    {
                        "ref": r_obj.id,
                        "name": r_obj.name,
                        "role_type": r_obj.role_type,
                        "org_unit_ref": r_obj.org_unit_id,
                        "subsystem_ref": None,
                        "is_new": False,
                    }
                )

        # New Technical Programs define their own Team Board + department roles (no external catalog role reuse).
        if is_program_draft and mode == "new" and (
            (roles_step.get("selected_roles") or []) or (roles_step.get("selected_role_ids") or [])
        ):
            add_err(
                "roles",
                "selected_roles",
                "New Technical Programs must not select external club or team catalog roles; "
                "use the automatically created Team Board roles and program-specific roles instead.",
            )

        # Structured selected_roles (linked to chosen dept/subsystem)
        for idx, item in enumerate(roles_step.get("selected_roles") or []):
            iref = f"sel-role-{idx + 1}"
            if not isinstance(item, dict):
                add_err("roles", "selected_roles", "Each selected role must be an object.", item_ref=iref)
                continue
            rid = _as_int(item.get("role_id"))
            r_obj = Role.objects.filter(pk=rid).first() if rid is not None else None
            if r_obj is None:
                add_err("roles", "selected_roles", f"Selected role id={item.get('role_id')} does not exist.", item_ref=iref)
                continue
            if r_obj.project_id not in allowed_role_project_ids:
                add_err(
                    "roles",
                    "selected_roles",
                    f"Role '{r_obj.name}' belongs to another project and cannot be reused here.",
                    item_ref=iref,
                )
                continue
            ou_ref = _norm_ref(item.get("org_unit_ref"))
            sub_ref = (item.get("subsystem_ref") or "").strip() or None
            if sub_ref is not None:
                add_err("roles", "subsystem_ref", _role_not_on_subsystem(), item_ref=iref)
            if ou_ref is not None and ou_ref not in valid_org_refs:
                add_err("roles", "org_unit_ref", f"Target department '{ou_ref}' is not in this project.", item_ref=iref)
            selected_roles_meta.append(
                {
                    "ref": r_obj.id,
                    "name": r_obj.name,
                    "role_type": r_obj.role_type,
                    "org_unit_ref": ou_ref,
                    "subsystem_ref": sub_ref,
                    "is_new": False,
                }
            )

        predefined_groups_by_id = {
            g.id: g for g in Group.objects.filter(name__in=PREDEFINED_PERMISSION_GROUPS)
        }
        predefined_groups_by_name = {g.name: g for g in predefined_groups_by_id.values()}
        actor_is_club_admin = is_club_system_admin(actor)

        staged_roles_by_tid: dict[str, dict] = {}
        staged_role_names: set[str] = set()
        staged_role_codes: set[str] = set()

        for rspec in roles_step.get("new_roles") or []:
            if not isinstance(rspec, dict):
                add_err("roles", "new_roles", "Each new role must be an object.")
                continue
            tid = (rspec.get("temp_id") or "").strip()
            if not _is_temp_id(tid, "tmp-role-"):
                add_err(
                    "roles",
                    "temp_id",
                    "New role requires temp_id starting with 'tmp-role-'.",
                    item_ref=tid or None,
                )
                continue
            if tid in staged_roles_by_tid:
                add_err("roles", "temp_id", f"Duplicate temp_id '{tid}'.", item_ref=tid)
                continue

            rname = (rspec.get("name") or "").strip()
            if not rname:
                add_err("roles", "name", _("Give the role a name."), item_ref=tid)
            elif rname.lower() in staged_role_names:
                add_err("roles", "name", _("The name “%(name)s” is used twice.") % {"name": rname}, item_ref=tid)
            else:
                staged_role_names.add(rname.lower())

            rscope = (
                rspec.get("scope")
                or (RoleScope.TECHNICAL if is_tech else RoleScope.CLUB)
            ).strip()
            if rscope not in RoleScope.values:
                add_err("roles", "scope", f"Invalid role scope '{rscope}'.", item_ref=tid)

            pg_obj: Group | None = None
            raw_pg_id = rspec.get("permission_group_id")
            raw_pg_name = (rspec.get("permission_group_name") or "").strip()
            if raw_pg_id is not None:
                pg_id = _as_int(raw_pg_id)
                if pg_id is None or pg_id not in predefined_groups_by_id:
                    add_err(
                        "roles",
                        "permission_group_id",
                        "permission_group_id must reference one of the 7 predefined permission groups.",
                        item_ref=tid,
                    )
                else:
                    pg_obj = predefined_groups_by_id[pg_id]
            elif raw_pg_name:
                if raw_pg_name not in predefined_groups_by_name:
                    add_err(
                        "roles",
                        "permission_group_name",
                        f"Group '{raw_pg_name}' is not in the 7 predefined permission groups.",
                        item_ref=tid,
                    )
                else:
                    pg_obj = predefined_groups_by_name[raw_pg_name]

            # Auto-derive role_type from permission_group when omitted so Department Heads roles
            # properly satisfy head_of_department verification & OrgUnit.head_member sync!
            raw_rtype = (rspec.get("role_type") or "").strip()
            if raw_rtype:
                rtype = raw_rtype
            elif pg_obj is not None:
                rtype = GROUP_TO_DEFAULT_ROLE_TYPE.get(pg_obj.name, MemberRoleType.MEMBER)
            else:
                rtype = MemberRoleType.MEMBER

            if rtype not in MemberRoleType.values:
                add_err("roles", "role_type", f"Invalid role_type '{rtype}'.", item_ref=tid)

            if pg_obj is None:
                default_gname = ROLE_TYPE_TO_GROUP.get(rtype, "Members")
                pg_obj = predefined_groups_by_name.get(default_gname)

            # Validate optional department / subsystem target binding on the new role
            role_ou_ref = _norm_ref(rspec.get("org_unit_ref"))
            role_sub_ref = (rspec.get("subsystem_ref") or "").strip() or None
            if role_sub_ref is not None:
                add_err("roles", "subsystem_ref", _role_not_on_subsystem(), item_ref=tid)
                role_sub_ref = None
            if role_ou_ref is not None and role_ou_ref not in valid_org_refs:
                add_err(
                    "roles",
                    "org_unit_ref",
                    f"Target department '{role_ou_ref}' must belong to this project's org structure.",
                    item_ref=tid,
                )

            scope_lvl = (
                rspec.get("default_scope_level")
                or RoleScopeLevel.DEPARTMENT
            ).strip()
            if scope_lvl not in RoleScopeLevel.values:
                add_err(
                    "roles",
                    "default_scope_level",
                    f"Invalid default_scope_level '{scope_lvl}'.",
                    item_ref=tid,
                )

            if (
                rscope == RoleScope.CLUB
                and (rtype == MemberRoleType.ADMIN or (pg_obj and pg_obj.name == "Admins"))
                and not actor_is_club_admin
            ):
                add_err(
                    "roles",
                    "permission_group_id",
                    "Only a superuser or Club Board Admin may create a global Club Admin role.",
                    item_ref=tid,
                )

            if pg_obj and pg_obj.name in RANKING_GROUPS:
                add_err(
                    "roles",
                    "permission_group_id",
                    "Ranking permission groups cannot be created inside the Project Creation Wizard.",
                    item_ref=tid,
                )

            is_proj_specific = bool(rspec.get("is_project_specific", True))
            if not is_proj_specific and rname and Role.objects.filter(
                project__isnull=True, scope=rscope, name__iexact=rname
            ).exists():
                add_err(
                    "roles",
                    "name",
                    f"A catalog role named '{rname}' already exists in scope '{rscope}'.",
                    item_ref=tid,
                )

            rcode = (rspec.get("code") or "").strip()
            if rcode:
                rslug = slugify(rcode)
                if not rslug:
                    add_err("roles", "code", "Role code must be alphanumeric.", item_ref=tid)
                elif rslug in staged_role_codes or Role.objects.filter(code=rslug).exists():
                    add_err("roles", "code", f"Role code '{rslug}' is already in use.", item_ref=tid)
                else:
                    staged_role_codes.add(rslug)

            can_be_pm = (
                bool(rspec["can_be_project_manager"])
                if "can_be_project_manager" in rspec
                else bool(pg_obj and pg_obj.name == "Project Managers")
            )
            is_leadership = (
                bool(rspec["is_leadership"])
                if "is_leadership" in rspec
                else (rtype in (MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT))
            )
            staged_roles_by_tid[tid] = {
                **rspec,
                "temp_id": tid,
                "name": rname,
                "scope": rscope,
                "role_type": rtype,
                "default_scope_level": scope_lvl,
                "resolved_group": pg_obj,
                "resolved_org_ref": role_ou_ref,
                "resolved_sub_ref": role_sub_ref,
                "can_be_project_manager": can_be_pm,
                "is_leadership": is_leadership,
                "is_project_specific": is_proj_specific,
            }

        # A technical department has one head, so one head role. A Team Board has none: its Team Lead leads it.
        team_board_refs: set[int | str] = set(
            OrgUnit.objects.filter(
                pk__in=[ref for ref in valid_org_refs if isinstance(ref, int)], is_team_board=True
            ).values_list("pk", flat=True)
        )
        if program_team_board_ref is not None:
            team_board_refs.add(program_team_board_ref)
        if is_tech:
            head_role_by_unit: dict[int | str, str] = {}
            for unit_id, role_name in Membership.objects.filter(
                org_unit_id__in=[ref for ref in valid_org_refs if isinstance(ref, int)],
                end_date__isnull=True,
                role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
            ).values_list("org_unit_id", "role__name"):
                head_role_by_unit.setdefault(unit_id, role_name)
            for tid, rspec in staged_roles_by_tid.items():
                oref = rspec["resolved_org_ref"]
                if rspec["role_type"] != MemberRoleType.HEAD_OF_DEPARTMENT or oref is None:
                    continue
                if oref in team_board_refs:
                    add_err(
                        "roles",
                        "role_type",
                        _team_board_has_no_head(org_meta_by_ref.get(oref, {}).get("name", str(oref))),
                        item_ref=tid,
                    )
                    continue
                if oref in head_role_by_unit:
                    add_err(
                        "roles",
                        "role_type",
                        _("“%(unit)s” already has a head role: %(role)s.")
                        % {
                            "unit": org_meta_by_ref.get(oref, {}).get("name", str(oref)),
                            "role": head_role_by_unit[oref],
                        },
                        item_ref=tid,
                    )
                else:
                    head_role_by_unit[oref] = rspec["name"]

        # --------------------------------------------------------------
        # Step 6: Unified Members & Assignments (supports legacy roster + assignments)
        # --------------------------------------------------------------
        ma = _extract_members_and_assignments(payload)
        assign_step_key = ma["step_key"]
        roster_step_key = ma.get("roster_step_key", assign_step_key)

        roster_existing_ids: set[int] = set()
        parsed_ex_mids: list[int] = []
        for raw_mid in ma["existing_member_ids"]:
            mid = _as_int(raw_mid)
            if mid is None:
                add_err(roster_step_key, "existing_member_ids", f"Invalid member ID '{raw_mid}'.", item_ref=str(raw_mid))
            else:
                parsed_ex_mids.append(mid)

        existing_members_map: dict[int, Member] = {
            m.id: m for m in Member.objects.filter(id__in=parsed_ex_mids)
        }
        for mid in parsed_ex_mids:
            m = existing_members_map.get(mid)
            if m is None:
                add_err(roster_step_key, "existing_member_ids", f"Member id={mid} does not exist.", item_ref=str(mid))
            elif not m.is_active:
                add_err(roster_step_key, "existing_member_ids", f"Member '{m}' is inactive.", item_ref=str(mid))
            else:
                roster_existing_ids.add(mid)

        for raw_ou_id in ma["import_from_org_unit_ids"]:
            oid = _as_int(raw_ou_id)
            if oid is None or not OrgUnit.objects.filter(pk=oid, is_active=True).exists():
                add_err(
                    roster_step_key,
                    "import_from_org_unit_ids",
                    f"Import org unit id={raw_ou_id} does not exist or is inactive.",
                    item_ref=str(raw_ou_id),
                )
            else:
                imported = Membership.objects.filter(
                    org_unit_id=oid, end_date__isnull=True, member__is_active=True
                ).values_list("member_id", flat=True)
                roster_existing_ids.update(imported)

        staged_members_by_tid: dict[str, dict] = {}
        staged_emails: dict[str, str] = {}
        candidate_emails: list[str] = []

        for mspec in ma["new_members"]:
            if not isinstance(mspec, dict):
                add_err(roster_step_key, "new_members", "Each new member must be an object.")
                continue
            tid = (mspec.get("temp_id") or "").strip()
            if not _is_temp_id(tid, "tmp-mem-"):
                add_err(
                    roster_step_key,
                    "temp_id",
                    "New member invite requires temp_id starting with 'tmp-mem-'.",
                    item_ref=tid or None,
                )
                continue
            if tid in staged_members_by_tid:
                add_err(roster_step_key, "temp_id", f"Duplicate temp_id '{tid}'.", item_ref=tid)
                continue

            email = (mspec.get("email") or "").strip().lower()
            fname = (mspec.get("first_name") or "").strip()
            lname = (mspec.get("last_name") or "").strip()

            if not email:
                add_err(roster_step_key, "email", _("Give an email address."), item_ref=tid)
            else:
                try:
                    validate_email(email)
                except DjangoValidationError:
                    add_err(roster_step_key, "email", _("“%(email)s” is not a valid email address.") % {"email": email}, item_ref=tid)
                else:
                    if email in staged_emails:
                        add_err(
                            roster_step_key,
                            "email",
                            _("The address “%(email)s” is used twice.") % {"email": email},
                            item_ref=tid,
                        )
                    else:
                        staged_emails[email] = tid
                        candidate_emails.append(email)

            if not fname:
                add_err(roster_step_key, "first_name", _("Give a first name."), item_ref=tid)
            if not lname:
                add_err(roster_step_key, "last_name", _("Give a last name."), item_ref=tid)

            staged_members_by_tid[tid] = {
                **mspec,
                "temp_id": tid,
                "email": email,
                "first_name": fname,
                "last_name": lname,
            }

        if candidate_emails:
            email_check = MemberService.check_emails(candidate_emails)
            for hit in email_check["existing"]:
                tid = staged_emails.get(hit["email"])
                add_err(
                    roster_step_key,
                    "email",
                    _("“%(email)s” is already the address of %(name)s. Choose the existing member instead.")
                    % {"email": hit["email"], "name": f"{hit['first_name']} {hit['last_name']}".strip()},
                    item_ref=tid,
                )

        org_memberships_spec = ma["org_memberships"]
        proj_members_spec = ma["project_members"]
        sub_assigns_spec = ma["subsystem_assignments"]

        def _resolve_member_ref(raw_ref: Any) -> tuple[int | str | None, str | None]:
            mid = _as_int(raw_ref)
            if mid is not None:
                if mid in existing_members_map and existing_members_map[mid].is_active:
                    roster_existing_ids.add(mid)
                    return mid, None
                m = Member.objects.filter(pk=mid, is_active=True).first()
                if m is not None:
                    existing_members_map[mid] = m
                    roster_existing_ids.add(mid)
                    return mid, None
                return None, f"Member id={mid} does not exist or is inactive."
            if isinstance(raw_ref, str) and raw_ref in staged_members_by_tid:
                return raw_ref, None
            return None, f"Unknown member reference '{raw_ref}'."

        def _member_label(mref: int | str) -> str:
            if isinstance(mref, int):
                m = existing_members_map.get(mref) or Member.objects.filter(pk=mref).first()
                if m:
                    return f"{m.first_name} {m.last_name}".strip() or m.email
                return f"#{mref}"
            mspec = staged_members_by_tid.get(mref)
            if mspec:
                return f"{mspec['first_name']} {mspec['last_name']}".strip() or mspec["email"]
            return str(mref)

        role_cache: dict[int, Role] = {}

        def _resolve_role_ref(raw_ref: Any) -> tuple[Role | dict | None, str | None]:
            rid = _as_int(raw_ref)
            if rid is not None:
                r = role_cache.get(rid)
                if r is None:
                    r = Role.objects.select_related("permission_group").filter(pk=rid).first()
                    if r is not None:
                        role_cache[rid] = r
                if r is None:
                    return None, f"Role id={rid} does not exist."
                return r, None
            if isinstance(raw_ref, str) and raw_ref in staged_roles_by_tid:
                return staged_roles_by_tid[raw_ref], None
            return None, f"Unknown role reference '{raw_ref}'."

        def _role_meta(robj: Role | dict) -> tuple[str, str]:
            if isinstance(robj, Role):
                return robj.name, robj.role_type
            return str(robj.get("name") or ""), str(robj.get("role_type") or MemberRoleType.MEMBER)

        def _role_can_be_pm(robj: Role | dict) -> bool:
            if isinstance(robj, Role):
                return bool(robj.can_be_project_manager)
            return bool(robj.get("can_be_project_manager"))

        def _resolve_org_ref(raw_ref: Any) -> tuple[int | str | None, str | None]:
            oid = _as_int(raw_ref)
            if oid is not None:
                if oid in org_meta_by_ref:
                    return oid, None
                u = OrgUnit.objects.select_related("parent").filter(pk=oid, is_active=True).first()
                if u is None:
                    return None, f"Org unit id={oid} does not exist or is inactive."
                _register_existing_org_meta(u)
                return u.id, None
            if isinstance(raw_ref, str) and raw_ref in staged_orgs_by_tid:
                return raw_ref, None
            return None, f"Unknown org unit reference '{raw_ref}'."

        # Pre-resolve all referenced existing members so we can batch-load their active memberships
        for block_list in (org_memberships_spec, proj_members_spec, sub_assigns_spec):
            for entry in block_list:
                if isinstance(entry, dict):
                    mid = _as_int(entry.get("member_ref"))
                    if mid is not None and mid not in existing_members_map:
                        m = Member.objects.filter(pk=mid, is_active=True).first()
                        if m is not None:
                            existing_members_map[mid] = m
                            roster_existing_ids.add(mid)

        existing_primaries: set[int] = set()
        existing_member_orgs: dict[int, set[int]] = defaultdict(set)
        existing_member_unit_codes: dict[int, set[str]] = defaultdict(set)
        planned_member_dept_role_types: dict[tuple[int | str, int | str], set[str]] = defaultdict(set)
        if roster_existing_ids:
            for ms in Membership.objects.filter(
                member_id__in=roster_existing_ids, end_date__isnull=True
            ).select_related("org_unit__parent", "role"):
                existing_member_orgs[ms.member_id].add(ms.org_unit_id)
                existing_member_unit_codes[ms.member_id] |= unit_codes_up(ms.org_unit)
                planned_member_dept_role_types[(ms.member_id, ms.org_unit_id)].add(ms.role.role_type)
                if ms.is_primary:
                    existing_primaries.add(ms.member_id)

        planned_member_orgs: dict[int | str, set[int | str]] = defaultdict(set)
        planned_member_unit_codes: dict[int | str, set[str]] = defaultdict(set)
        for mid, oids in existing_member_orgs.items():
            planned_member_orgs[mid].update(oids)
            planned_member_unit_codes[mid].update(existing_member_unit_codes[mid])

        # Track per-department heads & members and per-subsystem members for verification & tree preview
        dept_heads_preview: dict[int | str, list[dict]] = defaultdict(list)
        dept_members_preview: dict[int | str, list[dict]] = defaultdict(list)
        dept_head_keys: dict[int | str, set[tuple[Any, Any]]] = defaultdict(set)
        dept_member_keys: dict[int | str, set[tuple[Any, Any]]] = defaultdict(set)
        dept_pm_role_keys: set[tuple[Any, Any, str]] = set()
        sub_members_preview: dict[str, list[dict]] = defaultdict(list)
        sub_member_refs: dict[str, set[int | str]] = defaultdict(set)

        def _record_dept_role(
            oref: int | str,
            mref: int | str,
            rname: str,
            rtype: str,
            mlevel: str | None = None,
            *,
            can_be_pm: bool = False,
        ) -> None:
            entry = {
                "member_ref": mref,
                "name": _member_label(mref),
                "role_name": rname,
                "role_type": rtype,
                "member_level": mlevel,
                "is_new_member": isinstance(mref, str),
            }
            if rtype in (MemberRoleType.HEAD_OF_DEPARTMENT, MemberRoleType.ADMIN):
                k = (mref, rname)
                if k not in dept_head_keys[oref]:
                    dept_head_keys[oref].add(k)
                    dept_heads_preview[oref].append(entry)
                if can_be_pm:
                    dept_pm_role_keys.add((oref, mref, rname))
            elif rtype == MemberRoleType.MEMBER:
                k = (mref, rname)
                if k not in dept_member_keys[oref]:
                    dept_member_keys[oref].add(k)
                    dept_members_preview[oref].append(entry)

        # Who already holds a role in the existing departments of the project.
        department_holders: dict[int, list[Membership]] = defaultdict(list)
        for ms in (
            Membership.objects.filter(
                org_unit_id__in=[ref for ref in participating_dept_refs if isinstance(ref, int)],
                end_date__isnull=True,
                member__is_active=True,
            )
            .select_related("member", "role")
            .order_by("id")
        ):
            department_holders[ms.org_unit_id].append(ms)
        leading_types = (MemberRoleType.HEAD_OF_DEPARTMENT, MemberRoleType.ADMIN)
        fixed_roles_reported: set[tuple[Any, Any]] = set()
        # The roles of each existing department: made for it, or already held in it.
        department_role_ids: dict[int, set[int]] = defaultdict(set)
        if is_tech:
            existing_dept_ids = [ref for ref in participating_dept_refs if isinstance(ref, int)]
            for rows in (
                Membership.objects.filter(org_unit_id__in=existing_dept_ids, end_date__isnull=True).values_list(
                    "org_unit_id", "role_id"
                ),
                ProjectMember.objects.filter(
                    org_unit_id__in=existing_dept_ids,
                    is_active=True,
                    end_date__isnull=True,
                    role_ref__isnull=False,
                ).values_list("org_unit_id", "role_ref_id"),
                Role.objects.filter(org_unit_id__in=existing_dept_ids).values_list("org_unit_id", "id"),
            ):
                for unit_id, role_id in rows:
                    department_role_ids[unit_id].add(role_id)

        def _check_role_of_department(oref: Any, robj: Any, iref: str) -> bool:
            """A technical department gives its own roles only, and a Team Board has no head."""
            if not is_tech or robj is None or oref not in participating_dept_refs:
                return True
            unit_name = org_meta_by_ref.get(oref, {}).get("name", str(oref))
            if isinstance(robj, Role):
                if isinstance(oref, int):
                    own = robj.id in department_role_ids[oref]
                else:  # whoever cannot create roles staffs a new department with the general ones
                    own = not actor_is_club_admin
            else:
                own = robj.get("resolved_org_ref") in (None, oref)
            role_name, role_type = _role_meta(robj)
            if role_type == MemberRoleType.HEAD_OF_DEPARTMENT and oref in team_board_refs and not (
                own and isinstance(robj, Role)
            ):
                message = _team_board_has_no_head(unit_name)
            elif not own:
                message = _("The role “%(role)s” does not belong to “%(unit)s”.") % {
                    "role": role_name,
                    "unit": unit_name,
                }
            else:
                return True
            add_err(assign_step_key, "role_ref", message, item_ref=iref)
            return False

        def _check_department_kept_as_is(mref: Any, oref: Any, robj: Any, iref: str) -> None:
            """A Part takes its Program's departments as they are: it adds members, nothing else changes."""
            if not is_part_draft or mref is None or robj is None or oref not in department_holders:
                return
            if (mref, oref) in fixed_roles_reported:
                return
            holders = department_holders[oref]
            held = [ms.role for ms in holders if ms.member_id == mref]
            if isinstance(robj, Role) and any(role.id == robj.id for role in held):
                return
            rtype = _role_meta(robj)[1]
            unit_name = org_meta_by_ref.get(oref, {}).get("name", str(oref))
            has_head = any(ms.role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT for ms in holders)
            if held:
                message = _("“%(member)s” keeps their role in “%(unit)s”: %(role)s.") % {
                    "member": _member_label(mref),
                    "unit": unit_name,
                    "role": held[0].name,
                }
            elif rtype == MemberRoleType.ADMIN or (rtype == MemberRoleType.HEAD_OF_DEPARTMENT and has_head):
                message = _("The head and the admins of “%(unit)s” cannot be changed from a Part.") % {
                    "unit": unit_name
                }
            else:
                return
            fixed_roles_reported.add((mref, oref))
            add_err(assign_step_key, "role_ref", message, item_ref=iref)

        # 6a. Validate org_memberships + Early Charter Art. 13/14 checks
        charter_art14_reported: set[int | str] = set()
        for idx, oms in enumerate(org_memberships_spec):
            iref = f"org-ms-{idx + 1}"
            if not isinstance(oms, dict):
                add_err(assign_step_key, "org_memberships", "Each org membership must be an object.", item_ref=iref)
                continue
            mref, merr = _resolve_member_ref(oms.get("member_ref"))
            if merr:
                add_err(assign_step_key, "member_ref", merr, item_ref=iref)
            oref, oerr = _resolve_org_ref(oms.get("org_unit_ref"))
            if oerr:
                add_err(assign_step_key, "org_unit_ref", oerr, item_ref=iref)
            elif is_tech and oref not in tech_subtree_refs:
                add_err(
                    assign_step_key,
                    "org_unit_ref",
                    f"Technical project org membership unit '{oref}' must be inside this project's team subtree.",
                    item_ref=iref,
                )
            robj, rerr = _resolve_role_ref(oms.get("role_ref"))
            if rerr:
                add_err(assign_step_key, "role_ref", rerr, item_ref=iref)
            elif isinstance(robj, Role) and robj.scope == RoleScope.CLUB and robj.role_type == MemberRoleType.ADMIN and not actor_is_club_admin:
                add_err(
                    assign_step_key,
                    "role_ref",
                    "Only a superuser or Club Board Admin may assign a global Club Admin role.",
                    item_ref=iref,
                )

            mlevel = oms.get("member_level")
            if mlevel is not None and mlevel != "" and mlevel not in MemberLevel.values:
                add_err(assign_step_key, "member_level", f"Invalid member_level '{mlevel}'.", item_ref=iref)

            if mref is not None and oref is not None:
                planned_member_orgs[mref].add(oref)
                unit_codes = set(org_meta_by_ref.get(oref, {}).get("ancestor_codes", set()))
                # Charter Art. 13 check (preparatory class students outside Media without exception)
                study_lvl = (
                    existing_members_map[mref].study_level
                    if isinstance(mref, int) and mref in existing_members_map
                    else (staged_members_by_tid.get(mref, {}).get("study_level") or "")
                )
                charter_exc = (oms.get("charter_exception") or "").strip()
                if study_lvl in PREPARATORY_LEVELS and MEDIA_UNIT not in unit_codes and not charter_exc:
                    add_err(
                        assign_step_key,
                        "org_memberships",
                        _("Charter, art. 13: %(member)s is in the preparatory classes and may only join the Media department.")
                        % {"member": _member_label(mref)},
                        item_ref=iref,
                    )

                # Charter Art. 14 check (Project Department vs Business & Innovation Department)
                combined_codes = planned_member_unit_codes[mref] | unit_codes
                if PROJECT_UNIT in combined_codes and BUSINESS_UNIT in combined_codes and mref not in charter_art14_reported:
                    charter_art14_reported.add(mref)
                    add_err(
                        assign_step_key,
                        "org_memberships",
                        _(
                            "Charter, art. 14: %(member)s cannot be in the Project Department and in the "
                            "Business & Innovation Department at the same time."
                        )
                        % {"member": _member_label(mref)},
                        item_ref=iref,
                    )
                planned_member_unit_codes[mref] |= unit_codes

                if isinstance(mref, int) and mref in existing_primaries and oms.get("is_primary") is True:
                    add_warn(
                        assign_step_key,
                        "is_primary",
                        _("%(member)s keeps their current main unit.") % {"member": _member_label(mref)},
                        item_ref=iref,
                    )

                if robj is not None:
                    if _check_role_of_department(oref, robj, iref):
                        _check_department_kept_as_is(mref, oref, robj, iref)
                    rname, rtype = _role_meta(robj)
                    planned_member_dept_role_types[(mref, oref)].add(rtype)
                    _record_dept_role(
                        oref,
                        mref,
                        rname,
                        rtype,
                        (mlevel or None) if rtype == MemberRoleType.MEMBER else None,
                        can_be_pm=_role_can_be_pm(robj),
                    )

        # 6b. Validate project_members (now supporting subsystem_ref!)
        explicit_pm_rows: list[dict] = []
        for idx, pms in enumerate(proj_members_spec):
            iref = f"proj-mem-{idx + 1}"
            if not isinstance(pms, dict):
                add_err(assign_step_key, "project_members", "Each project member must be an object.", item_ref=iref)
                continue
            mref, merr = _resolve_member_ref(pms.get("member_ref"))
            if merr:
                add_err(assign_step_key, "member_ref", merr, item_ref=iref)

            robj = None
            if pms.get("role_ref") is not None:
                robj, rerr = _resolve_role_ref(pms.get("role_ref"))
                if rerr:
                    add_err(assign_step_key, "role_ref", rerr, item_ref=iref)

            stype = (pms.get("scope_type") or ProjectMemberScope.PROJECT).strip()
            if stype not in ProjectMemberScope.values:
                add_err(assign_step_key, "scope_type", f"Invalid scope_type '{stype}'.", item_ref=iref)

            raw_ou = pms.get("org_unit_ref")
            sub_ref = (pms.get("subsystem_ref") or "").strip() or None
            resolved_pm_ou: int | str | None = None

            if sub_ref is not None:
                if not is_tech:
                    add_err(assign_step_key, "subsystem_ref", "Club projects cannot scope project members to subsystems.", item_ref=iref)
                elif sub_ref not in all_subsystems_by_ref:
                    add_err(assign_step_key, "subsystem_ref", f"Subsystem '{sub_ref}' not found in this project.", item_ref=iref)
                else:
                    sub_ou = all_subsystems_by_ref[sub_ref]["resolved_org_ref"]
                    resolved_pm_ou = sub_ou
                    if raw_ou is not None and _norm_ref(raw_ou) != sub_ou:
                        add_err(assign_step_key, "subsystem_ref", "Scoped subsystem does not belong to the selected department.", item_ref=iref)
            elif raw_ou is not None:
                oref, oerr = _resolve_org_ref(raw_ou)
                if oerr:
                    add_err(assign_step_key, "org_unit_ref", oerr, item_ref=iref)
                elif is_tech and oref not in tech_subtree_refs:
                    add_err(
                        assign_step_key,
                        "org_unit_ref",
                        f"Scoped org_unit '{raw_ou}' must belong to this project's technical team subtree.",
                        item_ref=iref,
                    )
                else:
                    resolved_pm_ou = oref
            elif stype == ProjectMemberScope.DEPARTMENT:
                add_err(
                    assign_step_key,
                    "org_unit_ref",
                    "org_unit_ref is required when scope_type='department'.",
                    item_ref=iref,
                )
            elif stype == ProjectMemberScope.SUBSYSTEM:
                add_err(
                    assign_step_key,
                    "subsystem_ref",
                    "subsystem_ref is required when scope_type='subsystem'.",
                    item_ref=iref,
                )

            if mref is not None and robj is not None and resolved_pm_ou is not None:
                if _check_role_of_department(resolved_pm_ou, robj, iref):
                    _check_department_kept_as_is(mref, resolved_pm_ou, robj, iref)
                rname, rtype = _role_meta(robj)
                planned_member_dept_role_types[(mref, resolved_pm_ou)].add(rtype)
                if sub_ref is not None and rtype != MemberRoleType.MEMBER:
                    add_err(
                        assign_step_key,
                        "subsystem_ref",
                        _("Heads and admins cover the whole department, so they are not assigned to a subsystem."),
                        item_ref=iref,
                    )
                _record_dept_role(
                    resolved_pm_ou,
                    mref,
                    rname,
                    rtype,
                    can_be_pm=_role_can_be_pm(robj),
                )
                if sub_ref is not None and rtype == MemberRoleType.MEMBER and sub_ref in all_subsystems_by_ref:
                    sub_member_refs[sub_ref].add(mref)

            if pms.get("is_project_manager"):
                explicit_pm_rows.append(pms)
                if robj is not None:
                    can_pm = (
                        robj.can_be_project_manager
                        if isinstance(robj, Role)
                        else bool(robj.get("can_be_project_manager"))
                    )
                    if not can_pm:
                        rlabel = robj.name if isinstance(robj, Role) else robj.get("name")
                        add_err(
                            assign_step_key,
                            "role_ref",
                            f"Role '{rlabel}' is not eligible to be designated as Project Manager "
                            "(requires can_be_project_manager=True).",
                            item_ref=iref,
                        )

        if len(explicit_pm_rows) > 1:
            add_err(
                assign_step_key,
                "project_members",
                "At most one project member can be marked is_project_manager=True.",
            )

        # 6c. Mandatory Project Manager / Canonical Team Lead validation
        program_team_lead_role_refs: set[int | str] = set()
        program_team_manager_role_refs: set[int | str] = set()
        canonical_team_lead_role_name = ProjectService.resolve_team_board_config()["team_lead_role"]["name"]
        if is_program_draft and program_team_board_ref is not None:
            for tid, rspec in staged_roles_by_tid.items():
                if rspec.get("resolved_org_ref") == program_team_board_ref:
                    if _is_staged_team_lead_role(rspec) or (
                        rspec.get("role_type") == MemberRoleType.ADMIN and rspec.get("can_be_project_manager")
                    ):
                        program_team_lead_role_refs.add(tid)
                        canonical_team_lead_role_name = rspec["name"]
                    elif _is_staged_team_manager_role(rspec) or (
                        rspec.get("role_type") == MemberRoleType.ADMIN
                        and not rspec.get("can_be_project_manager")
                        and "manager" in (rspec.get("name") or "").lower()
                    ):
                        program_team_manager_role_refs.add(tid)
            if isinstance(program_team_board_ref, int):
                for r_id, r_name, r_can_pm, r_code in Role.objects.filter(
                    role_type=MemberRoleType.ADMIN,
                    memberships__org_unit_id=program_team_board_ref,
                    memberships__end_date__isnull=True,
                ).distinct().values_list("id", "name", "can_be_project_manager", "code"):
                    if r_can_pm:
                        program_team_lead_role_refs.add(r_id)
                        canonical_team_lead_role_name = r_name
                    elif "manager" in (r_name or "").lower() or "manager" in (r_code or "").lower():
                        program_team_manager_role_refs.add(r_id)

        board_team_lead_members: set[int | str] = set()
        board_team_manager_members: set[int | str] = set()
        if is_program_draft and program_team_board_ref is not None:
            def _classify_board_role(raw_role_ref: Any, resolved_org: Any, resolved_member: Any) -> None:
                if resolved_org != program_team_board_ref or resolved_member is None:
                    return
                n_rref = _norm_ref(raw_role_ref)
                robj, _unused = _resolve_role_ref(raw_role_ref)
                if robj is None:
                    return
                if n_rref in program_team_lead_role_refs or (
                    _role_meta(robj)[1] == MemberRoleType.ADMIN and _role_can_be_pm(robj)
                ):
                    board_team_lead_members.add(resolved_member)
                elif n_rref in program_team_manager_role_refs or (
                    _role_meta(robj)[1] == MemberRoleType.ADMIN
                    and not _role_can_be_pm(robj)
                    and "manager" in _role_meta(robj)[0].lower()
                ):
                    board_team_manager_members.add(resolved_member)

            for oms in org_memberships_spec:
                if not isinstance(oms, dict):
                    continue
                mref, _unused = _resolve_member_ref(oms.get("member_ref"))
                oref, _unused = _resolve_org_ref(oms.get("org_unit_ref"))
                _classify_board_role(oms.get("role_ref"), oref, mref)
            for pms in proj_members_spec:
                if not isinstance(pms, dict):
                    continue
                mref, _unused = _resolve_member_ref(pms.get("member_ref"))
                oref, _unused = _resolve_org_ref(pms.get("org_unit_ref")) if pms.get("org_unit_ref") is not None else (None, None)
                _classify_board_role(pms.get("role_ref"), oref, mref)

            if len(board_team_lead_members) > 1:
                add_err(
                    assign_step_key,
                    "project_manager_ref",
                    _("The Team Board can have only one Team Lead."),
                )
            if board_team_lead_members and board_team_manager_members and (
                board_team_lead_members & board_team_manager_members
            ):
                add_err(
                    assign_step_key,
                    "org_memberships",
                    _("The Team Lead and the Team Manager must be two different people."),
                )

        raw_pm_ref = ma["project_manager_ref"]
        if raw_pm_ref is None and len(explicit_pm_rows) == 1:
            raw_pm_ref = explicit_pm_rows[0].get("member_ref")
        if raw_pm_ref is None and is_program_draft and len(board_team_lead_members) == 1:
            raw_pm_ref = next(iter(board_team_lead_members))

        pm_ref_resolved: int | str | None = None
        pm_label: str = ""
        if raw_pm_ref is None or raw_pm_ref == "":
            if is_program_draft:
                add_err(assign_step_key, "project_manager_ref", _("Choose the Team Lead: every Program needs one."))
            elif target_status == ProjectStatus.ACTIVE:
                add_err(
                    assign_step_key,
                    "project_manager_ref",
                    _("An active project needs a project manager. Choose one, or create the project as planned."),
                )
            else:
                add_warn(
                    assign_step_key,
                    "project_manager_ref",
                    _("No project manager yet. The project needs one before it becomes active."),
                )
        else:
            pm_ref_resolved, pm_err = _resolve_member_ref(raw_pm_ref)
            if pm_err:
                add_err(assign_step_key, "project_manager_ref", pm_err)
            elif pm_ref_resolved is not None:
                pm_label = _member_label(pm_ref_resolved)
                if is_program_draft and len(board_team_lead_members) == 1:
                    lead_mref = next(iter(board_team_lead_members))
                    if lead_mref != pm_ref_resolved:
                        add_err(
                            assign_step_key,
                            "project_manager_ref",
                            "The Program's Project Manager must be the same member assigned as Team Lead on Team Board.",
                        )
                elif is_program_draft and program_team_board_ref is not None and not board_team_lead_members:
                    # Program PM is canonically the Team Lead on Team Board (auto-reflected in preview & commit).
                    board_team_lead_members.add(pm_ref_resolved)
                    _record_dept_role(
                        program_team_board_ref,
                        pm_ref_resolved,
                        canonical_team_lead_role_name,
                        MemberRoleType.ADMIN,
                        can_be_pm=True,
                    )
                    if pm_ref_resolved in board_team_manager_members:
                        add_err(
                            assign_step_key,
                            "org_memberships",
                            _("The Team Lead and the Team Manager must be two different people."),
                        )
                # Early Charter Art. 14 check if give_manager_role() or Team Board places PM in Project Department
                if isinstance(pm_ref_resolved, int) and is_tech:
                    has_pm_role = Membership.objects.filter(
                        member_id=pm_ref_resolved,
                        end_date__isnull=True,
                        role__can_be_project_manager=True,
                    ).exists()
                    if (is_program_draft or not has_pm_role) and BUSINESS_UNIT in planned_member_unit_codes.get(pm_ref_resolved, set()):
                        add_err(
                            assign_step_key,
                            "project_manager_ref",
                            _(
                                "Charter, art. 14: %(member)s cannot be in the Project Department and in the "
                                "Business & Innovation Department at the same time."
                            )
                            % {"member": pm_label},
                        )

            if len(explicit_pm_rows) == 1:
                row_mref, _unused = _resolve_member_ref(explicit_pm_rows[0].get("member_ref"))
                if pm_ref_resolved is not None and row_mref is not None and row_mref != pm_ref_resolved:
                    add_err(
                        assign_step_key,
                        "project_manager_ref",
                        "project_manager_ref conflicts with the member marked is_project_manager=True in project_members.",
                    )

        pm_role_name_preview: str | None = None
        if ma["project_manager_role_ref"] is not None:
            pm_robj, pm_rerr = _resolve_role_ref(ma["project_manager_role_ref"])
            if pm_rerr:
                add_err(assign_step_key, "project_manager_role_ref", pm_rerr)
            elif pm_robj is not None:
                can_pm = (
                    pm_robj.can_be_project_manager
                    if isinstance(pm_robj, Role)
                    else bool(pm_robj.get("can_be_project_manager"))
                )
                pm_role_name_preview = pm_robj.name if isinstance(pm_robj, Role) else pm_robj.get("name")
                if not can_pm:
                    add_err(
                        assign_step_key,
                        "project_manager_role_ref",
                        f"Role '{pm_role_name_preview}' is not eligible for Project Manager (requires can_be_project_manager=True).",
                    )

        # 6d. Subsystem assignments (supports BOTH chosen existing clones AND new subsystems!)
        if is_tech:
            seen_sub_pairs: set[tuple[Any, Any]] = set()
            for idx, sa in enumerate(sub_assigns_spec):
                iref = f"sub-assign-{idx + 1}"
                if not isinstance(sa, dict):
                    add_err(
                        assign_step_key,
                        "subsystem_assignments",
                        "Each subsystem assignment must be an object.",
                        item_ref=iref,
                    )
                    continue
                mref, merr = _resolve_member_ref(sa.get("member_ref"))
                if merr:
                    add_err(assign_step_key, "member_ref", merr, item_ref=iref)
                sref = (sa.get("subsystem_ref") or "").strip()
                if sref not in all_subsystems_by_ref:
                    add_err(
                        assign_step_key,
                        "subsystem_ref",
                        f"Subsystem reference '{sref}' was not found in selected or new subsystems.",
                        item_ref=iref,
                    )
                lvl = (sa.get("member_level") or SubsystemMemberLevel.MAIN).strip()
                if lvl not in SubsystemMemberLevel.values:
                    add_err(
                        assign_step_key,
                        "member_level",
                        f"Invalid subsystem member_level '{lvl}'. Expected 'main' or 'junior'.",
                        item_ref=iref,
                    )
                if mref is not None and sref in all_subsystems_by_ref:
                    if (mref, sref) in seen_sub_pairs:
                        add_err(
                            assign_step_key,
                            "subsystem_ref",
                            "Duplicate subsystem assignment for the same member and subsystem.",
                            item_ref=iref,
                        )
                    seen_sub_pairs.add((mref, sref))
                    sub_ou_ref = all_subsystems_by_ref[sref]["resolved_org_ref"]
                    dept_label = org_meta_by_ref.get(sub_ou_ref, {}).get("name", str(sub_ou_ref))
                    if sub_ou_ref not in planned_member_orgs.get(mref, set()):
                        add_err(
                            assign_step_key,
                            "subsystem_ref",
                            _("%(member)s must be a member of “%(unit)s” to work on “%(subsystem)s”.")
                            % {
                                "member": _member_label(mref),
                                "unit": dept_label,
                                "subsystem": all_subsystems_by_ref[sref]["name"],
                            },
                            item_ref=iref,
                        )
                    elif MemberRoleType.MEMBER not in planned_member_dept_role_types.get((mref, sub_ou_ref), set()):
                        add_err(
                            assign_step_key,
                            "subsystem_ref",
                            _("%(member)s leads the whole department “%(unit)s”, so they are not assigned to a subsystem.")
                            % {"member": _member_label(mref), "unit": dept_label},
                            item_ref=iref,
                        )
                    else:
                        sub_member_refs[sref].add(mref)
                        sub_members_preview[sref].append(
                            {
                                "member_ref": mref,
                                "name": _member_label(mref),
                                "member_level": lvl,
                                "is_new_member": isinstance(mref, str),
                            }
                        )
                        # A member actively assigned to a subsystem in dept D counts as a member in dept D
                        if sub_ou_ref is not None and not any(
                            e["member_ref"] == mref for e in dept_members_preview[sub_ou_ref]
                        ):
                            _record_dept_role(sub_ou_ref, mref, "Subsystem Member", MemberRoleType.MEMBER, lvl)
        elif sub_assigns_spec:
            add_err(
                assign_step_key,
                "subsystem_assignments",
                "Club projects cannot have technical subsystem assignments.",
            )

        # --------------------------------------------------------------
        # 6e. Mandatory End-of-Wizard Structural Completeness Verifications
        # --------------------------------------------------------------
        if not actor_is_club_admin:
            _check_creator_limits(
                actor,
                add_err=add_err,
                is_tech=is_tech,
                is_part=is_part_draft,
                mode=mode,
                owning_unit=owning_existing_org,
                org_step=org_step,
                roles_step=roles_step,
                assignments=ma,
                step_key=assign_step_key,
                names_manager=raw_pm_ref not in (None, "") or bool(explicit_pm_rows),
            )

        # The people who already lead the existing departments count, whether or not the draft lists them.
        for d_ref, holders in department_holders.items():
            for ms in holders:
                if ms.role.role_type in leading_types:
                    existing_members_map.setdefault(ms.member_id, ms.member)
                    _record_dept_role(
                        d_ref,
                        ms.member_id,
                        ms.role.name,
                        ms.role.role_type,
                        can_be_pm=ms.role.can_be_project_manager,
                    )

        dept_verification: dict[int | str, dict[str, bool]] = {}
        for d_ref in participating_dept_refs:
            d_name = org_meta_by_ref.get(d_ref, {}).get("name", str(d_ref))
            heads_list = dept_heads_preview.get(d_ref, [])
            members_list = dept_members_preview.get(d_ref, [])
            if is_program_draft and d_ref == program_team_board_ref:
                # Program Team Board strictly requires its mandatory Team Lead (= Project Manager);
                # Team Manager and additional board roles are strictly optional.
                has_head = len(board_team_lead_members) == 1
                has_member = has_head
                dept_verification[d_ref] = {"has_head": has_head, "has_member": has_member}
                if not has_head:
                    add_err(
                        assign_step_key,
                        "department_head",
                        _("“%(unit)s” needs its Team Lead.") % {"unit": d_name},
                        item_ref=str(d_ref),
                    )
                continue

            distinct_admin_refs = {
                e["member_ref"] for e in heads_list if e.get("role_type") == MemberRoleType.ADMIN
            }
            head_refs = {
                e["member_ref"] for e in heads_list if e.get("role_type") == MemberRoleType.HEAD_OF_DEPARTMENT
            }
            has_head = len(heads_list) > 0
            # Multi-member leadership/board departments (all roles are ADMIN, e.g. Team Board on a Part)
            # satisfy the member requirement once at least 2 distinct members are assigned.
            has_member = len(members_list) > 0 or len(distinct_admin_refs) >= 2
            if not is_tech and not has_member:
                has_member = any(
                    ms.role.role_type == MemberRoleType.MEMBER for ms in department_holders.get(d_ref, [])
                )
            dept_verification[d_ref] = {"has_head": has_head, "has_member": has_member}

            held_heads = {
                ms.member_id
                for ms in department_holders.get(d_ref, [])
                if ms.role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT
            }
            if is_tech and len(head_refs) > 1 and head_refs - held_heads:
                add_err(
                    assign_step_key,
                    "department_head",
                    _("“%(unit)s” can have only one head.") % {"unit": d_name},
                    item_ref=str(d_ref),
                )
            # A department created with a Part (or a new club pole) comes complete; the rest can wait.
            must_be_complete = isinstance(d_ref, str) and not is_program_draft
            report = add_err if must_be_complete else add_warn
            if not has_head:
                report(
                    assign_step_key,
                    "department_head",
                    _("“%(unit)s” has no head yet.") % {"unit": d_name},
                    item_ref=str(d_ref),
                )
            if not has_member:
                report(
                    assign_step_key,
                    "department_member",
                    _("Nobody from “%(unit)s” is in the project team yet.") % {"unit": d_name},
                    item_ref=str(d_ref),
                )

        # Build child map for subsystems (container vs leaf awareness — Decision Point #2)
        sub_children_map: dict[str, list[str]] = defaultdict(list)
        for sref, meta in all_subsystems_by_ref.items():
            pref = meta.get("parent_ref")
            if pref and pref in all_subsystems_by_ref:
                sub_children_map[pref].append(sref)

        def _effective_sub_members(sref: str, seen: set[str] | None = None) -> set[int | str]:
            visited = set(seen or set())
            if sref in visited:
                return set()
            visited.add(sref)
            eff = set(sub_member_refs.get(sref, set()))
            for child_ref in sub_children_map.get(sref, []):
                eff |= _effective_sub_members(child_ref, visited)
            return eff

        sub_verification: dict[str, dict[str, Any]] = {}
        for sref, meta in all_subsystems_by_ref.items():
            d_ref = meta.get("resolved_org_ref")
            d_name = org_meta_by_ref.get(d_ref, {}).get("name", str(d_ref))
            direct_cnt = len(sub_member_refs.get(sref, set()))
            is_container = len(sub_children_map.get(sref, [])) > 0
            eff_cnt = len(_effective_sub_members(sref)) if is_container else direct_cnt
            has_mem = eff_cnt > 0
            sub_verification[sref] = {
                "direct_member_count": direct_cnt,
                "effective_member_count": eff_cnt,
                "has_member": has_mem,
            }
            if not has_mem:
                add_warn(
                    assign_step_key,
                    "subsystem_members",
                    _("Nobody works on “%(subsystem)s” (%(unit)s) yet.")
                    % {"subsystem": meta["name"], "unit": d_name},
                    item_ref=sref,
                )

        # --------------------------------------------------------------
        # 7. Build Read-Only Project & Org-Chart Tree Schema (`preview_tree`)
        # --------------------------------------------------------------
        roles_by_dept: dict[int | str, list[dict]] = defaultdict(list)
        roles_by_sub: dict[str, list[dict]] = defaultdict(list)
        for rmeta in selected_roles_meta:
            if rmeta.get("subsystem_ref"):
                roles_by_sub[rmeta["subsystem_ref"]].append(rmeta)
            elif rmeta.get("org_unit_ref") is not None:
                roles_by_dept[rmeta["org_unit_ref"]].append(rmeta)
        for tid, rspec in staged_roles_by_tid.items():
            rmeta = {
                "ref": tid,
                "name": rspec["name"],
                "role_type": rspec["role_type"],
                "org_unit_ref": rspec["resolved_org_ref"],
                "subsystem_ref": rspec["resolved_sub_ref"],
                "is_new": True,
            }
            if rspec["resolved_sub_ref"]:
                roles_by_sub[rspec["resolved_sub_ref"]].append(rmeta)
            elif rspec["resolved_org_ref"] is not None:
                roles_by_dept[rspec["resolved_org_ref"]].append(rmeta)

        def _build_preview_sub_node(sref: str, seen: set[str] | None = None) -> dict:
            visited = set(seen or set())
            visited.add(sref)
            meta = all_subsystems_by_ref[sref]
            ver = sub_verification.get(sref, {"direct_member_count": 0, "effective_member_count": 0, "has_member": False})
            children = [
                _build_preview_sub_node(cid, visited)
                for cid in sub_children_map.get(sref, [])
                if cid not in visited
            ]
            return {
                "ref": sref,
                "name": meta["name"],
                "source": meta["source"],
                "source_project_name": meta.get("source_project_name"),
                "lifecycle_steps": meta.get("lifecycle_steps_preview", []),
                "roles": roles_by_sub.get(sref, []),
                "members": sub_members_preview.get(sref, []),
                "direct_member_count": ver["direct_member_count"],
                "effective_member_count": ver["effective_member_count"],
                "has_member": ver["has_member"],
                "children": children,
            }

        preview_departments: list[dict] = []
        for d_ref in participating_dept_refs:
            ometa = org_meta_by_ref.get(d_ref, {"ref": d_ref, "name": str(d_ref), "type": "", "is_new": False})
            ver = dept_verification.get(d_ref, {"has_head": False, "has_member": False})
            root_sub_refs = [
                sref
                for sref, meta in all_subsystems_by_ref.items()
                if meta.get("resolved_org_ref") == d_ref
                and (not meta.get("parent_ref") or meta.get("parent_ref") not in all_subsystems_by_ref)
            ]
            raw_heads = dept_heads_preview.get(d_ref, [])
            raw_members = dept_members_preview.get(d_ref, [])
            distinct_admins = {
                e["member_ref"] for e in raw_heads if e.get("role_type") == MemberRoleType.ADMIN
            }
            tree_heads = raw_heads
            tree_members = raw_members
            if not raw_members and len(distinct_admins) >= 2:
                pm_leads = [
                    e for e in raw_heads if (d_ref, e["member_ref"], e["role_name"]) in dept_pm_role_keys
                ]
                chosen_leads = pm_leads if pm_leads else raw_heads[:1]
                lead_member_refs = {e["member_ref"] for e in chosen_leads}
                other_members = [e for e in raw_heads if e["member_ref"] not in lead_member_refs]
                if other_members:
                    tree_heads = chosen_leads
                    tree_members = other_members

            preview_departments.append(
                {
                    "ref": d_ref,
                    "name": ometa["name"],
                    "type": ometa["type"],
                    "is_new": ometa["is_new"],
                    "heads": tree_heads,
                    "members": tree_members,
                    "roles": roles_by_dept.get(d_ref, []),
                    "has_head": ver["has_head"],
                    "has_member": ver["has_member"],
                    "subsystems": [_build_preview_sub_node(sref) for sref in root_sub_refs],
                }
            )

        preview_tree = {
            "project": {
                "name": proj_name,
                "code": slugify(raw_code) if raw_code else None,
                "key": raw_key,
                "project_type": project_type,
                "hierarchy_role": hierarchy_role,
                "parent_program": (
                    {"id": parent_project.id, "name": parent_project.name}
                    if parent_project is not None
                    else None
                ),
                "related_technical_project": (
                    {
                        "id": related_tech_project.id,
                        "name": related_tech_project.name,
                        "hierarchy_role": related_tech_project.hierarchy_role,
                    }
                    if related_tech_project is not None
                    else None
                ),
                "project_manager": (
                    {
                        "ref": pm_ref_resolved,
                        "name": pm_label,
                        "role_name": pm_role_name_preview,
                        "is_new": isinstance(pm_ref_resolved, str),
                    }
                    if pm_ref_resolved is not None
                    else None
                ),
            },
            "owning_org_unit": (
                {
                    "ref": owning_org_ref,
                    "name": owning_org_name,
                    "type": owning_org_type,
                    "is_new": isinstance(owning_org_ref, str),
                    "parent_name": owning_org_parent_name,
                }
                if owning_org_ref is not None
                else None
            ),
            "departments": preview_departments,
        }

        errors_by_step: dict[str, list[dict]] = defaultdict(list)
        for err in errors:
            errors_by_step[err["step_key"]].append(err)

        creation_summary = {
            "workflow_type": workflow,
            "project": {
                "name": proj_name,
                "code": slugify(raw_code) if raw_code else None,
                "key": raw_key,
                "project_type": project_type,
                "hierarchy_role": hierarchy_role,
                "parent_project_id": parent_project.id if parent_project else None,
                "related_technical_project_id": related_tech_project.id if related_tech_project else None,
                "owning_org_unit": owning_org_name,
            },
            "new_org_units_count": len(staged_orgs_by_tid),
            "participating_departments_count": len(participating_dept_refs),
            "subsystem_lifecycle_steps_count": total_subsystem_lifecycle_steps if is_tech else 0,
            "new_custom_lifecycle_steps_count": len(staged_custom_lc_names) if is_tech else 0,
            "cloned_subsystems_count": planned_clone_count if is_tech else 0,
            "new_subsystems_count": len(staged_subs_by_tid) if is_tech else 0,
            "new_roles_count": len(staged_roles_by_tid),
            "existing_members_count": len(roster_existing_ids),
            "new_member_invites_count": len(staged_members_by_tid),
            "org_memberships_count": len(org_memberships_spec),
            "project_members_count": max(len(proj_members_spec), 1 if pm_ref_resolved is not None else 0),
            "subsystem_assignments_count": len(sub_assigns_spec) if is_tech else 0,
            "project_manager": (
                {"ref": pm_ref_resolved, "label": pm_label} if pm_ref_resolved is not None else None
            ),
        }

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "errors_by_step": dict(errors_by_step),
            "warnings": warnings,
            "creation_summary": creation_summary,
            "preview_tree": preview_tree,
        }

    # ------------------------------------------------------------------
    # 4. Single Atomic Commit Engine (C1 -> C8: Subsystems BEFORE Roles!)
    # ------------------------------------------------------------------

    @classmethod
    def commit(
        cls,
        actor: Member,
        draft_id,
        *,
        target_status: str = ProjectStatus.ACTIVE,
        send_invitation_emails: bool = True,
        idempotency_key: str | None = None,
        _after_step_hook=None,
    ) -> tuple[Project, dict, bool]:
        """
        Atomically materialize an entire ProjectWizardDraft inside ONE `@transaction.atomic`
        block with row-level lock on the draft.

        Returns `(project, commit_summary, created_now)`:
          - `created_now=True`  -> HTTP 201 Created (fresh commit)
          - `created_now=False` -> HTTP 200 OK (idempotent double-commit)
        """
        if target_status not in WIZARD_ALLOWED_TARGET_STATUSES:
            raise DRFValidationError(
                {"target_status": _("target_status must be 'planned' or 'active'.")}
            )

        clean_idem = (idempotency_key or "").strip() or None

        with transaction.atomic():
            draft = ProjectWizardDraft.objects.select_for_update().get(pk=draft_id)

            if draft.status == WizardDraftStatus.DISCARDED:
                raise DRFValidationError({"detail": _("Cannot commit a discarded wizard draft.")})

            if draft.status == WizardDraftStatus.COMMITTED:
                if (
                    clean_idem
                    and draft.idempotency_key
                    and clean_idem != draft.idempotency_key
                ):
                    raise WizardConflictError(
                        "Draft was already committed under a different Idempotency-Key.",
                        current_version=draft.version,
                    )
                if draft.committed_project is None:
                    raise WizardConflictError(
                        "Draft was committed previously, but its target project no longer exists.",
                        current_version=draft.version,
                    )
                return draft.committed_project, dict(draft.commit_summary or {}), False

            validation = cls.validate_draft(actor, draft, target_status=target_status)
            if not validation["is_valid"]:
                raise WizardValidationFailedError(validation)

            payload = draft.payload or {}
            is_tech = draft.workflow_type == WizardWorkflowType.TECHNICAL
            basics = payload.get("basics") or {}
            org_step = payload.get("org_structure") or {}
            child_depts_step = payload.get("child_departments") or {}
            subs_step = payload.get("subsystems") or {}
            roles_step = payload.get("roles") or {}
            ma = _extract_members_and_assignments(payload)

            org_map: dict[str, OrgUnit] = {}
            role_map: dict[str, Role] = {}
            member_map: dict[str, Member] = {}
            lc_map: dict[str, LifecycleStep] = {}
            sub_map: dict[str, Subsystem] = {}
            affected_member_ids: set[int] = set()

            def resolve_org(ref: Any) -> OrgUnit:
                oid = _as_int(ref)
                if oid is not None:
                    return OrgUnit.objects.get(pk=oid)
                return org_map[str(ref)]

            def resolve_role(ref: Any) -> Role:
                rid = _as_int(ref)
                if rid is not None:
                    return Role.objects.get(pk=rid)
                return role_map[str(ref)]

            def resolve_member(ref: Any) -> Member:
                mid = _as_int(ref)
                if mid is not None:
                    return Member.objects.get(pk=mid)
                return member_map[str(ref)]

            # ----------------------------------------------------------
            # C1: Create OrgUnits (owning unit + child poles / technical departments)
            # ----------------------------------------------------------
            parent_project = (
                Project.objects.select_related("org_unit").get(pk=_as_int(basics["parent_project_id"]))
                if _as_int(basics.get("parent_project_id")) is not None
                else None
            )
            related_tech_project = (
                Project.objects.get(pk=_as_int(basics["related_technical_project_id"]))
                if (not is_tech and _as_int(basics.get("related_technical_project_id")) is not None)
                else None
            )
            mode = (org_step.get("mode") or "").strip().lower()
            if not mode:
                mode = "existing" if parent_project is not None else (
                    "new" if org_step.get("new_org_unit") else "existing"
                )

            created_org_ids: list[int] = []
            participating_orgs: list[OrgUnit] = []
            participating_org_ids_seen: set[int] = set()

            def _add_participating(u: OrgUnit) -> None:
                if u.id not in participating_org_ids_seen:
                    participating_org_ids_seen.add(u.id)
                    participating_orgs.append(u)

            if mode == "existing":
                ex_id = _as_int(org_step.get("existing_org_unit_id"))
                if ex_id is None and parent_project is not None:
                    ex_id = parent_project.org_unit_id
                owning_org = OrgUnit.objects.get(pk=ex_id)
            else:
                new_spec = org_step["new_org_unit"]
                default_type = OrgUnitType.TECHNICAL_TEAM if is_tech else OrgUnitType.CLUB_POLE
                create_data: dict[str, Any] = {
                    "name": new_spec["name"].strip(),
                    "short_name": (new_spec.get("short_name") or "").strip(),
                    "type": (new_spec.get("type") or default_type).strip(),
                    "description": (new_spec.get("description") or "").strip(),
                }
                if new_spec.get("code"):
                    create_data["code"] = new_spec["code"]
                if _as_int(new_spec.get("parent_id")) is not None:
                    create_data["parent"] = OrgUnit.objects.get(pk=_as_int(new_spec["parent_id"]))
                else:
                    proj_dept = OrgUnitService.get_project_department()
                    if proj_dept is not None:
                        create_data["parent"] = proj_dept
                owning_org = OrgUnitService.create(actor, create_data)
                org_map[new_spec["temp_id"]] = owning_org
                created_org_ids.append(owning_org.id)

            if not is_tech:
                _add_participating(owning_org)
                for pole in org_step.get("new_child_poles") or []:
                    parent_u = (
                        resolve_org(pole["parent_ref"]) if pole.get("parent_ref") else owning_org
                    )
                    pdata: dict[str, Any] = {
                        "name": pole["name"].strip(),
                        "short_name": (pole.get("short_name") or "").strip(),
                        "type": OrgUnitType.CLUB_POLE,
                        "parent": parent_u,
                        "description": (pole.get("description") or "").strip(),
                    }
                    if pole.get("code"):
                        pdata["code"] = pole["code"]
                    created_pole = OrgUnitService.create(actor, pdata)
                    org_map[pole["temp_id"]] = created_pole
                    created_org_ids.append(created_pole.id)
                    _add_participating(created_pole)

                for extra_ref in org_step.get("participating_org_unit_ids") or []:
                    _add_participating(resolve_org(extra_ref))
            else:
                for raw_did in child_depts_step.get("existing_org_unit_ids") or []:
                    _add_participating(OrgUnit.objects.get(pk=_as_int(raw_did)))

                default_child_type = OrgUnitType.TECHNICAL_DEPARTMENT
                for dspec in child_depts_step.get("new_departments") or []:
                    ddata: dict[str, Any] = {
                        "name": dspec["name"].strip(),
                        "short_name": (dspec.get("short_name") or "").strip(),
                        "type": (dspec.get("type") or default_child_type).strip(),
                        "parent": owning_org,
                        "description": (dspec.get("description") or "").strip(),
                    }
                    if dspec.get("code"):
                        ddata["code"] = dspec["code"]
                    created_dept = OrgUnitService.create(actor, ddata)
                    org_map[dspec["temp_id"]] = created_dept
                    created_org_ids.append(created_dept.id)
                    _add_participating(created_dept)

            # ----------------------------------------------------------
            # C2: Invite New Members (welcome emails strictly via transaction.on_commit!)
            # ----------------------------------------------------------
            invited_member_ids: list[int] = []
            proj_name = basics["name"].strip()
            for mspec in ma["new_members"]:
                mdata: dict[str, Any] = {
                    "email": mspec["email"].strip().lower(),
                    "first_name": mspec["first_name"].strip(),
                    "last_name": mspec["last_name"].strip(),
                }
                for opt_field in ("phone", "study_field", "study_level", "academic_year", "skills", "skill"):
                    if mspec.get(opt_field) is not None:
                        mdata[opt_field] = mspec[opt_field]
                if mspec.get("field_of_study") and "study_field" not in mdata:
                    mdata["study_field"] = mspec["field_of_study"]
                created_member = MemberService.invite(
                    actor,
                    mdata,
                    send_invite_email=send_invitation_emails,
                    project_name=proj_name,
                )
                member_map[mspec["temp_id"]] = created_member
                invited_member_ids.append(created_member.id)
                affected_member_ids.add(created_member.id)

            # ----------------------------------------------------------
            # C3: Create Project (with mandatory PM + related_technical_project for Club)
            # ----------------------------------------------------------
            proj_members_spec = ma["project_members"]
            explicit_pm_rows = [p for p in proj_members_spec if p.get("is_project_manager")]
            raw_pm_ref = ma["project_manager_ref"]
            if raw_pm_ref is None and len(explicit_pm_rows) == 1:
                raw_pm_ref = explicit_pm_rows[0]["member_ref"]

            project_type, hierarchy_role = _normalize_basics_classification(
                basics, workflow_type=draft.workflow_type
            )
            is_program_commit = (
                project_type == ProjectType.TECHNICAL
                and hierarchy_role == ProjectHierarchyRole.PROGRAM
            )

            # For Technical Programs, allow deriving PM cleanly from the Team Board Team Lead assignment.
            if raw_pm_ref is None and is_program_commit:
                board_ref_for_pm = next(
                    (
                        (d.get("temp_id") or "").strip()
                        for d in (child_depts_step.get("new_departments") or [])
                        if _is_staged_team_board_dept(d)
                    ),
                    None,
                )
                if board_ref_for_pm is None and owning_org is not None:
                    ex_tb = ProjectService.find_team_board(owning_org)
                    board_ref_for_pm = ex_tb.id if ex_tb is not None else None
                for oms in ma["org_memberships"]:
                    if _norm_ref(oms.get("org_unit_ref")) != board_ref_for_pm:
                        continue
                    rref = _norm_ref(oms.get("role_ref"))
                    is_lead = (
                        rref == PROGRAM_TEAM_LEAD_ROLE_TEMP_ID
                        or any(
                            _is_staged_team_lead_role(rs) and (rs.get("temp_id") or "").strip() == rref
                            for rs in (roles_step.get("new_roles") or [])
                        )
                        or (
                            isinstance(rref, int)
                            and Role.objects.filter(
                                pk=rref, role_type=MemberRoleType.ADMIN, can_be_project_manager=True
                            ).exists()
                        )
                    )
                    if is_lead:
                        raw_pm_ref = oms.get("member_ref")
                        break

            pm_member = resolve_member(raw_pm_ref) if raw_pm_ref not in (None, "") else None
            if pm_member is not None:
                affected_member_ids.add(pm_member.id)

            start_dt, _unused = _parse_iso_date(basics.get("start_date"))
            end_dt, _unused = _parse_iso_date(basics.get("end_date"))
            raw_code = (basics.get("code") or "").strip()
            raw_key = (basics.get("key") or "").strip().upper()

            proj_data: dict[str, Any] = {
                "name": proj_name,
                "key": raw_key,
                "project_type": project_type,
                "hierarchy_role": hierarchy_role,
                "parent_project": parent_project,
                "related_technical_project": related_tech_project,
                "org_unit": owning_org,
                "description": (basics.get("description") or "").strip(),
                "start_date": start_dt,
                "end_date": end_dt,
                "status": target_status,
                "project_manager": pm_member,
                "departments": participating_orgs,
            }
            if raw_code:
                proj_data["code"] = slugify(raw_code)
            if parent_project is not None:
                proj_data["season"] = parent_project.season
            elif _as_int(basics.get("season_id")) is not None:
                proj_data["season"] = Season.objects.get(pk=_as_int(basics["season_id"]))

            project = ProjectService.create(
                actor,
                proj_data,
                strict_org_ownership=True,
                require_pm_for_launched=True,
                auto_grant_pm_role=not is_program_commit,
                ensure_team_board=False,
            )

            # ----------------------------------------------------------
            # C4: Clone Selected Existing Subsystems & Create New Subsystems
            #     (Runs BEFORE C5 Roles so subsystem-scoped roles resolve sub_map cleanly!)
            # ----------------------------------------------------------
            cloned_sub_ids: list[int] = []
            created_sub_ids: list[int] = []
            subsystem_lifecycle_step_ids: dict[str, list[int]] = {}
            if is_tech:
                default_lc_spec = subs_step.get("default_lifecycle_steps")

                # 4a. Selected existing subsystems (grouped by source_project_id, preserving exact lifecycle!)
                sel_existing = subs_step.get("selected_existing_subsystems") or []
                if sel_existing:
                    src_ids_all = [
                        sid
                        for item in sel_existing
                        if isinstance(item, dict) and (sid := _as_int(item.get("source_subsystem_id"))) is not None
                    ]
                    src_objs = {
                        s.id: s
                        for s in Subsystem.objects.filter(id__in=src_ids_all).select_related("project")
                    }
                    by_src_proj: dict[int, list[dict]] = defaultdict(list)
                    for item in sel_existing:
                        sid = _as_int(item.get("source_subsystem_id"))
                        if sid is not None and sid in src_objs:
                            by_src_proj[src_objs[sid].project_id].append(item)

                    for src_pid, items in by_src_proj.items():
                        # Merge compatible mappings per source project so parent-child pairs clone together!
                        merged_mapping: dict[int, int] = {}
                        conflict_items: list[dict] = []
                        primary_items: list[dict] = []
                        for item in items:
                            src_s = src_objs[_as_int(item["source_subsystem_id"])]  # type: ignore[index]
                            t_ou = (
                                resolve_org(item["org_unit_ref"]).id
                                if item.get("org_unit_ref") is not None
                                else src_s.org_unit_id
                            )
                            if src_s.org_unit_id in merged_mapping and merged_mapping[src_s.org_unit_id] != t_ou:
                                conflict_items.append(item)
                            else:
                                merged_mapping[src_s.org_unit_id] = t_ou
                                primary_items.append(item)

                        batches = [(primary_items, merged_mapping)] + [
                            ([ci], {src_objs[_as_int(ci["source_subsystem_id"])].org_unit_id: resolve_org(ci["org_unit_ref"]).id})  # type: ignore[index]
                            for ci in conflict_items
                        ]
                        for batch_items, batch_map in batches:
                            if not batch_items:
                                continue
                            batch_src_ids = [_as_int(bi["source_subsystem_id"]) for bi in batch_items]
                            cloned, cloned_by_src, clone_steps = _clone_subsystems_into_project(
                                actor=actor,
                                source_project_id=src_pid,
                                target_project=project,
                                source_subsystem_ids=[i for i in batch_src_ids if i is not None],
                                org_unit_mapping=batch_map,
                                include_members=False,
                                code_prefix=None,
                                lifecycle_steps=None,  # Inherit each source subsystem's own lifecycle!
                            )
                            cloned_sub_ids.extend(csub.id for csub in cloned)
                            subsystem_lifecycle_step_ids.update(clone_steps)
                            for bi in batch_items:
                                sid = _as_int(bi["source_subsystem_id"])
                                if sid is not None and sid in cloned_by_src:
                                    cref = (bi.get("clone_ref") or f"tmp-clone-sub-{sid}").strip()
                                    sub_map[cref] = cloned_by_src[sid]
                                    sub_map[f"tmp-clone-sub-{sid}"] = cloned_by_src[sid]

                # 4b. Legacy blueprint clones (`clones`)
                for clone_spec in subs_step.get("clones") or []:
                    resolved_mapping: dict[int, int] = {}
                    for k, v in (clone_spec.get("org_unit_mapping") or {}).items():
                        ki = _as_int(k)
                        if ki is not None:
                            resolved_mapping[ki] = resolve_org(v).id
                    cloned, cloned_by_src, clone_steps = _clone_subsystems_into_project(
                        actor=actor,
                        source_project_id=_as_int(clone_spec["source_project_id"]),  # type: ignore[arg-type]
                        target_project=project,
                        source_subsystem_ids=clone_spec.get("source_subsystem_ids"),
                        org_unit_mapping=resolved_mapping,
                        include_members=bool(clone_spec.get("include_members", False)),
                        code_prefix=(clone_spec.get("code_prefix") or "").strip() or None,
                        lifecycle_steps=clone_spec.get("lifecycle_steps"),
                    )
                    cloned_sub_ids.extend(csub.id for csub in cloned)
                    subsystem_lifecycle_step_ids.update(clone_steps)
                    for sid, csub in cloned_by_src.items():
                        sub_map[f"tmp-clone-sub-{sid}"] = csub

                # 4c. Newly created subsystems (supports parent_subsystem_ref pointing to tmp-sub-* OR tmp-clone-sub-*)
                ordered_new_subs, _unused = _topological_sort_subsystems(
                    subs_step.get("new_subsystems") or []
                )
                for sspec in ordered_new_subs:
                    target_dept = resolve_org(sspec["org_unit_ref"])
                    parent_sub = (
                        sub_map[sspec["parent_subsystem_ref"]]
                        if sspec.get("parent_subsystem_ref")
                        else None
                    )
                    effective_lc_spec = (
                        sspec.get("lifecycle_steps")
                        if sspec.get("lifecycle_steps") is not None
                        else default_lc_spec
                    )
                    created_sub, step_ids = _create_subsystem_for_wizard(
                        actor=actor,
                        project=project,
                        target_dept=target_dept,
                        parent_sub=parent_sub,
                        sspec=sspec,
                        effective_lc_spec=effective_lc_spec,
                    )
                    sub_map[sspec["temp_id"]] = created_sub
                    created_sub_ids.append(created_sub.id)
                    subsystem_lifecycle_step_ids[str(created_sub.id)] = step_ids
                    if isinstance(effective_lc_spec, dict):
                        for cspec in effective_lc_spec.get("custom_steps") or []:
                            ctid = (cspec.get("temp_id") or "").strip()
                            cname = (cspec.get("name") or "").strip()
                            if ctid and cname:
                                step_obj = LifecycleStep.objects.filter(
                                    project=project, name__iexact=cname
                                ).first()
                                if step_obj is not None:
                                    lc_map[ctid] = step_obj

            created_custom_lc_ids = list(
                LifecycleStep.objects.filter(project=project).values_list("id", flat=True)
            )

            # ----------------------------------------------------------
            # C5: Create Staged Roles (each on the whole project or one department)
            # ----------------------------------------------------------
            created_role_ids: list[int] = []
            for rspec in roles_step.get("new_roles") or []:
                pg_obj = None
                if rspec.get("permission_group_id") is not None:
                    pg_obj = Group.objects.get(pk=_as_int(rspec["permission_group_id"]))
                elif rspec.get("permission_group_name"):
                    pg_obj = Group.objects.get(name=rspec["permission_group_name"].strip())

                raw_rtype = (rspec.get("role_type") or "").strip()
                rtype = raw_rtype or (
                    GROUP_TO_DEFAULT_ROLE_TYPE.get(pg_obj.name, MemberRoleType.MEMBER)
                    if pg_obj is not None
                    else MemberRoleType.MEMBER
                )
                is_leadership = (
                    bool(rspec["is_leadership"])
                    if "is_leadership" in rspec
                    else (rtype in (MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT))
                )
                role_ou = resolve_org(rspec["org_unit_ref"]) if rspec.get("org_unit_ref") is not None else None
                is_proj_specific = bool(rspec.get("is_project_specific", True))
                # A department belongs to the Program's unit, so its roles serve every Part.
                role_project = parent_project if parent_project is not None and role_ou is not None else project
                rdata: dict[str, Any] = {
                    "name": rspec["name"].strip(),
                    "scope": (
                        rspec.get("scope")
                        or (RoleScope.TECHNICAL if is_tech else RoleScope.CLUB)
                    ).strip(),
                    "role_type": rtype,
                    "default_scope_level": (
                        rspec.get("default_scope_level")
                        or RoleScopeLevel.DEPARTMENT
                    ).strip(),
                    "permission_group": pg_obj,
                    "org_unit": role_ou,
                    "is_leadership": is_leadership,
                    "grants_executive_bureau": bool(rspec.get("grants_executive_bureau", False)),
                    "project": role_project if is_proj_specific else None,
                }
                if "can_be_project_manager" in rspec:
                    rdata["can_be_project_manager"] = bool(rspec["can_be_project_manager"])
                if rspec.get("code"):
                    rdata["code"] = rspec["code"]
                created_role = RoleService.create(actor, rdata)
                role_map[rspec["temp_id"]] = created_role
                created_role_ids.append(created_role.id)

            # ----------------------------------------------------------
            # C6: Create Org Memberships (preserving existing primary + multi-dept invited primary guard!)
            # ----------------------------------------------------------
            created_membership_ids: list[int] = []
            members_with_primary: set[int] = set(
                Membership.objects.filter(is_primary=True, end_date__isnull=True).values_list(
                    "member_id", flat=True
                )
            )
            for oms in ma["org_memberships"]:
                m_obj = resolve_member(oms["member_ref"])
                u_obj = resolve_org(oms["org_unit_ref"])
                r_obj = resolve_role(oms["role_ref"])
                affected_member_ids.add(m_obj.id)

                if Membership.objects.filter(
                    member=m_obj, org_unit=u_obj, role=r_obj, end_date__isnull=True
                ).exists():
                    if r_obj.role_type == MemberRoleType.HEAD_OF_DEPARTMENT and u_obj.head_member_id is None:
                        u_obj.head_member = m_obj
                        u_obj.save(update_fields=["head_member", "updated_at"])
                    continue

                ms_data: dict[str, Any] = {
                    "member": m_obj,
                    "org_unit": u_obj,
                    "role": r_obj,
                }
                if (
                    r_obj.role_type == MemberRoleType.MEMBER
                    and oms.get("member_level") is not None
                    and oms.get("member_level") != ""
                ):
                    ms_data["member_level"] = oms["member_level"]
                if oms.get("charter_exception"):
                    ms_data["charter_exception"] = oms["charter_exception"].strip()

                if m_obj.id in members_with_primary:
                    ms_data["is_primary"] = False
                elif oms.get("is_primary") is not None:
                    ms_data["is_primary"] = bool(oms["is_primary"])
                else:
                    ms_data["is_primary"] = True

                created_ms = MembershipService.create(actor, ms_data)
                created_membership_ids.append(created_ms.id)
                if created_ms.is_primary:
                    members_with_primary.add(m_obj.id)

                if r_obj.role_type == MemberRoleType.HEAD_OF_DEPARTMENT and u_obj.head_member_id is None:
                    u_obj.head_member = m_obj
                    u_obj.save(update_fields=["head_member", "updated_at"])

            # ----------------------------------------------------------
            # C6b: Canonical Technical Program Team Board & Team Lead Sync (zero redundancy!)
            # ----------------------------------------------------------
            if is_program_commit:
                tb_unit_obj: OrgUnit | None = None
                for dspec in child_depts_step.get("new_departments") or []:
                    if _is_staged_team_board_dept(dspec):
                        tb_unit_obj = org_map.get((dspec.get("temp_id") or "").strip())
                        if tb_unit_obj is not None:
                            break
                if tb_unit_obj is None:
                    tb_unit_obj = ProjectService.find_team_board(owning_org)

                tb_lead_role_obj: Role | None = None
                tb_mgr_role_obj: Role | None = None
                for rspec in roles_step.get("new_roles") or []:
                    tid = (rspec.get("temp_id") or "").strip()
                    if _is_staged_team_lead_role(rspec) and tid in role_map:
                        tb_lead_role_obj = role_map[tid]
                    elif _is_staged_team_manager_role(rspec) and tid in role_map:
                        tb_mgr_role_obj = role_map[tid]

                tb_unit_obj, tb_lead_role_obj, _tb_mgr = ProjectService.ensure_program_team_board(
                    actor,
                    project,
                    team_board_unit=tb_unit_obj,
                    team_lead_role=tb_lead_role_obj,
                    team_manager_role=tb_mgr_role_obj,
                )

            # ----------------------------------------------------------
            # C7: ProjectMembers (including subsystem-scoped!) & Subsystem Assignments
            # ----------------------------------------------------------
            project_member_ids: list[int] = []
            synced_pm_row = (
                ProjectMember.objects.filter(
                    project=project, member=pm_member, is_project_manager=True, is_active=True
                ).first()
                if pm_member is not None
                else None
            )

            pm_role_override = (
                resolve_role(ma["project_manager_role_ref"])
                if ma["project_manager_role_ref"] is not None
                else None
            )

            pm_row_updated_from_list = False
            for pms in proj_members_spec:
                m_obj = resolve_member(pms["member_ref"])
                affected_member_ids.add(m_obj.id)
                r_obj = resolve_role(pms["role_ref"]) if pms.get("role_ref") is not None else None
                sub_obj = (
                    sub_map[pms["subsystem_ref"].strip()]
                    if (pms.get("subsystem_ref") or "").strip()
                    else None
                )
                u_obj = (
                    resolve_org(pms["org_unit_ref"])
                    if pms.get("org_unit_ref") is not None
                    else (sub_obj.org_unit if sub_obj is not None else None)
                )
                stype = (
                    ProjectMemberScope.SUBSYSTEM
                    if sub_obj is not None
                    else (pms.get("scope_type") or ProjectMemberScope.PROJECT).strip()
                )
                is_pm_flag = bool(pms.get("is_project_manager", False))

                if is_pm_flag and synced_pm_row is not None and m_obj.id == pm_member.id:
                    upd: dict[str, Any] = {
                        "scope_type": stype,
                        "org_unit": u_obj,
                        "subsystem": sub_obj,
                        "is_project_manager": True,
                    }
                    effective_role = r_obj or pm_role_override
                    if effective_role is not None:
                        upd["role_ref"] = effective_role
                    elif pms.get("role"):
                        upd["role"] = pms["role"].strip()
                    updated_row = ProjectMemberService.update_member(
                        actor, synced_pm_row, upd, notify=False
                    )
                    project_member_ids.append(updated_row.id)
                    pm_row_updated_from_list = True
                    continue

                if (
                    synced_pm_row is not None
                    and m_obj.id == pm_member.id
                    and r_obj is not None
                    and synced_pm_row.role_ref_id == r_obj.id
                    and synced_pm_row.org_unit_id == (u_obj.id if u_obj else None)
                    and synced_pm_row.subsystem_id == (sub_obj.id if sub_obj else None)
                ):
                    continue

                if ProjectMember.objects.filter(
                    project=project,
                    member=m_obj,
                    role_ref=r_obj,
                    org_unit=u_obj,
                    subsystem=sub_obj,
                    is_active=True,
                ).exists():
                    continue

                added = ProjectMemberService.add_member(
                    actor,
                    project,
                    {
                        "member": m_obj,
                        "role_ref": r_obj,
                        "role": (pms.get("role") or "").strip(),
                        "scope_type": stype,
                        "org_unit": u_obj,
                        "subsystem": sub_obj,
                        "is_project_manager": False,
                    },
                    notify=True,
                )
                project_member_ids.append(added.id)

            if synced_pm_row is not None and not pm_row_updated_from_list:
                if pm_role_override is not None:
                    synced_pm_row = ProjectMemberService.update_member(
                        actor, synced_pm_row, {"role_ref": pm_role_override}, notify=False
                    )
                project_member_ids.append(synced_pm_row.id)

            if parent_project is not None:
                # The heads and admins of the chosen departments come with them, in the role they hold.
                chosen_ids = [i for i in map(_as_int, child_depts_step.get("existing_org_unit_ids") or []) if i]
                for ms in Membership.objects.filter(
                    org_unit_id__in=chosen_ids,
                    end_date__isnull=True,
                    member__is_active=True,
                    role__role_type__in=(MemberRoleType.HEAD_OF_DEPARTMENT, MemberRoleType.ADMIN),
                ).select_related("member", "role", "org_unit"):
                    if ProjectMember.objects.filter(
                        project=project, member=ms.member, org_unit=ms.org_unit, is_active=True
                    ).exists():
                        continue
                    added = ProjectMemberService.add_member(
                        actor,
                        project,
                        {
                            "member": ms.member,
                            "role_ref": ms.role,
                            "scope_type": ProjectMemberScope.DEPARTMENT,
                            "org_unit": ms.org_unit,
                        },
                        notify=True,
                    )
                    project_member_ids.append(added.id)
                    affected_member_ids.add(ms.member_id)

            subsystem_assignment_ids: list[int] = []
            if is_tech:
                for sa in ma["subsystem_assignments"]:
                    m_obj = resolve_member(sa["member_ref"])
                    s_obj = sub_map[sa["subsystem_ref"].strip()]
                    affected_member_ids.add(m_obj.id)
                    ms_sub = _assign_subsystem_member_for_wizard(
                        actor=actor,
                        subsystem=s_obj,
                        member=m_obj,
                        member_level=(sa.get("member_level") or SubsystemMemberLevel.MAIN).strip(),
                        note=(sa.get("note") or "").strip(),
                    )
                    subsystem_assignment_ids.append(ms_sub.id)

            # ----------------------------------------------------------
            # C8: Notifications, Final Dual-Lane Group Sync & Idempotent Summary
            # ----------------------------------------------------------
            if pm_member is not None:
                _notify_project_member(
                    recipient_id=pm_member.id,
                    actor=actor,
                    project=project,
                    event="project_manager_designated",
                    message=f"You have been designated Project Manager of {project.name}.",
                )
            if project.status == ProjectStatus.ACTIVE:
                for recipient_id in affected_member_ids:
                    if recipient_id != actor.id:
                        Notification.objects.create(
                            member_id=recipient_id,
                            kind=NotificationKind.MESSAGE,
                            actor=actor,
                            message=f"Project {project.name} has been launched.",
                            data={
                                "event": "project_launched",
                                "project": project.name,
                                "project_id": project.id,
                            },
                            related_entity_type="project",
                            related_entity_id=project.id,
                        )

            if callable(_after_step_hook):
                _after_step_hook(project)

            if affected_member_ids:
                GroupSyncService.sync_members(affected_member_ids, sync_staff=True)

            commit_summary = {
                "draft_id": str(draft.id),
                "project_id": project.id,
                "project_code": project.code,
                "project_name": project.name,
                "project_type": project.project_type,
                "hierarchy_role": project.hierarchy_role,
                "related_technical_project_id": project.related_technical_project_id,
                "owning_org_unit_id": owning_org.id,
                "created_org_unit_ids": created_org_ids,
                "participating_org_unit_ids": [u.id for u in participating_orgs],
                "created_role_ids": created_role_ids,
                "invited_member_ids": invited_member_ids,
                "created_membership_ids": created_membership_ids,
                "subsystem_lifecycle_step_ids": subsystem_lifecycle_step_ids,
                "created_custom_lifecycle_step_ids": created_custom_lc_ids,
                "cloned_subsystem_ids": cloned_sub_ids,
                "created_subsystem_ids": created_sub_ids,
                "project_member_ids": project_member_ids,
                "subsystem_assignment_ids": subsystem_assignment_ids,
                "temp_id_map": {
                    "org_units": {tid: obj.id for tid, obj in org_map.items()},
                    "roles": {tid: obj.id for tid, obj in role_map.items()},
                    "members": {tid: obj.id for tid, obj in member_map.items()},
                    "lifecycle_steps": {tid: obj.id for tid, obj in lc_map.items()},
                    "subsystems": {tid: obj.id for tid, obj in sub_map.items()},
                },
                "send_invitation_emails": bool(send_invitation_emails),
            }

            draft.status = WizardDraftStatus.COMMITTED
            draft.committed_project = project
            draft.idempotency_key = clean_idem
            draft.commit_summary = commit_summary
            draft.committed_at = timezone.now()
            draft.version += 1
            draft.save(
                update_fields=[
                    "status",
                    "committed_project",
                    "idempotency_key",
                    "commit_summary",
                    "committed_at",
                    "version",
                    "updated_at",
                ]
            )

        return project, commit_summary, True
