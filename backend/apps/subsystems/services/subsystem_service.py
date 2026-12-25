"""
SubsystemService — manages Technical Subsystems (full CRUD, manual status transitions,
automatic planned -> active activation, hierarchy cycle/depth invariants, safe delete checks,
blueprint cloning, and progress / tree computation).

Domain invariants:
  - Only technical departments (`technical_department`) can own subsystems.
  - Only technical projects (`project_type='technical'`, either `program` or `part`, NOT `club`)
    can own subsystems.
  - Parent subsystem must share the same `project` and `org_unit`, with full ancestor-walk
    cycle detection and max depth <= 3.
  - Manual status changes are allowed between ANY two distinct statuses in
    `{planned, active, blocked, complete}` by authorized Subsystem Managers or the Project Manager.
  - Automatic activation (`auto_activate_if_planned`) strictly transitions `planned -> active`
    (plus any `planned` parent container), NEVER silently overwriting `blocked` or `complete`.
  - Safe delete checks all PROTECT reverse FKs and raises a clear ValidationError instead
    of an unhandled ProtectedError.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _

from apps.members.models import (
    Member,
    Membership,
    OrgUnit,
    OrgUnitType,
)
from apps.projects.models import Project, ProjectType
from apps.subsystems.models import (
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
    SubsystemStatusHistory,
    SubsystemStatusSource,
    SubsystemStepProgress,
)
from apps.subsystems.permissions import (
    can_edit_subsystem_status,
    can_manage_subsystem_dept,
    is_club_system_admin,
    is_technical_team_admin_for_org,
)
from apps.subsystems.services.lifecycle_service import LifecycleService

MAX_SUBSYSTEM_DEPTH = 3  # 0 (root) -> 1 (child) -> 2 (grandchild)


def _ancestor_depth(parent: Subsystem) -> int:
    """Return 0-indexed depth of `parent` (root = 0), walking upward safely."""
    depth = 0
    seen = {parent.id}
    cur = parent
    while cur.parent_subsystem_id is not None:
        if cur.parent_subsystem_id in seen:
            raise ValidationError("Circular subsystem hierarchy detected.")
        seen.add(cur.parent_subsystem_id)
        cur = Subsystem.objects.only("id", "parent_subsystem_id").get(pk=cur.parent_subsystem_id)
        depth += 1
        if depth > MAX_SUBSYSTEM_DEPTH + 2:
            raise ValidationError("Subsystem hierarchy exceeds maximum allowed depth.")
    return depth


def _subtree_height(subsystem_id: int) -> int:
    """Return maximum height below `subsystem_id` (leaf = 0)."""
    children = list(
        Subsystem.objects.filter(parent_subsystem_id=subsystem_id).values_list("id", flat=True)
    )
    if not children:
        return 0
    return 1 + max(_subtree_height(cid) for cid in children)


class SubsystemService:
    """Service layer for Subsystem CRUD, lifecycle status, blueprint cloning, and hierarchy rollups."""

    @staticmethod
    def _check_name_is_free(name: str, project_id: int, org_unit_id: int, *, exclude_id: int | None = None) -> None:
        """A name is used once per department of a project; another project may use it (Wiring EV, Wiring IC)."""
        if (
            Subsystem.objects.filter(project_id=project_id, org_unit_id=org_unit_id, name__iexact=name)
            .exclude(pk=exclude_id)
            .exists()
        ):
            message = _("This project already has a subsystem named “%(name)s” in this department.") % {"name": name}
            raise ValidationError({"name": [message]})

    @staticmethod
    @transaction.atomic
    def create(actor: Member, data: dict, *, bypass_dept_permission: bool = False) -> Subsystem:
        name = (data.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": ["Subsystem name is required."]})

        project_id = data.get("project_id") or (data["project"].id if data.get("project") else None)
        org_unit_id = data.get("org_unit_id") or (data["org_unit"].id if data.get("org_unit") else None)
        if not project_id:
            raise ValidationError({"project_id": ["project_id is required."]})
        if not org_unit_id:
            raise ValidationError({"org_unit_id": ["org_unit_id is required."]})

        try:
            project = Project.objects.select_related("org_unit").get(pk=project_id)
        except Project.DoesNotExist as exc:
            raise ValidationError({"project_id": ["Target project does not exist."]}) from exc

        try:
            org_unit = OrgUnit.objects.get(pk=org_unit_id)
        except OrgUnit.DoesNotExist as exc:
            raise ValidationError({"org_unit_id": ["Target org unit does not exist."]}) from exc

        if not org_unit.is_active:
            raise ValidationError({"org_unit_id": ["Target org unit is not active."]})
        if org_unit.type != OrgUnitType.TECHNICAL_DEPARTMENT:
            raise ValidationError(
                {
                    "org_unit_id": [
                        "Subsystems can only belong to technical departments "
                        "(technical_department)."
                    ]
                }
            )
        if project.project_type != ProjectType.TECHNICAL:
            raise ValidationError(
                {
                    "project_id": [
                        f"Subsystems cannot belong to a '{project.project_type}' project; "
                        "only technical projects (program or part) are allowed."
                    ]
                }
            )
        if org_unit.id not in set(project.org_unit.descendant_ids()):
            raise ValidationError(
                {
                    "org_unit_id": [
                        "Subsystem department must belong to the project's owning technical team subtree."
                    ]
                }
            )

        if not bypass_dept_permission and not can_manage_subsystem_dept(actor, org_unit.id):
            raise PermissionDenied(
                "You must be a Technical Team admin or the head of this technical department."
            )

        SubsystemService._check_name_is_free(name, project.id, org_unit.id)

        raw_code = (data.get("code") or "").strip() or None
        if raw_code and Subsystem.objects.filter(code=raw_code).exists():
            raise ValidationError({"code": [f"Subsystem code '{raw_code}' is already in use."]})

        init_status = data.get("status") or SubsystemStatus.PLANNED
        if init_status not in SubsystemStatus.values:
            raise ValidationError(
                {
                    "status": [
                        f"Invalid status '{init_status}'. Must be one of: {', '.join(SubsystemStatus.values)}."
                    ]
                }
            )

        parent = None
        parent_id = data.get("parent_subsystem_id") or (
            data["parent_subsystem"].id if data.get("parent_subsystem") else None
        )
        if parent_id is not None:
            try:
                parent = Subsystem.objects.get(pk=parent_id)
            except Subsystem.DoesNotExist as exc:
                raise ValidationError({"parent_subsystem_id": ["Parent subsystem does not exist."]}) from exc
            if parent.project_id != project.id:
                raise ValidationError(
                    {"parent_subsystem_id": ["Parent subsystem must belong to the same project."]}
                )
            if parent.org_unit_id != org_unit.id:
                raise ValidationError(
                    {"parent_subsystem_id": ["Parent subsystem must belong to the same technical department."]}
                )
            if _ancestor_depth(parent) + 1 >= MAX_SUBSYSTEM_DEPTH:
                raise ValidationError(
                    {"parent_subsystem_id": [f"Subsystem hierarchy cannot exceed depth {MAX_SUBSYSTEM_DEPTH}."]}
                )

        try:
            sub = Subsystem.objects.create(
                code=raw_code,
                name=name,
                description=(data.get("description") or "").strip(),
                project=project,
                org_unit=org_unit,
                parent_subsystem=parent,
                status=init_status,
            )
        except IntegrityError as exc:
            raise ValidationError("Could not create subsystem due to constraint violation.") from exc

        SubsystemStatusHistory.objects.create(
            subsystem=sub,
            from_status="",
            to_status=sub.status,
            source=SubsystemStatusSource.MANUAL,
            changed_by=actor,
            reason="Subsystem created",
        )

        # Initialize this subsystem's own lifecycle steps (defaults to all 7 standard steps
        # unless `lifecycle_steps` was explicitly supplied by the caller).
        LifecycleService.initialize_steps_for_subsystem(
            sub, lifecycle_spec=data.get("lifecycle_steps")
        )

        return sub

    @staticmethod
    @transaction.atomic
    def update(actor: Member, subsystem_id: int, data: dict) -> Subsystem:
        sub = Subsystem.objects.select_for_update().select_related("project", "org_unit").get(
            pk=subsystem_id
        )
        if not can_manage_subsystem_dept(actor, sub.org_unit_id):
            raise PermissionDenied(
                "You must be a Technical Team admin or the head of this technical department."
            )
        if "status" in data:
            raise ValidationError(
                {"status": ["Status cannot be edited via SubsystemService.update; use change_status()."]}
            )

        update_fields = ["updated_at"]

        if "name" in data:
            new_name = (data["name"] or "").strip()
            if not new_name:
                raise ValidationError({"name": ["Subsystem name cannot be blank."]})
            if new_name != sub.name:
                SubsystemService._check_name_is_free(
                    new_name, sub.project_id, data.get("org_unit_id") or sub.org_unit_id, exclude_id=sub.id
                )
                sub.name = new_name
                update_fields.append("name")

        if "description" in data:
            new_desc = (data["description"] or "").strip()
            if new_desc != sub.description:
                sub.description = new_desc
                update_fields.append("description")

        if "code" in data:
            new_code = (data["code"] or "").strip() or None
            if new_code != sub.code:
                if new_code and Subsystem.objects.filter(code=new_code).exclude(pk=sub.pk).exists():
                    raise ValidationError({"code": [f"Subsystem code '{new_code}' is already in use."]})
                sub.code = new_code
                update_fields.append("code")

        # Moving org_unit_id is restricted to Club/Technical Team Admins of BOTH source & target subtrees
        if "org_unit_id" in data and data["org_unit_id"] != sub.org_unit_id:
            try:
                new_unit = OrgUnit.objects.get(pk=data["org_unit_id"])
            except OrgUnit.DoesNotExist as exc:
                raise ValidationError({"org_unit_id": ["Target org unit does not exist."]}) from exc
            if not (
                is_technical_team_admin_for_org(actor, sub.org_unit_id)
                and is_technical_team_admin_for_org(actor, new_unit.id)
            ):
                raise PermissionDenied(
                    "Only Technical Team administrators for this team can move a subsystem to another department."
                )
            if not new_unit.is_active or new_unit.type != OrgUnitType.TECHNICAL_DEPARTMENT:
                raise ValidationError(
                    {
                        "org_unit_id": [
                            "Subsystems can only belong to active technical departments "
                            "(technical_department)."
                        ]
                    }
                )
            if new_unit.id not in set(sub.project.org_unit.descendant_ids()):
                raise ValidationError(
                    {
                        "org_unit_id": [
                            "Target department must belong to the subsystem project's owning technical team subtree."
                        ]
                    }
                )
            if sub.children.exists():
                raise ValidationError(
                    {"org_unit_id": ["Cannot move a subsystem that has child subsystems to another department."]}
                )
            if MemberSubsystem.objects.filter(subsystem=sub, end_date__isnull=True).exists():
                raise ValidationError(
                    {
                        "org_unit_id": [
                            "Cannot move a subsystem with active engineer assignments; unassign or transition them first."
                        ]
                    }
                )
            if sub.parent_subsystem_id is not None and "parent_subsystem_id" not in data:
                raise ValidationError(
                    {
                        "org_unit_id": [
                            "Clear or update parent_subsystem_id when moving a subsystem to another department."
                        ]
                    }
                )
            sub.org_unit = new_unit
            update_fields.append("org_unit")

        if "parent_subsystem_id" in data:
            new_parent_id = data["parent_subsystem_id"]
            if new_parent_id != sub.parent_subsystem_id:
                if new_parent_id is None:
                    sub.parent_subsystem = None
                    update_fields.append("parent_subsystem")
                else:
                    if new_parent_id == sub.id:
                        raise ValidationError(
                            {"parent_subsystem_id": ["A subsystem cannot be its own parent."]}
                        )
                    try:
                        new_parent = Subsystem.objects.get(pk=new_parent_id)
                    except Subsystem.DoesNotExist as exc:
                        raise ValidationError(
                            {"parent_subsystem_id": ["Parent subsystem does not exist."]}
                        ) from exc
                    if new_parent.project_id != sub.project_id:
                        raise ValidationError(
                            {"parent_subsystem_id": ["Parent subsystem must belong to the same project."]}
                        )
                    if new_parent.org_unit_id != sub.org_unit_id:
                        raise ValidationError(
                            {
                                "parent_subsystem_id": [
                                    "Parent subsystem must belong to the same technical department."
                                ]
                            }
                        )

                    # Full ancestor-walk cycle detection
                    cursor = new_parent
                    visited = {sub.id}
                    parent_depth = 0
                    while cursor is not None:
                        if cursor.id in visited:
                            raise ValidationError(
                                {"parent_subsystem_id": ["Circular subsystem hierarchy detected."]}
                            )
                        visited.add(cursor.id)
                        if cursor.parent_subsystem_id is None:
                            break
                        cursor = Subsystem.objects.only("id", "parent_subsystem_id").get(
                            pk=cursor.parent_subsystem_id
                        )
                        parent_depth += 1

                    height = _subtree_height(sub.id)
                    if parent_depth + 1 + height >= MAX_SUBSYSTEM_DEPTH:
                        raise ValidationError(
                            {
                                "parent_subsystem_id": [
                                    f"Subsystem hierarchy cannot exceed depth {MAX_SUBSYSTEM_DEPTH}."
                                ]
                            }
                        )
                    sub.parent_subsystem = new_parent
                    update_fields.append("parent_subsystem")

        if len(update_fields) > 1:
            sub.save(update_fields=update_fields)
        return sub

    @staticmethod
    @transaction.atomic
    def change_status(
        actor: Member,
        subsystem_id: int,
        new_status: str,
        reason: str = "",
        *,
        allow_noop: bool = False,
    ) -> Subsystem:
        """
        Manual status transition allowed between ANY two distinct statuses in
        {planned, active, blocked, complete}. Always records SubsystemStatusHistory.
        """
        sub = Subsystem.objects.select_for_update().select_related("project", "org_unit").get(
            pk=subsystem_id
        )
        if not can_edit_subsystem_status(actor, sub):
            raise PermissionDenied(
                "You must be a Technical Team admin, the head of this department, or the project manager."
            )
        if new_status not in SubsystemStatus.values:
            raise ValidationError(
                {
                    "status": [
                        f"Invalid status '{new_status}'. Must be one of: {', '.join(SubsystemStatus.values)}."
                    ]
                }
            )
        if new_status == sub.status:
            if allow_noop:
                return sub
            raise ValidationError({"status": [f"Subsystem is already in '{new_status}' status."]})

        old_status = sub.status
        sub.status = new_status
        sub.save(update_fields=["status", "updated_at"])

        SubsystemStatusHistory.objects.create(
            subsystem=sub,
            from_status=old_status,
            to_status=new_status,
            source=SubsystemStatusSource.MANUAL,
            changed_by=actor,
            reason=(reason or "").strip(),
        )
        return sub

    @staticmethod
    @transaction.atomic
    def auto_activate_if_planned(
        subsystem_ids: Iterable[int | None],
        actor: Member | None = None,
        work_order=None,
        source: str = SubsystemStatusSource.WORK_ORDER,
        reason: str = "",
    ) -> list[Subsystem]:
        """
        Transition ONLY `planned -> active` for the given subsystems and any `planned`
        parent container subsystems above them.
        NEVER overwrites `active`, `blocked`, or `complete`.
        """
        seed_ids = {sid for sid in subsystem_ids if sid is not None}
        if not seed_ids:
            return []

        all_candidate_ids = set(seed_ids)
        frontier = set(seed_ids)
        while frontier:
            parent_ids = {
                pid
                for pid in Subsystem.objects.filter(id__in=frontier)
                .exclude(parent_subsystem_id__isnull=True)
                .values_list("parent_subsystem_id", flat=True)
                if pid not in all_candidate_ids
            }
            all_candidate_ids |= parent_ids
            frontier = parent_ids

        # Lock rows in deterministic ID order to prevent deadlocks
        locked = list(
            Subsystem.objects.select_for_update()
            .filter(id__in=all_candidate_ids)
            .order_by("id")
        )

        activated: list[Subsystem] = []
        default_reason = (reason or "").strip()
        if not default_reason and work_order is not None:
            default_reason = f"Auto-activated by Work Order #{work_order.id} ({work_order.status})"

        for sub in locked:
            if sub.status != SubsystemStatus.PLANNED:
                continue
            sub.status = SubsystemStatus.ACTIVE
            sub.save(update_fields=["status", "updated_at"])
            SubsystemStatusHistory.objects.create(
                subsystem=sub,
                from_status=SubsystemStatus.PLANNED,
                to_status=SubsystemStatus.ACTIVE,
                source=source,
                changed_by=actor,
                reason=default_reason,
            )
            activated.append(sub)

        return activated

    @staticmethod
    @transaction.atomic
    def delete(actor: Member, subsystem_id: int) -> None:
        """
        Safe delete: checks all PROTECT reverse FKs and raises a clear ValidationError
        listing blocking references instead of letting ProtectedError cause HTTP 500.
        """
        sub = Subsystem.objects.select_for_update().get(pk=subsystem_id)
        if not can_manage_subsystem_dept(actor, sub.org_unit_id):
            raise PermissionDenied(
                "You must be a Technical Team admin or the head of this technical department."
            )

        blockers: list[str] = []
        checks = (
            ("children", "child subsystem(s)"),
            ("documents", "document(s)"),
            ("parts", "purchasing part(s)"),
            ("purchase_requests", "purchase request(s)"),
            ("telemetry_sessions", "telemetry session(s)"),
            ("tasks", "task(s)"),
            ("bom_entries", "BOM entr(y/ies)"),
            ("work_orders", "work order(s)"),
            ("deliverables", "deliverable(s)"),
        )
        for attr, label in checks:
            if hasattr(sub, attr):
                cnt = getattr(sub, attr).count()
                if cnt:
                    blockers.append(f"{cnt} {label}")

        if blockers:
            raise ValidationError(
                f"Cannot delete subsystem '{sub.name}' because it is referenced by: "
                + ", ".join(blockers)
                + "."
            )

        sub.delete()

    # ------------------------------------------------------------------
    # Blueprint Cloning (Independent Per-Project Subsystem Copies)
    # ------------------------------------------------------------------

    @staticmethod
    def _unique_clone_code(base_code: str | None, target_project: Project, name: str) -> str | None:
        if not base_code:
            return None
        prefix = slugify(target_project.code or f"p{target_project.id}")[:30]
        raw_base = slugify(f"{prefix}-{base_code}")[:90] or slugify(f"{prefix}-{name}")[:90]
        if not raw_base:
            return None
        candidate = raw_base
        idx = 2
        while Subsystem.objects.filter(code=candidate).exists():
            candidate = f"{raw_base[:85]}-{idx}"
            idx += 1
        return candidate

    @staticmethod
    @transaction.atomic
    def clone_from_project(
        actor: Member,
        source_project_id: int,
        target_project_id: int,
        *,
        source_subsystem_ids: list[int] | None = None,
        org_unit_mapping: dict[int, int] | None = None,
        include_members: bool = False,
        code_prefix: str | None = None,
        lifecycle_steps: dict | list | None = None,
        bypass_dept_permission: bool = False,
    ) -> list[Subsystem]:
        cloned_list, _cloned_by_src = SubsystemService.clone_from_project_with_map(
            actor=actor,
            source_project_id=source_project_id,
            target_project_id=target_project_id,
            source_subsystem_ids=source_subsystem_ids,
            org_unit_mapping=org_unit_mapping,
            include_members=include_members,
            code_prefix=code_prefix,
            lifecycle_steps=lifecycle_steps,
            bypass_dept_permission=bypass_dept_permission,
        )
        return cloned_list

    @staticmethod
    @transaction.atomic
    def clone_from_project_with_map(
        actor: Member,
        source_project_id: int,
        target_project_id: int,
        *,
        source_subsystem_ids: list[int] | None = None,
        org_unit_mapping: dict[int, int] | None = None,
        include_members: bool = False,
        code_prefix: str | None = None,
        lifecycle_steps: dict | list | None = None,
        bypass_dept_permission: bool = False,
    ) -> tuple[list[Subsystem], dict[int, Subsystem]]:
        """
        Clone selected (or all) subsystems from `source_project` into brand-new
        independent `Subsystem` rows on `target_project`:
          - Preserves parent/child hierarchy (topologically sorted, max depth <= 3).
          - Maps departments via `org_unit_mapping` (strictly validating target subtree).
          - Initializes fresh `planned` status, `SubsystemStatusHistory`, and
            `SubsystemStepProgress` from the optional `lifecycle_steps` override or by
            cloning each source subsystem's own configured lifecycle steps (cloning any
            source-project custom steps onto `target_project`).
          - Optionally copies active `MemberSubsystem` rows for engineers who hold an
            active `Membership` in the mapped target department.
        """
        if source_project_id == target_project_id:
            raise ValidationError(
                {"target_project_id": ["target_project_id must differ from source_project_id."]}
            )

        try:
            source_project = Project.objects.select_related("org_unit").get(pk=source_project_id)
        except Project.DoesNotExist as exc:
            raise ValidationError({"source_project_id": ["Source project does not exist."]}) from exc

        try:
            target_project = Project.objects.select_related("org_unit").get(pk=target_project_id)
        except Project.DoesNotExist as exc:
            raise ValidationError({"target_project_id": ["Target project does not exist."]}) from exc

        if target_project.project_type != ProjectType.TECHNICAL:
            raise ValidationError(
                {
                    "target_project_id": [
                        "Blueprint subsystems can only be cloned into a technical project (program or part)."
                    ]
                }
            )

        if not bypass_dept_permission and not (
            is_club_system_admin(actor)
            or is_technical_team_admin_for_org(actor, target_project.org_unit_id)
        ):
            raise PermissionDenied(
                "You must be a Club/System Admin or Technical Team Admin for the target project to clone blueprints."
            )

        src_qs = Subsystem.objects.filter(project=source_project).select_related("org_unit").order_by("id")
        if source_subsystem_ids is not None:
            requested_ids = {int(sid) for sid in source_subsystem_ids}
            src_qs = src_qs.filter(id__in=requested_ids)
        source_subs = list(src_qs)
        if not source_subs:
            raise ValidationError(
                {"source_subsystem_ids": ["No matching source subsystems found to clone."]}
            )

        mapping = {int(k): int(v) for k, v in (org_unit_mapping or {}).items()}
        allowed_target_ids = set(target_project.org_unit.descendant_ids())
        target_org_ids = {mapping.get(s.org_unit_id, s.org_unit_id) for s in source_subs}
        target_orgs = {
            u.id: u for u in OrgUnit.objects.filter(id__in=target_org_ids, is_active=True)
        }

        for s in source_subs:
            t_oid = mapping.get(s.org_unit_id, s.org_unit_id)
            t_org = target_orgs.get(t_oid)
            if t_org is None:
                raise ValidationError(
                    {
                        "org_unit_mapping": [
                            f"Target org unit id={t_oid} (mapped from '{s.org_unit.name}') does not exist or is inactive."
                        ]
                    }
                )
            if t_org.type != OrgUnitType.TECHNICAL_DEPARTMENT or t_org.id not in allowed_target_ids:
                raise ValidationError(
                    {
                        "org_unit_mapping": [
                            f"Target department '{t_org.name}' must be an active technical department "
                            f"inside '{target_project.org_unit.name}'."
                        ]
                    }
                )

        # Topological sort: parents before children among the selected set
        selected_by_id = {s.id: s for s in source_subs}
        ordered_sources: list[Subsystem] = []
        placed: set[int] = set()

        def _visit(s: Subsystem, stack: set[int]) -> None:
            if s.id in placed or s.id in stack:
                return
            stack.add(s.id)
            if s.parent_subsystem_id in selected_by_id:
                _visit(selected_by_id[s.parent_subsystem_id], stack)
            stack.discard(s.id)
            placed.add(s.id)
            ordered_sources.append(s)

        for s in source_subs:
            _visit(s, set())

        src_steps_by_sub: dict[int, list[SubsystemStepProgress]] = (
            LifecycleService.applicable_steps_by_subsystems(list(selected_by_id.keys()))
            if lifecycle_steps is None
            else {}
        )
        default_template_steps = (
            LifecycleService.default_template_steps() if lifecycle_steps is None else []
        )

        src_members_by_sub: dict[int, list[MemberSubsystem]] = defaultdict(list)
        active_members_by_org: dict[int, set[int]] = defaultdict(set)
        if include_members:
            for ms in MemberSubsystem.objects.filter(
                subsystem_id__in=selected_by_id.keys(), end_date__isnull=True
            ).select_related("member"):
                if ms.member.is_active:
                    src_members_by_sub[ms.subsystem_id].append(ms)
            for oid, mid in Membership.objects.filter(
                org_unit_id__in=target_org_ids, end_date__isnull=True
            ).values_list("org_unit_id", "member_id"):
                active_members_by_org[oid].add(mid)

        cloned_by_src_id: dict[int, Subsystem] = {}
        cloned_list: list[Subsystem] = []
        progress_rows: list[SubsystemStepProgress] = []
        history_rows: list[SubsystemStatusHistory] = []
        member_rows: list[MemberSubsystem] = []
        today = timezone.localdate()

        for src in ordered_sources:
            t_org_id = mapping.get(src.org_unit_id, src.org_unit_id)
            cloned_parent = (
                cloned_by_src_id.get(src.parent_subsystem_id)
                if src.parent_subsystem_id in cloned_by_src_id
                else None
            )
            if cloned_parent is not None and cloned_parent.org_unit_id != t_org_id:
                cloned_parent = None

            base_code = f"{code_prefix}-{src.code}" if (code_prefix and src.code) else src.code
            new_code = SubsystemService._unique_clone_code(base_code, target_project, src.name)

            cloned = Subsystem.objects.create(
                code=new_code,
                name=src.name,
                description=src.description,
                project=target_project,
                org_unit_id=t_org_id,
                parent_subsystem=cloned_parent,
                status=SubsystemStatus.PLANNED,
            )
            cloned_by_src_id[src.id] = cloned
            cloned_list.append(cloned)

            history_rows.append(
                SubsystemStatusHistory(
                    subsystem=cloned,
                    from_status="",
                    to_status=SubsystemStatus.PLANNED,
                    source=SubsystemStatusSource.MANUAL,
                    changed_by=actor,
                    reason=f"Cloned from {source_project.name} ({src.name})",
                )
            )
            if lifecycle_steps is not None:
                LifecycleService.initialize_steps_for_subsystem(
                    cloned, lifecycle_spec=lifecycle_steps
                )
            else:
                src_rows = src_steps_by_sub.get(src.id, [])
                if src_rows:
                    for idx, src_row in enumerate(src_rows, start=1):
                        step_obj = src_row.lifecycle_step
                        if step_obj.project_id is not None and step_obj.project_id != target_project.id:
                            step_obj = LifecycleService._get_or_create_project_custom_step(
                                target_project,
                                name=step_obj.name,
                                step_order=src_row.step_order,
                                is_validation_step=step_obj.is_validation_step,
                            )
                        progress_rows.append(
                            SubsystemStepProgress(
                                subsystem=cloned,
                                lifecycle_step=step_obj,
                                step_order=idx,
                                is_validation_step_override=src_row.is_validation_step_override,
                            )
                        )
                else:
                    for idx, step_obj in enumerate(default_template_steps, start=1):
                        progress_rows.append(
                            SubsystemStepProgress(
                                subsystem=cloned,
                                lifecycle_step=step_obj,
                                step_order=idx,
                            )
                        )

            if include_members:
                eligible_mids = active_members_by_org.get(t_org_id, set())
                for src_ms in src_members_by_sub.get(src.id, ()):
                    if src_ms.member_id in eligible_mids:
                        member_rows.append(
                            MemberSubsystem(
                                subsystem=cloned,
                                member_id=src_ms.member_id,
                                member_level=src_ms.member_level,
                                start_date=today,
                                note=f"Cloned from {source_project.name}",
                            )
                        )

        if history_rows:
            SubsystemStatusHistory.objects.bulk_create(history_rows)
        if progress_rows:
            SubsystemStepProgress.objects.bulk_create(progress_rows)
        if member_rows:
            MemberSubsystem.objects.bulk_create(member_rows)

        return cloned_list, cloned_by_src_id

    # ------------------------------------------------------------------
    # Progress Rollups & Hierarchy Tree
    # ------------------------------------------------------------------

    @staticmethod
    def compute_progress_map(
        subsystems: list[Subsystem],
        *,
        preloaded_applicable_by_project: dict[int, set[int]] | None = None,
    ) -> dict[int, dict]:
        """
        Compute `{subsystem_id: {completed_steps, total_steps, progress_pct}}` for all
        `subsystems` (including recursive bottom-up average rollup for parent containers).
        Reads directly from each subsystem's own `SubsystemStepProgress` rows in 2 SQL queries.
        """
        if not subsystems:
            return {}

        by_id = {s.id: s for s in subsystems}
        project_ids = {s.project_id for s in subsystems}

        all_subs = list(
            Subsystem.objects.filter(project_id__in=project_ids).only("id", "parent_subsystem_id")
        )
        all_by_id = {s.id: s for s in all_subs}
        children_by_parent: dict[int, list[int]] = defaultdict(list)
        for s in all_subs:
            if s.parent_subsystem_id is not None:
                children_by_parent[s.parent_subsystem_id].append(s.id)

        total_by_sub: dict[int, int] = defaultdict(int)
        completed_by_sub: dict[int, int] = defaultdict(int)
        for sid, is_complete in SubsystemStepProgress.objects.filter(
            subsystem_id__in=all_by_id.keys(),
        ).values_list("subsystem_id", "is_complete"):
            total_by_sub[sid] += 1
            if is_complete:
                completed_by_sub[sid] += 1

        memo: dict[int, dict] = {}

        def _compute(sid: int, visiting: set[int]) -> dict:
            if sid in memo:
                return memo[sid]
            child_ids = [cid for cid in children_by_parent.get(sid, []) if cid not in visiting]
            if child_ids:
                visiting.add(sid)
                child_results = [_compute(cid, visiting) for cid in child_ids]
                visiting.discard(sid)
                total_steps = sum(r["total_steps"] for r in child_results)
                completed_steps = sum(r["completed_steps"] for r in child_results)
                avg_pct = round(
                    sum(r["progress_pct"] for r in child_results) / len(child_results), 2
                )
                memo[sid] = {
                    "completed_steps": completed_steps,
                    "total_steps": total_steps,
                    "progress_pct": avg_pct,
                }
                return memo[sid]

            total = total_by_sub.get(sid, 0)
            completed = completed_by_sub.get(sid, 0)
            pct = round((completed / total) * 100.0, 2) if total > 0 else 0.0
            memo[sid] = {
                "completed_steps": completed,
                "total_steps": total,
                "progress_pct": pct,
            }
            return memo[sid]

        for sid in by_id:
            if sid in all_by_id:
                _compute(sid, set())

        return {sid: memo[sid] for sid in by_id if sid in memo}

    @staticmethod
    def compute_progress_map_for_ids(subsystem_ids: Iterable[int]) -> dict[int, dict]:
        ids = {sid for sid in subsystem_ids if sid is not None}
        if not ids:
            return {}
        subs = list(Subsystem.objects.filter(id__in=ids).select_related("project"))
        return SubsystemService.compute_progress_map(subs)

    @staticmethod
    def build_tree(
        project_id: int | None = None,
        project_ids: Iterable[int] | None = None,
        org_unit_id: int | None = None,
    ) -> list[dict]:
        """Return nested subsystem hierarchy nodes with rolled-up progress and member counts."""
        qs = (
            Subsystem.objects.select_related("project", "org_unit")
            .prefetch_related("member_assignments__member")
            .order_by("project_id", "org_unit_id", "id")
        )
        if project_id is not None:
            qs = qs.filter(project_id=project_id)
        if project_ids is not None:
            qs = qs.filter(project_id__in=list(project_ids))
        if org_unit_id is not None:
            qs = qs.filter(org_unit_id=org_unit_id)

        subs = list(qs)
        if not subs:
            return []

        progress_map = SubsystemService.compute_progress_map(subs)
        by_id = {s.id: s for s in subs}
        nodes: dict[int, dict] = {}
        roots: list[dict] = []

        for s in subs:
            prog = progress_map.get(
                s.id, {"completed_steps": 0, "total_steps": 0, "progress_pct": 0.0}
            )
            active_members = [a for a in s.member_assignments.all() if a.end_date is None]
            nodes[s.id] = {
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
                "completed_steps": prog["completed_steps"],
                "total_steps": prog["total_steps"],
                "progress_pct": prog["progress_pct"],
                "active_members_count": len(active_members),
                "children": [],
            }

        for s in subs:
            node = nodes[s.id]
            if s.parent_subsystem_id is not None and s.parent_subsystem_id in by_id:
                nodes[s.parent_subsystem_id]["children"].append(node)
            else:
                roots.append(node)

        return roots
