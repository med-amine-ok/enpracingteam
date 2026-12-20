"""
ProjectWizardService — dual-path Project Creation Wizard engine.

Supports:
  - Workflow A (Club Project, 5 data steps + review):
      basics -> org_structure -> roles -> roster -> assignments -> validate/commit
  - Workflow B (Technical Project, 7 data steps + review):
      basics -> org_structure -> child_departments -> subsystems
      -> roles -> roster -> assignments -> validate/commit

Guarantees:
  - Resumable JSONB staging (`ProjectWizardDraft`) with optimistic locking (`version`, 409 on conflict).
  - Strict cross-step read-only dry-run validation (`/validate/`) returning machine-readable
    `{step_key, item_ref, field, message}` pointers, warnings, and exact creation_summary.
  - Deterministic temp-ID resolution (`tmp-org-*`, `tmp-lc-*`, `tmp-sub-*`, `tmp-role-*`, `tmp-mem-*`).
  - Single `@transaction.atomic` commit (`/commit/`) with `SELECT ... FOR UPDATE` on the draft,
    idempotent double-commit (`200 OK`), and `transaction.on_commit()` welcome emails
    so any rollback leaves 0 orphan rows and sends 0 phantom emails.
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
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied, ValidationError as DRFValidationError

from apps.communication.models import Notification, NotificationKind
from apps.members.access import is_club_system_admin
from apps.members.models import (
    CLUB_UNIT_TYPES,
    TECHNICAL_DEPT_TYPES,
    TECHNICAL_TEAM_TYPES,
    Member,
    MemberLevel,
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
    RoleScopeLevel,
)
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
    ProjectCategory,
    ProjectKind,
    ProjectMember,
    ProjectMemberScope,
    ProjectStatus,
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
    SubsystemStepProgress,
)
from apps.task_management.models import Season

MAX_SUBSYSTEM_DEPTH = 3

CLUB_WORKFLOW_STEPS: tuple[str, ...] = (
    "basics",
    "org_structure",
    "roles",
    "roster",
    "assignments",
)
TECHNICAL_WORKFLOW_STEPS: tuple[str, ...] = (
    "basics",
    "org_structure",
    "child_departments",
    "subsystems",
    "roles",
    "roster",
    "assignments",
)
TECHNICAL_ONLY_STEPS: frozenset[str] = frozenset(
    {"child_departments", "subsystems"}
)
WORKFLOW_STEPS_BY_TYPE: dict[str, tuple[str, ...]] = {
    WizardWorkflowType.CLUB: CLUB_WORKFLOW_STEPS,
    WizardWorkflowType.TECHNICAL: TECHNICAL_WORKFLOW_STEPS,
}
WIZARD_ALLOWED_TARGET_STATUSES: frozenset[str] = frozenset(
    {ProjectStatus.PLANNED, ProjectStatus.ACTIVE}
)
WIZARD_TECHNICAL_CATEGORIES: frozenset[str] = frozenset(
    {ProjectCategory.IC, ProjectCategory.EV, ProjectCategory.COMPLEMENTARY}
)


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


def _has_project_scoped_lifecycle_steps() -> bool:
    return any(f.name == "project" for f in LifecycleStep._meta.fields)


def _global_lifecycle_steps() -> list[LifecycleStep]:
    qs = LifecycleStep.objects.all()
    if _has_project_scoped_lifecycle_steps():
        qs = qs.filter(project__isnull=True)
    return list(qs.order_by("step_order", "id"))


def _build_subsystem_tree(project_id: int) -> list[dict]:
    """Build nested subsystem tree (delegates to Phase 3 SubsystemService when available)."""
    try:
        from apps.subsystems.services import SubsystemService

        return SubsystemService.build_tree(project_id=project_id)
    except ImportError:
        pass

    subs = list(
        Subsystem.objects.filter(project_id=project_id)
        .select_related("org_unit")
        .order_by("org_unit_id", "id")
    )
    nodes: dict[int, dict] = {}
    for s in subs:
        nodes[s.id] = {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "org_unit_id": s.org_unit_id,
            "org_unit_name": s.org_unit.name,
            "parent_subsystem_id": s.parent_subsystem_id,
            "status": s.status,
            "children": [],
        }
    roots: list[dict] = []
    for s in subs:
        node = nodes[s.id]
        if s.parent_subsystem_id and s.parent_subsystem_id in nodes:
            nodes[s.parent_subsystem_id]["children"].append(node)
        else:
            roots.append(node)
    return roots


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
) -> tuple[list[Subsystem], dict[str, list[int]]]:
    """Clone subsystems into `target_project` (uses Phase 3 SubsystemService when present)."""
    try:
        from apps.subsystems.services import LifecycleService, SubsystemService

        cloned = SubsystemService.clone_from_project(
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
        return cloned, step_map
    except ImportError:
        pass

    qs = Subsystem.objects.filter(project_id=source_project_id).order_by("id")
    if source_subsystem_ids is not None:
        clean_ids = [i for i in (_as_int(x) for x in source_subsystem_ids) if i is not None]
        qs = qs.filter(id__in=clean_ids)
    sources = list(qs)
    if not sources:
        return [], {}

    # Order parents before children among matched sources.
    source_by_id = {s.id: s for s in sources}
    ordered_sources: list[Subsystem] = []
    placed: set[int] = set()

    def _visit(sub: Subsystem) -> None:
        if sub.id in placed:
            return
        if sub.parent_subsystem_id in source_by_id and sub.parent_subsystem_id not in placed:
            _visit(source_by_id[sub.parent_subsystem_id])
        placed.add(sub.id)
        ordered_sources.append(sub)

    for s in sources:
        _visit(s)

    global_steps = _global_lifecycle_steps()
    selected_global_ids = _extract_selected_global_step_ids(lifecycle_steps, global_steps)
    today = timezone.localdate()

    clone_map: dict[int, Subsystem] = {}
    cloned_list: list[Subsystem] = []
    step_map: dict[str, list[int]] = {}

    for src in ordered_sources:
        target_ou_id = org_unit_mapping.get(src.org_unit_id, src.org_unit_id)
        new_code = None
        if code_prefix and src.code:
            candidate = slugify(f"{code_prefix}-{src.code}")[:100]
            if candidate and not Subsystem.objects.filter(code=candidate).exists():
                new_code = candidate
        csub = Subsystem.objects.create(
            code=new_code,
            name=src.name,
            project=target_project,
            org_unit_id=target_ou_id,
            parent_subsystem=clone_map.get(src.parent_subsystem_id),
            status=SubsystemStatus.PLANNED,
        )
        clone_map[src.id] = csub
        cloned_list.append(csub)

        created_step_ids: list[int] = []
        for step_id in selected_global_ids:
            SubsystemStepProgress.objects.get_or_create(
                subsystem=csub,
                lifecycle_step_id=step_id,
                defaults={"is_complete": False},
            )
            created_step_ids.append(step_id)
        step_map[str(csub.id)] = created_step_ids

        if include_members:
            for ms in MemberSubsystem.objects.filter(subsystem=src, end_date__isnull=True):
                if Membership.objects.filter(
                    member_id=ms.member_id, org_unit_id=target_ou_id, end_date__isnull=True
                ).exists():
                    MemberSubsystem.objects.get_or_create(
                        subsystem=csub,
                        member_id=ms.member_id,
                        start_date=today,
                        defaults={"member_level": ms.member_level, "note": ms.note},
                    )

    return cloned_list, step_map


def _extract_selected_global_step_ids(
    lc_spec: Any, global_steps: list[LifecycleStep]
) -> list[int]:
    if lc_spec is None:
        return [s.id for s in global_steps]
    raw_sel = None
    if isinstance(lc_spec, list):
        raw_sel = lc_spec
    elif isinstance(lc_spec, dict):
        mode = (lc_spec.get("mode") or "").strip().lower()
        raw_sel = lc_spec.get("selected_steps")
        if raw_sel is None:
            raw_sel = lc_spec.get("steps")
        if mode == "default" or (not mode and raw_sel is None):
            return [s.id for s in global_steps]
    if not raw_sel:
        return [s.id for s in global_steps]
    ids: list[int] = []
    valid_ids = {s.id for s in global_steps}
    for entry in raw_sel:
        if isinstance(entry, dict):
            sid = _as_int(entry.get("lifecycle_step_id"))
            if sid is not None and sid in valid_ids and sid not in ids:
                ids.append(sid)
    return ids or [s.id for s in global_steps]


def _create_subsystem_for_wizard(
    *,
    actor: Member,
    project: Project,
    target_dept: OrgUnit,
    parent_sub: Subsystem | None,
    sspec: dict,
    effective_lc_spec: Any,
) -> tuple[Subsystem, list[int]]:
    """Create a staged subsystem + lifecycle steps (delegates to Phase 3 SubsystemService when present)."""
    try:
        from apps.subsystems.services import LifecycleService, SubsystemService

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
        created_sub = SubsystemService.create(
            actor, sub_data, bypass_dept_permission=True
        )
        rows = LifecycleService.applicable_steps_for_subsystem(created_sub)
        return created_sub, [r.lifecycle_step_id for r in rows]
    except ImportError:
        pass

    kwargs: dict[str, Any] = {
        "name": sspec["name"].strip(),
        "project": project,
        "org_unit": target_dept,
        "parent_subsystem": parent_sub,
        "status": sspec.get("status") or SubsystemStatus.PLANNED,
    }
    if sspec.get("code"):
        kwargs["code"] = sspec["code"].strip()
    if any(f.name == "description" for f in Subsystem._meta.fields):
        kwargs["description"] = (sspec.get("description") or "").strip()

    created_sub = Subsystem.objects.create(**kwargs)
    global_steps = _global_lifecycle_steps()
    step_ids = _extract_selected_global_step_ids(effective_lc_spec, global_steps)
    for sid in step_ids:
        SubsystemStepProgress.objects.get_or_create(
            subsystem=created_sub,
            lifecycle_step_id=sid,
            defaults={"is_complete": False},
        )
    return created_sub, step_ids


def _assign_subsystem_member_for_wizard(
    *,
    actor: Member,
    subsystem: Subsystem,
    member: Member,
    member_level: str,
    note: str,
) -> MemberSubsystem:
    """Assign a member to a subsystem (delegates to Phase 3 MemberSubsystemService when present)."""
    try:
        from apps.subsystems.services import MemberSubsystemService

        return MemberSubsystemService.assign(
            actor=actor,
            subsystem_id=subsystem.id,
            member_id=member.id,
            member_level=member_level,
            note=note,
            bypass_dept_permission=True,
        )
    except ImportError:
        pass

    existing = MemberSubsystem.objects.filter(
        subsystem=subsystem, member=member, end_date__isnull=True
    ).first()
    if existing is not None:
        return existing
    return MemberSubsystem.objects.create(
        subsystem=subsystem,
        member=member,
        member_level=member_level,
        start_date=timezone.localdate(),
        note=note,
    )


def _topological_sort_subsystems(items: list[dict]) -> tuple[list[dict], list[str]]:
    """
    Order staged `new_subsystems` parents-before-children.
    Returns `(ordered_items, cyclic_temp_ids)`.
    """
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


class ProjectWizardService:
    """Orchestration engine for the Dual-Path Project Creation Wizard."""

    # ------------------------------------------------------------------
    # 1. Bootstrap Metadata
    # ------------------------------------------------------------------

    @classmethod
    def get_bootstrap_payload(cls, actor: Member) -> dict:
        """Single-shot read of all catalogs needed to drive the Club & Technical wizards."""
        if not is_club_system_admin(actor):
            raise PermissionDenied(
                _("Only club system administrators can access the project creation wizard.")
            )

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
        fs_team = next((u for u in active_units if u.code == "fs-team"), None)

        technical_programs = list(
            Project.objects.filter(project_kind=ProjectKind.TECHNICAL_PROGRAM)
            .select_related("org_unit", "season")
            .order_by("-id")
            .values(
                "id",
                "code",
                "name",
                "category",
                "org_unit_id",
                "org_unit__code",
                "org_unit__name",
                "season_id",
                "status",
            )
        )

        # Executable technical projects eligible as subsystem blueprint sources
        bp_projects = list(
            Project.objects.filter(
                category__in=WIZARD_TECHNICAL_CATEGORIES,
                project_kind__in=[ProjectKind.TECHNICAL_PART, ProjectKind.TECHNICAL_STANDALONE],
            )
            .select_related("org_unit")
            .order_by("-id")
        )
        blueprint_projects = [
            {
                "id": bp.id,
                "code": bp.code,
                "name": bp.name,
                "category": bp.category,
                "project_kind": bp.project_kind,
                "org_unit_id": bp.org_unit_id,
                "org_unit_name": bp.org_unit.name,
                "subsystems_tree": _build_subsystem_tree(bp.id),
            }
            for bp in bp_projects
        ]

        global_steps = _global_lifecycle_steps()
        catalog_roles = list(
            Role.objects.filter(project__isnull=True)
            .select_related("permission_group")
            .order_by("scope", "name")
        )

        return {
            "seasons": seasons,
            "org_units": org_tree,
            "defaults": {
                "root_org_unit_id": root_unit.id if root_unit else None,
                "project_department_id": dept_projet.id if dept_projet else None,
                "default_technical_parent_id": dept_projet.id if dept_projet else None,
                "fs_team_id": fs_team.id if fs_team else None,
            },
            "technical_programs": technical_programs,
            "blueprint_projects": blueprint_projects,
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
        if not is_club_system_admin(actor):
            raise PermissionDenied(
                _("Only club system administrators can create project wizard drafts.")
            )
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

            payload = dict(draft.payload or {})
            target_workflow = draft.workflow_type

            # Handle club <-> technical branch switch cleanly on basics step
            if step_key == "basics":
                cat = (data.get("category") or "").strip()
                if cat == ProjectCategory.CLUB:
                    target_workflow = WizardWorkflowType.CLUB
                elif cat in WIZARD_TECHNICAL_CATEGORIES:
                    target_workflow = WizardWorkflowType.TECHNICAL

                if target_workflow != draft.workflow_type:
                    for stale_key in (*TECHNICAL_ONLY_STEPS, "org_structure", "assignments"):
                        payload.pop(stale_key, None)
                    draft.workflow_type = target_workflow

            allowed_steps = WORKFLOW_STEPS_BY_TYPE.get(draft.workflow_type, CLUB_WORKFLOW_STEPS)
            if step_key not in allowed_steps:
                raise DRFValidationError(
                    {
                        "step_key": (
                            f"Step '{step_key}' is not valid for workflow '{draft.workflow_type}'. "
                            f"Allowed steps: {', '.join(allowed_steps)}."
                        )
                    }
                )

            payload[step_key] = data
            draft.payload = payload
            draft.current_step = step_key
            draft.version += 1
            draft.save(
                update_fields=["workflow_type", "payload", "current_step", "version", "updated_at"]
            )

        validation = cls.validate_draft(actor, draft)
        step_errors = validation["errors_by_step"].get(step_key, [])
        step_warnings = [w for w in validation["warnings"] if w["step_key"] == step_key]
        return draft, step_errors, step_warnings

    @classmethod
    def check_draft_emails(
        cls, draft: ProjectWizardDraft, emails: list[str] | None = None
    ) -> dict:
        if emails is None:
            roster = (draft.payload or {}).get("roster") or {}
            staged = roster.get("new_members") or []
            emails = [m.get("email", "") for m in staged if isinstance(m, dict)]
        return MemberService.check_emails(emails)

    # ------------------------------------------------------------------
    # 3. Comprehensive Read-Only Dry-Run Validation
    # ------------------------------------------------------------------

    @classmethod
    def validate_draft(cls, actor: Member, draft: ProjectWizardDraft) -> dict:
        """
        Read-only cross-step validation over `draft.payload`.
        Produces `{is_valid, errors, errors_by_step, warnings, creation_summary}` without
        mutating any database table.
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
            add_err("basics", "name", "Project name is required.")

        raw_code = (basics.get("code") or "").strip()
        if raw_code:
            slug = slugify(raw_code)
            if not slug:
                add_err("basics", "code", "Project code must contain alphanumeric characters.")
            elif Project.objects.filter(code=slug).exists():
                add_err("basics", "code", f"Project code '{slug}' is already in use.")

        raw_key = (basics.get("key") or "").strip().upper()
        if raw_key:
            if not re.fullmatch(r"[A-Z0-9]{2,10}", raw_key):
                add_err("basics", "key", "Give 2 to 10 capital letters or digits, e.g. EV27.")
            elif re.fullmatch(r"P\d+", raw_key):
                add_err("basics", "key", "P followed by digits is reserved for projects without a key.")
            elif Project.objects.filter(key=raw_key).exists():
                add_err("basics", "key", f"Reference key '{raw_key}' is already in use.")

        category = (basics.get("category") or "").strip()
        if is_tech:
            if category not in WIZARD_TECHNICAL_CATEGORIES:
                add_err(
                    "basics",
                    "category",
                    "Technical workflow requires category in {'ic', 'ev', 'complementary_competition'}.",
                )
        else:
            if category != ProjectCategory.CLUB:
                add_err("basics", "category", "Club workflow requires category='club_project'.")

        parent_project: Project | None = None
        parent_project_id = _as_int(basics.get("parent_project_id"))
        if basics.get("parent_project_id") is not None and parent_project_id is None:
            add_err("basics", "parent_project_id", "parent_project_id must be an integer.")
        elif parent_project_id is not None:
            parent_project = (
                Project.objects.select_related("org_unit").filter(pk=parent_project_id).first()
            )
            if parent_project is None:
                add_err("basics", "parent_project_id", "Selected parent_project does not exist.")
            elif parent_project.project_kind != ProjectKind.TECHNICAL_PROGRAM:
                add_err(
                    "basics",
                    "parent_project_id",
                    "parent_project must be a main technical program (project_kind='technical_program').",
                )
            elif not is_tech:
                add_err("basics", "parent_project_id", "Club projects cannot have a parent_project.")

        inferred_kind = (
            Project.infer_project_kind(category, parent_project=parent_project)
            if category in ProjectCategory.values
            else (ProjectKind.TECHNICAL_STANDALONE if is_tech else ProjectKind.CLUB)
        )
        explicit_kind = basics.get("project_kind")
        if explicit_kind and explicit_kind != inferred_kind:
            if not (
                category == ProjectCategory.COMPLEMENTARY
                and explicit_kind in (ProjectKind.TECHNICAL_STANDALONE, ProjectKind.TECHNICAL_PART)
            ):
                add_err(
                    "basics",
                    "project_kind",
                    f"project_kind '{explicit_kind}' is incompatible with category '{category}'.",
                )
        project_kind = explicit_kind or inferred_kind
        if parent_project is not None and project_kind != ProjectKind.TECHNICAL_PART:
            add_err(
                "basics",
                "project_kind",
                "A project with a parent_project must use project_kind='technical_part'.",
            )

        season_id = _as_int(basics.get("season_id"))
        if basics.get("season_id") is not None:
            if season_id is None or not Season.objects.filter(pk=season_id).exists():
                add_err("basics", "season_id", "Selected season does not exist.")

        start_dt, start_err = _parse_iso_date(basics.get("start_date"))
        end_dt, end_err = _parse_iso_date(basics.get("end_date"))
        if start_err:
            add_err("basics", "start_date", start_err)
        if end_err:
            add_err("basics", "end_date", end_err)
        if start_dt and end_dt and end_dt < start_dt:
            add_err("basics", "end_date", "end_date cannot be earlier than start_date.")

        # --------------------------------------------------------------
        # Step 2: org_structure
        # --------------------------------------------------------------
        org_step = payload.get("org_structure") or {}
        mode = (org_step.get("mode") or "").strip().lower()
        if not mode:
            if is_tech and parent_project is not None:
                mode = "existing"
            elif org_step.get("new_org_unit"):
                mode = "new"
            elif org_step.get("existing_org_unit_id") is not None:
                mode = "existing"

        owning_existing_org: OrgUnit | None = None
        owning_new_org_spec: dict | None = None
        owning_org_ref: int | str | None = None
        owning_org_name: str = ""

        staged_orgs_by_tid: dict[str, dict] = {}
        staged_org_name_keys: set[tuple[Any, str]] = set()
        staged_org_codes: set[str] = set()
        participating_dept_refs: set[int | str] = set()
        tech_subtree_refs: set[int | str] = set()

        def _validate_new_org_spec(
            step_key: str,
            spec: dict,
            *,
            expected_types: frozenset[str],
            parent_ref: int | str | None,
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
                add_err(step_key, "name", "Org unit name is required.", item_ref=tid)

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
                        f"Duplicate staged org unit name '{oname}' under the same parent.",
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
                            f"An active org unit named '{oname}' already exists under this parent.",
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

            staged_orgs_by_tid[tid] = {
                **spec,
                "temp_id": tid,
                "name": oname,
                "type": otype,
                "resolved_parent_ref": parent_ref,
            }
            return tid

        if mode == "existing":
            ex_id = _as_int(org_step.get("existing_org_unit_id"))
            if ex_id is None and is_tech and parent_project is not None:
                ex_id = parent_project.org_unit_id
            if ex_id is None:
                add_err("org_structure", "existing_org_unit_id", "Select an existing owning org unit.")
            else:
                owning_existing_org = OrgUnit.objects.filter(pk=ex_id).first()
                if owning_existing_org is None:
                    add_err("org_structure", "existing_org_unit_id", "Selected org unit does not exist.")
                elif not owning_existing_org.is_active:
                    add_err("org_structure", "existing_org_unit_id", "Selected org unit is inactive.")
                else:
                    owning_org_ref = owning_existing_org.id
                    owning_org_name = owning_existing_org.name
                    if not is_tech:
                        if owning_existing_org.type not in CLUB_UNIT_TYPES:
                            add_err(
                                "org_structure",
                                "existing_org_unit_id",
                                f"Club projects must belong to a club_department or club_pole (got '{owning_existing_org.type}').",
                            )
                        else:
                            participating_dept_refs.add(owning_existing_org.id)
                    else:
                        if owning_existing_org.type not in TECHNICAL_TEAM_TYPES:
                            add_err(
                                "org_structure",
                                "existing_org_unit_id",
                                f"Technical projects must belong to an fs_team or technical_team (got '{owning_existing_org.type}').",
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
                                "A technical program part must share its parent program's owning team org unit.",
                            )
                        elif project_kind == ProjectKind.TECHNICAL_STANDALONE:
                            if Project.objects.filter(
                                org_unit=owning_existing_org,
                                status__in=[
                                    ProjectStatus.PLANNED,
                                    ProjectStatus.ACTIVE,
                                    ProjectStatus.ON_HOLD,
                                ],
                            ).exists():
                                add_err(
                                    "org_structure",
                                    "existing_org_unit_id",
                                    "Selected technical_team is already owned by another active/planned project. "
                                    "Create a dedicated new technical_team instead.",
                                )
                        tech_subtree_refs.add(owning_existing_org.id)

        elif mode == "new":
            if is_tech and parent_project is not None:
                add_err(
                    "org_structure",
                    "mode",
                    "Technical program parts (with parent_project_id) must reuse their parent program's team org unit.",
                )
            new_spec = org_step.get("new_org_unit")
            if not isinstance(new_spec, dict):
                add_err("org_structure", "new_org_unit", "new_org_unit specification is required when mode='new'.")
            else:
                proj_dept = OrgUnitService.get_project_department()
                if not is_tech:
                    parent_id = _as_int(new_spec.get("parent_id")) or (
                        proj_dept.id if proj_dept else None
                    )
                    parent_obj = OrgUnit.objects.filter(pk=parent_id, is_active=True).first() if parent_id else None
                    if parent_obj is None:
                        add_err(
                            "org_structure",
                            "parent_id",
                            "Valid active Project Department ('dept-projet') parent org unit is required.",
                        )
                    elif proj_dept is not None and (
                        parent_obj.id != proj_dept.id
                        and proj_dept.id not in parent_obj.ancestor_ids()
                    ):
                        add_err(
                            "org_structure",
                            "parent_id",
                            f"Every newly created project org unit must be under '{proj_dept.name}' "
                            f"(code='{proj_dept.code}').",
                        )
                    tid = _validate_new_org_spec(
                        "org_structure",
                        new_spec,
                        expected_types=frozenset({OrgUnitType.CLUB_POLE}),
                        parent_ref=parent_obj.id if parent_obj else None,
                        parent_type_known=parent_obj.type if parent_obj else None,
                        default_type=OrgUnitType.CLUB_POLE,
                    )
                    if tid:
                        owning_new_org_spec = staged_orgs_by_tid[tid]
                        owning_org_ref = tid
                        owning_org_name = owning_new_org_spec["name"]
                        participating_dept_refs.add(tid)
                else:
                    parent_id = _as_int(new_spec.get("parent_id")) or (
                        proj_dept.id if proj_dept else None
                    )
                    parent_obj = OrgUnit.objects.filter(pk=parent_id, is_active=True).first() if parent_id else None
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
                        parent_type_known=parent_obj.type if parent_obj else None,
                        default_type=OrgUnitType.TECHNICAL_TEAM,
                    )
                    if tid:
                        owning_new_org_spec = staged_orgs_by_tid[tid]
                        owning_org_ref = tid
                        owning_org_name = owning_new_org_spec["name"]
                        tech_subtree_refs.add(tid)
        else:
            add_err("org_structure", "mode", "org_structure.mode must be 'existing' or 'new'.")

        if not is_tech:
            for pole in org_step.get("new_child_poles") or []:
                if not isinstance(pole, dict):
                    add_err("org_structure", "new_child_poles", "Each child pole must be an object.")
                    continue
                p_ref = pole.get("parent_ref") or owning_org_ref
                p_type = None
                if isinstance(p_ref, int):
                    p_obj = OrgUnit.objects.filter(pk=p_ref, is_active=True).first()
                    p_type = p_obj.type if p_obj else None
                elif isinstance(p_ref, str) and p_ref in staged_orgs_by_tid:
                    p_type = staged_orgs_by_tid[p_ref]["type"]
                tid = _validate_new_org_spec(
                    "org_structure",
                    pole,
                    expected_types=frozenset({OrgUnitType.CLUB_POLE}),
                    parent_ref=p_ref,
                    parent_type_known=p_type,
                    default_type=OrgUnitType.CLUB_POLE,
                )
                if tid:
                    participating_dept_refs.add(tid)

            for extra_ref in org_step.get("participating_org_unit_ids") or []:
                ex_id = _as_int(extra_ref)
                if ex_id is not None:
                    u = OrgUnit.objects.filter(pk=ex_id, is_active=True).first()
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
                        participating_dept_refs.add(u.id)
                elif isinstance(extra_ref, str) and extra_ref in staged_orgs_by_tid:
                    participating_dept_refs.add(extra_ref)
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
                dept = OrgUnit.objects.filter(pk=did, is_active=True).first()
                if dept is None:
                    add_err(
                        "child_departments",
                        "existing_org_unit_ids",
                        f"Department id={did} does not exist or is inactive.",
                        item_ref=str(did),
                    )
                elif dept.type not in TECHNICAL_DEPT_TYPES:
                    add_err(
                        "child_departments",
                        "existing_org_unit_ids",
                        f"Org unit '{dept.name}' must be a technical department (fs_department or technical_department).",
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
                    participating_dept_refs.add(dept.id)
                    tech_subtree_refs.add(dept.id)

            owning_team_type = (
                owning_existing_org.type
                if owning_existing_org is not None
                else (owning_new_org_spec["type"] if owning_new_org_spec else OrgUnitType.TECHNICAL_TEAM)
            )
            allowed_child_types = (
                frozenset({OrgUnitType.FS_DEPARTMENT, OrgUnitType.TECHNICAL_DEPARTMENT})
                if owning_team_type == OrgUnitType.FS_TEAM
                else frozenset({OrgUnitType.TECHNICAL_DEPARTMENT})
            )
            default_child_type = (
                OrgUnitType.FS_DEPARTMENT
                if owning_team_type == OrgUnitType.FS_TEAM
                else OrgUnitType.TECHNICAL_DEPARTMENT
            )

            for dspec in child_depts_step.get("new_departments") or []:
                if not isinstance(dspec, dict):
                    add_err("child_departments", "new_departments", "Each new department must be an object.")
                    continue
                tid = _validate_new_org_spec(
                    "child_departments",
                    dspec,
                    expected_types=allowed_child_types,
                    parent_ref=owning_org_ref,
                    parent_type_known=owning_team_type,
                    default_type=default_child_type,
                )
                if tid:
                    participating_dept_refs.add(tid)
                    tech_subtree_refs.add(tid)

            if not participating_dept_refs:
                add_warn(
                    "child_departments",
                    "departments",
                    "No technical child departments are selected or staged yet.",
                )

        # --------------------------------------------------------------
        # Step 4: subsystems & per-subsystem lifecycle steps (Workflow B only)
        # --------------------------------------------------------------
        staged_subs_by_tid: dict[str, dict] = {}
        planned_clone_count = 0
        staged_custom_lc_names: set[str] = set()
        total_subsystem_lifecycle_steps = 0

        if is_tech:
            subs_step = payload.get("subsystems") or {}
            global_templates = {s.id: s for s in _global_lifecycle_steps()}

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
                            "Custom lifecycle step name is required.",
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
                            "At least one lifecycle step must be selected or created when mode='custom'.",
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

            # Validate blueprint clones
            for cidx, clone_spec in enumerate(subs_step.get("clones") or []):
                cref = f"clone-{cidx + 1}"
                if not isinstance(clone_spec, dict):
                    add_err("subsystems", "clones", "Each clone entry must be an object.", item_ref=cref)
                    continue
                if clone_spec.get("lifecycle_steps") is not None:
                    _validate_lc_spec(clone_spec.get("lifecycle_steps"), ref_label=cref)
                src_pid = _as_int(clone_spec.get("source_project_id"))
                if src_pid is None or not Project.objects.filter(pk=src_pid).exists():
                    add_err(
                        "subsystems",
                        "source_project_id",
                        "Blueprint source_project_id does not exist.",
                        item_ref=cref,
                    )
                    continue
                src_qs = Subsystem.objects.filter(project_id=src_pid).select_related("org_unit")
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
                        item_ref=cref,
                    )
                    continue
                raw_mapping = clone_spec.get("org_unit_mapping") or {}
                norm_mapping: dict[int, int | str] = {}
                for k, v in raw_mapping.items():
                    ki = _as_int(k)
                    if ki is None:
                        continue
                    vi = _as_int(v)
                    norm_mapping[ki] = vi if vi is not None else v

                for src_sub in matched_src:
                    mapped_target = norm_mapping.get(src_sub.org_unit_id, src_sub.org_unit_id)
                    if mapped_target not in participating_dept_refs:
                        add_err(
                            "subsystems",
                            "org_unit_mapping",
                            f"Cloned subsystem '{src_sub.name}' maps to department '{mapped_target}', "
                            "which is not in this project's participating technical departments.",
                            item_ref=cref,
                        )
                        break
                planned_clone_count += len(matched_src)

            # Validate staged new subsystems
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
                    add_err("subsystems", "name", "Subsystem name is required.", item_ref=tid)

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
                ou_ref: int | str | None = _as_int(raw_ou) if _as_int(raw_ou) is not None else raw_ou
                if ou_ref not in participating_dept_refs:
                    add_err(
                        "subsystems",
                        "org_unit_ref",
                        f"Subsystem department '{raw_ou}' must belong to this project's technical child departments.",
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

                if sspec.get("lifecycle_steps") is not None:
                    total_subsystem_lifecycle_steps += _validate_lc_spec(
                        sspec.get("lifecycle_steps"), ref_label=tid
                    )
                else:
                    total_subsystem_lifecycle_steps += default_lc_count

                staged_subs_by_tid[tid] = {**sspec, "temp_id": tid, "name": sname, "resolved_org_ref": ou_ref}

            _, cyclic_tids = _topological_sort_subsystems(list(staged_subs_by_tid.values()))
            for ctid in set(cyclic_tids):
                add_err("subsystems", "parent_subsystem_ref", "Circular subsystem hierarchy detected.", item_ref=ctid)

            for tid, sspec in staged_subs_by_tid.items():
                pref = sspec.get("parent_subsystem_ref")
                if not pref:
                    continue
                if pref == tid:
                    add_err("subsystems", "parent_subsystem_ref", "A subsystem cannot be its own parent.", item_ref=tid)
                    continue
                if pref not in staged_subs_by_tid:
                    add_err(
                        "subsystems",
                        "parent_subsystem_ref",
                        f"Parent subsystem '{pref}' does not exist in staged new_subsystems.",
                        item_ref=tid,
                    )
                    continue
                if staged_subs_by_tid[pref]["resolved_org_ref"] != sspec["resolved_org_ref"]:
                    add_err(
                        "subsystems",
                        "parent_subsystem_ref",
                        "Parent subsystem must belong to the same technical department.",
                        item_ref=tid,
                    )
                    continue
                depth = 0
                cur = pref
                seen = {tid}
                while cur and cur in staged_subs_by_tid and cur not in seen:
                    seen.add(cur)
                    depth += 1
                    cur = staged_subs_by_tid[cur].get("parent_subsystem_ref")
                if depth >= MAX_SUBSYSTEM_DEPTH:
                    add_err(
                        "subsystems",
                        "parent_subsystem_ref",
                        f"Subsystem hierarchy cannot exceed max depth {MAX_SUBSYSTEM_DEPTH}.",
                        item_ref=tid,
                    )

        # --------------------------------------------------------------
        # Step 5: roles (Predefined 7 Permission Groups Only)
        # --------------------------------------------------------------
        roles_step = payload.get("roles") or {}
        for raw_rid in roles_step.get("selected_role_ids") or []:
            rid = _as_int(raw_rid)
            if rid is None or not Role.objects.filter(pk=rid).exists():
                add_err(
                    "roles",
                    "selected_role_ids",
                    f"Selected role id={raw_rid} does not exist.",
                    item_ref=str(raw_rid),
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
                add_err("roles", "name", "Role name is required.", item_ref=tid)
            elif rname.lower() in staged_role_names:
                add_err("roles", "name", f"Duplicate staged role name '{rname}'.", item_ref=tid)
            else:
                staged_role_names.add(rname.lower())

            rscope = (
                rspec.get("scope")
                or (RoleScope.TECHNICAL_PROJECT if is_tech else RoleScope.CLUB)
            ).strip()
            if rscope not in RoleScope.values:
                add_err("roles", "scope", f"Invalid role scope '{rscope}'.", item_ref=tid)

            rtype = (rspec.get("role_type") or MemberRoleType.MEMBER).strip()
            if rtype not in MemberRoleType.values:
                add_err("roles", "role_type", f"Invalid role_type '{rtype}'.", item_ref=tid)

            scope_lvl = (rspec.get("default_scope_level") or RoleScopeLevel.DEPARTMENT).strip()
            if scope_lvl not in RoleScopeLevel.values:
                add_err(
                    "roles",
                    "default_scope_level",
                    f"Invalid default_scope_level '{scope_lvl}'.",
                    item_ref=tid,
                )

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
            else:
                default_gname = ROLE_TYPE_TO_GROUP.get(rtype, "Members")
                pg_obj = predefined_groups_by_name.get(default_gname)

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
                if rspec.get("grants_executive_bureau"):
                    add_err(
                        "roles",
                        "grants_executive_bureau",
                        "Ranking roles cannot grant Executive Bureau membership.",
                        item_ref=tid,
                    )
                if rspec.get("is_leadership"):
                    add_err("roles", "is_leadership", "Ranking roles must have is_leadership=False.", item_ref=tid)
                if rtype != MemberRoleType.MEMBER:
                    add_err(
                        "roles",
                        "role_type",
                        "Ranking roles must use role_type='member' to preserve operational isolation.",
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
            staged_roles_by_tid[tid] = {
                **rspec,
                "temp_id": tid,
                "name": rname,
                "scope": rscope,
                "role_type": rtype,
                "default_scope_level": scope_lvl,
                "resolved_group": pg_obj,
                "can_be_project_manager": can_be_pm,
                "is_project_specific": is_proj_specific,
            }

        # --------------------------------------------------------------
        # Step 6: roster (Existing + Imported + New OTP Invites)
        # --------------------------------------------------------------
        roster_step = payload.get("roster") or {}
        roster_existing_ids: set[int] = set()
        parsed_ex_mids = []
        for raw_mid in roster_step.get("existing_member_ids") or []:
            mid = _as_int(raw_mid)
            if mid is None:
                add_err("roster", "existing_member_ids", f"Invalid member ID '{raw_mid}'.", item_ref=str(raw_mid))
            else:
                parsed_ex_mids.append(mid)

        existing_members_map = {m.id: m for m in Member.objects.filter(id__in=parsed_ex_mids)}
        for mid in parsed_ex_mids:
            m = existing_members_map.get(mid)
            if m is None:
                add_err("roster", "existing_member_ids", f"Member id={mid} does not exist.", item_ref=str(mid))
            elif not m.is_active:
                add_err("roster", "existing_member_ids", f"Member '{m}' is inactive.", item_ref=str(mid))
            else:
                roster_existing_ids.add(mid)

        for raw_ou_id in roster_step.get("import_from_org_unit_ids") or []:
            oid = _as_int(raw_ou_id)
            if oid is None or not OrgUnit.objects.filter(pk=oid, is_active=True).exists():
                add_err(
                    "roster",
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

        for mspec in roster_step.get("new_members") or []:
            if not isinstance(mspec, dict):
                add_err("roster", "new_members", "Each new member must be an object.")
                continue
            tid = (mspec.get("temp_id") or "").strip()
            if not _is_temp_id(tid, "tmp-mem-"):
                add_err(
                    "roster",
                    "temp_id",
                    "New member invite requires temp_id starting with 'tmp-mem-'.",
                    item_ref=tid or None,
                )
                continue
            if tid in staged_members_by_tid:
                add_err("roster", "temp_id", f"Duplicate temp_id '{tid}'.", item_ref=tid)
                continue

            email = (mspec.get("email") or "").strip().lower()
            fname = (mspec.get("first_name") or "").strip()
            lname = (mspec.get("last_name") or "").strip()

            if not email:
                add_err("roster", "email", "Email address is required.", item_ref=tid)
            else:
                try:
                    validate_email(email)
                except DjangoValidationError:
                    add_err("roster", "email", f"Invalid email address '{email}'.", item_ref=tid)
                else:
                    if email in staged_emails:
                        add_err(
                            "roster",
                            "email",
                            f"Duplicate email '{email}' in staged new members.",
                            item_ref=tid,
                        )
                    else:
                        staged_emails[email] = tid
                        candidate_emails.append(email)

            if not fname:
                add_err("roster", "first_name", "first_name is required.", item_ref=tid)
            if not lname:
                add_err("roster", "last_name", "last_name is required.", item_ref=tid)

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
                    "roster",
                    "email",
                    f"Email '{hit['email']}' already belongs to existing member "
                    f"'{hit['first_name']} {hit['last_name']}' (id={hit['member_id']}). "
                    "Switch to existing_member_ids instead.",
                    item_ref=tid,
                )

        # --------------------------------------------------------------
        # Step 7: assignments & Mandatory Project Manager
        # --------------------------------------------------------------
        assign_step = payload.get("assignments") or {}
        org_memberships_spec = assign_step.get("org_memberships") or []
        proj_members_spec = assign_step.get("project_members") or []
        sub_assigns_spec = assign_step.get("subsystem_assignments") or []

        def _resolve_member_ref(raw_ref: Any) -> tuple[int | str | None, str | None]:
            mid = _as_int(raw_ref)
            if mid is not None:
                if mid in roster_existing_ids:
                    return mid, None
                m = Member.objects.filter(pk=mid, is_active=True).first()
                if m is not None:
                    roster_existing_ids.add(mid)
                    return mid, None
                return None, f"Member id={mid} does not exist or is inactive."
            if isinstance(raw_ref, str) and raw_ref in staged_members_by_tid:
                return raw_ref, None
            return None, f"Unknown member reference '{raw_ref}'."

        def _resolve_role_ref(raw_ref: Any) -> tuple[Role | dict | None, str | None]:
            rid = _as_int(raw_ref)
            if rid is not None:
                r = Role.objects.select_related("permission_group").filter(pk=rid).first()
                if r is None:
                    return None, f"Role id={rid} does not exist."
                return r, None
            if isinstance(raw_ref, str) and raw_ref in staged_roles_by_tid:
                return staged_roles_by_tid[raw_ref], None
            return None, f"Unknown role reference '{raw_ref}'."

        def _resolve_org_ref(raw_ref: Any) -> tuple[int | str | None, str | None]:
            oid = _as_int(raw_ref)
            if oid is not None:
                u = OrgUnit.objects.filter(pk=oid, is_active=True).first()
                if u is None:
                    return None, f"Org unit id={oid} does not exist or is inactive."
                return u.id, None
            if isinstance(raw_ref, str) and raw_ref in staged_orgs_by_tid:
                return raw_ref, None
            return None, f"Unknown org unit reference '{raw_ref}'."

        existing_primaries: set[int] = set()
        existing_member_orgs: dict[int, set[int]] = defaultdict(set)
        if roster_existing_ids:
            for mid, oid, is_prim in Membership.objects.filter(
                member_id__in=roster_existing_ids, end_date__isnull=True
            ).values_list("member_id", "org_unit_id", "is_primary"):
                existing_member_orgs[mid].add(oid)
                if is_prim:
                    existing_primaries.add(mid)

        planned_member_orgs: dict[int | str, set[int | str]] = defaultdict(set)
        for mid, oids in existing_member_orgs.items():
            planned_member_orgs[mid].update(oids)

        for idx, oms in enumerate(org_memberships_spec):
            iref = f"org-ms-{idx + 1}"
            if not isinstance(oms, dict):
                add_err("assignments", "org_memberships", "Each org membership must be an object.", item_ref=iref)
                continue
            mref, merr = _resolve_member_ref(oms.get("member_ref"))
            if merr:
                add_err("assignments", "member_ref", merr, item_ref=iref)
            oref, oerr = _resolve_org_ref(oms.get("org_unit_ref"))
            if oerr:
                add_err("assignments", "org_unit_ref", oerr, item_ref=iref)
            elif is_tech and oref not in tech_subtree_refs:
                add_err(
                    "assignments",
                    "org_unit_ref",
                    f"Technical project org membership unit '{oref}' must be inside this project's team subtree.",
                    item_ref=iref,
                )
            robj, rerr = _resolve_role_ref(oms.get("role_ref"))
            if rerr:
                add_err("assignments", "role_ref", rerr, item_ref=iref)
            elif isinstance(robj, Role) and robj.scope == RoleScope.CLUB and robj.role_type == MemberRoleType.ADMIN and not actor_is_club_admin:
                add_err(
                    "assignments",
                    "role_ref",
                    "Only a superuser or Club Board Admin may assign a global Club Admin role.",
                    item_ref=iref,
                )

            mlevel = oms.get("member_level")
            if mlevel is not None and mlevel not in MemberLevel.values:
                add_err("assignments", "member_level", f"Invalid member_level '{mlevel}'.", item_ref=iref)

            if mref is not None and oref is not None:
                planned_member_orgs[mref].add(oref)
                if isinstance(mref, int) and mref in existing_primaries and oms.get("is_primary") is True:
                    add_warn(
                        "assignments",
                        "is_primary",
                        f"Member id={mref} already holds an active primary membership; "
                        "wizard will preserve their existing primary membership (is_primary=False).",
                        item_ref=iref,
                    )

        explicit_pm_rows: list[dict] = []
        for idx, pms in enumerate(proj_members_spec):
            iref = f"proj-mem-{idx + 1}"
            if not isinstance(pms, dict):
                add_err("assignments", "project_members", "Each project member must be an object.", item_ref=iref)
                continue
            mref, merr = _resolve_member_ref(pms.get("member_ref"))
            if merr:
                add_err("assignments", "member_ref", merr, item_ref=iref)

            robj = None
            if pms.get("role_ref") is not None:
                robj, rerr = _resolve_role_ref(pms.get("role_ref"))
                if rerr:
                    add_err("assignments", "role_ref", rerr, item_ref=iref)

            stype = (pms.get("scope_type") or ProjectMemberScope.PROJECT).strip()
            if stype not in ProjectMemberScope.values:
                add_err("assignments", "scope_type", f"Invalid scope_type '{stype}'.", item_ref=iref)

            raw_ou = pms.get("org_unit_ref")
            if raw_ou is not None:
                oref, oerr = _resolve_org_ref(raw_ou)
                if oerr:
                    add_err("assignments", "org_unit_ref", oerr, item_ref=iref)
                elif is_tech and oref not in tech_subtree_refs:
                    add_err(
                        "assignments",
                        "org_unit_ref",
                        f"Scoped org_unit '{raw_ou}' must belong to this project's technical team subtree.",
                        item_ref=iref,
                    )
            elif stype == ProjectMemberScope.DEPARTMENT:
                add_err(
                    "assignments",
                    "org_unit_ref",
                    "org_unit_ref is required when scope_type='department'.",
                    item_ref=iref,
                )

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
                            "assignments",
                            "role_ref",
                            f"Role '{rlabel}' is not eligible to be designated as Project Manager "
                            "(requires can_be_project_manager=True).",
                            item_ref=iref,
                        )

        if len(explicit_pm_rows) > 1:
            add_err(
                "assignments",
                "project_members",
                "At most one project member can be marked is_project_manager=True.",
            )

        raw_pm_ref = assign_step.get("project_manager_ref")
        if raw_pm_ref is None and len(explicit_pm_rows) == 1:
            raw_pm_ref = explicit_pm_rows[0].get("member_ref")

        pm_ref_resolved: int | str | None = None
        pm_label: str = ""
        if raw_pm_ref is None:
            add_err(
                "assignments",
                "project_manager_ref",
                "A designated Project Manager (project_manager_ref) is mandatory to launch a project.",
            )
        else:
            pm_ref_resolved, pm_err = _resolve_member_ref(raw_pm_ref)
            if pm_err:
                add_err("assignments", "project_manager_ref", pm_err)
            elif isinstance(pm_ref_resolved, int):
                pm_m = Member.objects.filter(pk=pm_ref_resolved).first()
                pm_label = (
                    f"{pm_m.first_name} {pm_m.last_name}".strip() or pm_m.email
                    if pm_m
                    else str(pm_ref_resolved)
                )
            elif isinstance(pm_ref_resolved, str):
                mspec = staged_members_by_tid[pm_ref_resolved]
                pm_label = f"{mspec['first_name']} {mspec['last_name']} ({mspec['email']})"

            if len(explicit_pm_rows) == 1:
                row_mref, _ = _resolve_member_ref(explicit_pm_rows[0].get("member_ref"))
                if pm_ref_resolved is not None and row_mref is not None and row_mref != pm_ref_resolved:
                    add_err(
                        "assignments",
                        "project_manager_ref",
                        "project_manager_ref conflicts with the member marked is_project_manager=True in project_members.",
                    )

        if assign_step.get("project_manager_role_ref") is not None:
            pm_robj, pm_rerr = _resolve_role_ref(assign_step.get("project_manager_role_ref"))
            if pm_rerr:
                add_err("assignments", "project_manager_role_ref", pm_rerr)
            elif pm_robj is not None:
                can_pm = (
                    pm_robj.can_be_project_manager
                    if isinstance(pm_robj, Role)
                    else bool(pm_robj.get("can_be_project_manager"))
                )
                if not can_pm:
                    rlabel = pm_robj.name if isinstance(pm_robj, Role) else pm_robj.get("name")
                    add_err(
                        "assignments",
                        "project_manager_role_ref",
                        f"Role '{rlabel}' is not eligible for Project Manager (requires can_be_project_manager=True).",
                    )

        if is_tech:
            seen_sub_pairs: set[tuple[Any, Any]] = set()
            for idx, sa in enumerate(sub_assigns_spec):
                iref = f"sub-assign-{idx + 1}"
                if not isinstance(sa, dict):
                    add_err(
                        "assignments",
                        "subsystem_assignments",
                        "Each subsystem assignment must be an object.",
                        item_ref=iref,
                    )
                    continue
                mref, merr = _resolve_member_ref(sa.get("member_ref"))
                if merr:
                    add_err("assignments", "member_ref", merr, item_ref=iref)
                sref = (sa.get("subsystem_ref") or "").strip()
                if sref not in staged_subs_by_tid:
                    add_err(
                        "assignments",
                        "subsystem_ref",
                        f"Subsystem reference '{sref}' was not found in staged new_subsystems.",
                        item_ref=iref,
                    )
                lvl = (sa.get("member_level") or SubsystemMemberLevel.MAIN).strip()
                if lvl not in SubsystemMemberLevel.values:
                    add_err(
                        "assignments",
                        "member_level",
                        f"Invalid subsystem member_level '{lvl}'. Expected 'main' or 'junior'.",
                        item_ref=iref,
                    )
                if mref is not None and sref in staged_subs_by_tid:
                    if (mref, sref) in seen_sub_pairs:
                        add_err(
                            "assignments",
                            "subsystem_ref",
                            "Duplicate subsystem assignment for the same member and subsystem.",
                            item_ref=iref,
                        )
                    seen_sub_pairs.add((mref, sref))
                    sub_ou_ref = staged_subs_by_tid[sref]["resolved_org_ref"]
                    if sub_ou_ref not in planned_member_orgs.get(mref, set()):
                        add_err(
                            "assignments",
                            "subsystem_ref",
                            f"Member '{mref}' must hold or be assigned an active Membership in the subsystem's "
                            f"department ('{sub_ou_ref}') to be assigned to '{staged_subs_by_tid[sref]['name']}'.",
                            item_ref=iref,
                        )
        elif sub_assigns_spec:
            add_err(
                "assignments",
                "subsystem_assignments",
                "Club projects cannot have technical subsystem assignments.",
            )

        errors_by_step: dict[str, list[dict]] = defaultdict(list)
        for err in errors:
            errors_by_step[err["step_key"]].append(err)

        creation_summary = {
            "workflow_type": workflow,
            "project": {
                "name": proj_name,
                "code": slugify(raw_code) if raw_code else None,
                "key": raw_key,
                "category": category,
                "project_kind": project_kind,
                "parent_project_id": parent_project.id if parent_project else None,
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
        }

    # ------------------------------------------------------------------
    # 4. Single Atomic Commit Engine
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

            validation = cls.validate_draft(actor, draft)
            if not validation["is_valid"]:
                raise WizardValidationFailedError(validation)

            payload = draft.payload or {}
            is_tech = draft.workflow_type == WizardWorkflowType.TECHNICAL
            basics = payload.get("basics") or {}
            org_step = payload.get("org_structure") or {}
            child_depts_step = payload.get("child_departments") or {}
            subs_step = payload.get("subsystems") or {}
            roles_step = payload.get("roles") or {}
            roster_step = payload.get("roster") or {}
            assign_step = payload.get("assignments") or {}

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
            mode = (org_step.get("mode") or "").strip().lower()
            if not mode:
                mode = "existing" if (is_tech and parent_project is not None) else (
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

                default_child_type = (
                    OrgUnitType.FS_DEPARTMENT
                    if owning_org.type == OrgUnitType.FS_TEAM
                    else OrgUnitType.TECHNICAL_DEPARTMENT
                )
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
            for mspec in roster_step.get("new_members") or []:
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
            # C3: Create Project (with mandatory PM + Charter-checked role grant)
            # ----------------------------------------------------------
            proj_members_spec = assign_step.get("project_members") or []
            explicit_pm_rows = [p for p in proj_members_spec if p.get("is_project_manager")]
            raw_pm_ref = assign_step.get("project_manager_ref")
            if raw_pm_ref is None and len(explicit_pm_rows) == 1:
                raw_pm_ref = explicit_pm_rows[0]["member_ref"]
            pm_member = resolve_member(raw_pm_ref)
            affected_member_ids.add(pm_member.id)

            category = basics["category"].strip()
            project_kind = basics.get("project_kind") or Project.infer_project_kind(
                category, parent_project=parent_project
            )
            start_dt, _ = _parse_iso_date(basics.get("start_date"))
            end_dt, _ = _parse_iso_date(basics.get("end_date"))
            raw_code = (basics.get("code") or "").strip()
            raw_key = (basics.get("key") or "").strip().upper()

            proj_data: dict[str, Any] = {
                "name": proj_name,
                "key": raw_key,
                "category": category,
                "project_kind": project_kind,
                "parent_project": parent_project,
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
            if _as_int(basics.get("season_id")) is not None:
                proj_data["season"] = Season.objects.get(pk=_as_int(basics["season_id"]))

            project = ProjectService.create(
                actor,
                proj_data,
                strict_org_ownership=True,
                require_pm_for_launched=True,
                auto_grant_pm_role=True,
            )

            # ----------------------------------------------------------
            # C5: Create Staged Roles (strictly bound to 7 predefined permission groups)
            # ----------------------------------------------------------
            created_role_ids: list[int] = []
            for rspec in roles_step.get("new_roles") or []:
                pg_obj = None
                if rspec.get("permission_group_id") is not None:
                    pg_obj = Group.objects.get(pk=_as_int(rspec["permission_group_id"]))
                elif rspec.get("permission_group_name"):
                    pg_obj = Group.objects.get(name=rspec["permission_group_name"].strip())

                is_proj_specific = bool(rspec.get("is_project_specific", True))
                rdata: dict[str, Any] = {
                    "name": rspec["name"].strip(),
                    "scope": (
                        rspec.get("scope")
                        or (RoleScope.TECHNICAL_PROJECT if is_tech else RoleScope.CLUB)
                    ).strip(),
                    "role_type": (rspec.get("role_type") or MemberRoleType.MEMBER).strip(),
                    "default_scope_level": (
                        rspec.get("default_scope_level") or RoleScopeLevel.DEPARTMENT
                    ).strip(),
                    "permission_group": pg_obj,
                    "is_leadership": bool(rspec.get("is_leadership", False)),
                    "grants_executive_bureau": bool(rspec.get("grants_executive_bureau", False)),
                    "project": project if is_proj_specific else None,
                }
                if "can_be_project_manager" in rspec:
                    rdata["can_be_project_manager"] = bool(rspec["can_be_project_manager"])
                if rspec.get("code"):
                    rdata["code"] = rspec["code"]
                created_role = RoleService.create(actor, rdata)
                role_map[rspec["temp_id"]] = created_role
                created_role_ids.append(created_role.id)

            # ----------------------------------------------------------
            # C6: Create Org Memberships (preserving existing primary + Charter rules!)
            # ----------------------------------------------------------
            created_membership_ids: list[int] = []
            for oms in assign_step.get("org_memberships") or []:
                m_obj = resolve_member(oms["member_ref"])
                u_obj = resolve_org(oms["org_unit_ref"])
                r_obj = resolve_role(oms["role_ref"])
                affected_member_ids.add(m_obj.id)

                if Membership.objects.filter(
                    member=m_obj, org_unit=u_obj, role=r_obj, end_date__isnull=True
                ).exists():
                    continue

                ms_data: dict[str, Any] = {
                    "member": m_obj,
                    "org_unit": u_obj,
                    "role": r_obj,
                }
                if oms.get("member_level") is not None:
                    ms_data["member_level"] = oms["member_level"]
                has_primary = Membership.objects.filter(
                    member=m_obj, is_primary=True, end_date__isnull=True
                ).exists()
                if has_primary:
                    ms_data["is_primary"] = False
                elif oms.get("is_primary") is not None:
                    ms_data["is_primary"] = bool(oms["is_primary"])

                created_ms = MembershipService.create(actor, ms_data)
                created_membership_ids.append(created_ms.id)

                if r_obj.role_type == MemberRoleType.HEAD_OF_DEPARTMENT and u_obj.head_member_id is None:
                    u_obj.head_member = m_obj
                    u_obj.save(update_fields=["head_member", "updated_at"])

            # ----------------------------------------------------------
            # C7 & C8: Clone Blueprint Subsystems & Create New Subsystems
            # ----------------------------------------------------------
            cloned_sub_ids: list[int] = []
            created_sub_ids: list[int] = []
            subsystem_lifecycle_step_ids: dict[str, list[int]] = {}
            if is_tech:
                default_lc_spec = subs_step.get("default_lifecycle_steps")

                for clone_spec in subs_step.get("clones") or []:
                    resolved_mapping: dict[int, int] = {}
                    for k, v in (clone_spec.get("org_unit_mapping") or {}).items():
                        ki = _as_int(k)
                        if ki is not None:
                            resolved_mapping[ki] = resolve_org(v).id
                    cloned, clone_steps = _clone_subsystems_into_project(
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

                ordered_new_subs, _ = _topological_sort_subsystems(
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
                    if _has_project_scoped_lifecycle_steps() and isinstance(effective_lc_spec, dict):
                        for cspec in effective_lc_spec.get("custom_steps") or []:
                            ctid = (cspec.get("temp_id") or "").strip()
                            cname = (cspec.get("name") or "").strip()
                            if ctid and cname:
                                step_obj = LifecycleStep.objects.filter(
                                    project=project, name__iexact=cname
                                ).first()
                                if step_obj is not None:
                                    lc_map[ctid] = step_obj

            created_custom_lc_ids = (
                list(LifecycleStep.objects.filter(project=project).values_list("id", flat=True))
                if _has_project_scoped_lifecycle_steps()
                else []
            )

            # ----------------------------------------------------------
            # C9: ProjectMembers & Subsystem Assignments
            # ----------------------------------------------------------
            project_member_ids: list[int] = []
            synced_pm_row = ProjectMember.objects.filter(
                project=project, member=pm_member, is_project_manager=True, is_active=True
            ).first()

            pm_role_override = (
                resolve_role(assign_step["project_manager_role_ref"])
                if assign_step.get("project_manager_role_ref") is not None
                else None
            )

            pm_row_updated_from_list = False
            for pms in proj_members_spec:
                m_obj = resolve_member(pms["member_ref"])
                affected_member_ids.add(m_obj.id)
                r_obj = resolve_role(pms["role_ref"]) if pms.get("role_ref") is not None else None
                u_obj = resolve_org(pms["org_unit_ref"]) if pms.get("org_unit_ref") is not None else None
                stype = (pms.get("scope_type") or ProjectMemberScope.PROJECT).strip()
                is_pm_flag = bool(pms.get("is_project_manager", False))

                if is_pm_flag and synced_pm_row is not None and m_obj.id == pm_member.id:
                    upd: dict[str, Any] = {
                        "scope_type": stype,
                        "org_unit": u_obj,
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
                ):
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

            subsystem_assignment_ids: list[int] = []
            if is_tech:
                for sa in assign_step.get("subsystem_assignments") or []:
                    m_obj = resolve_member(sa["member_ref"])
                    s_obj = sub_map[sa["subsystem_ref"]]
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
            # C9b: Ranking-Safe Operational Notifications (inside atomic tx!)
            # ----------------------------------------------------------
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

            # ----------------------------------------------------------
            # C10: Final Dual-Lane Group Sync for All Affected Members
            # ----------------------------------------------------------
            if affected_member_ids:
                GroupSyncService.sync_members(affected_member_ids, sync_staff=True)

            # ----------------------------------------------------------
            # C11: Mark Draft Committed & Persist Idempotent Summary
            # ----------------------------------------------------------
            commit_summary = {
                "draft_id": str(draft.id),
                "project_id": project.id,
                "project_code": project.code,
                "project_name": project.name,
                "project_kind": project.project_kind,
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
