"""
Shared subsystem & lifecycle-step validation and auto-activation helpers for `apps.task_management`.

Enforces:
  - Subsystems and lifecycle steps can only be linked to technical departments (`technical_department`).
  - Subsystem `org_unit` must match `WorkOrder.department` and `project` must match `WorkOrder.project`
    (auto-deriving `WorkOrder.project` when omitted).
  - `LifecycleStep` must belong to the linked subsystem's or project's lifecycle.
  - Mandatory selection rule: in technical departments, if a member belongs to >= 2 active incomplete
    subsystems and no explicit subsystem was provided, raise a 400 ValidationError listing choices;
    if == 1, auto-default to that subsystem; if == 0, keep optional (`None`).
  - Auto-activation: transitions `planned -> active` on linked subsystems (and parent containers)
    when a Work Order activates, a Deliverable starts, or a member is assigned.
"""
from __future__ import annotations

from collections.abc import Iterable

from rest_framework.exceptions import ValidationError

from apps.members.models import OrgUnit, OrgUnitType
from apps.projects.models import Project
from apps.subsystems.models import LifecycleStep, Subsystem
from apps.subsystems.services import LifecycleService, MemberSubsystemService, SubsystemService


def resolve_fk_id(value) -> int | None:
    if value is None:
        return None
    return value.pk if hasattr(value, "pk") else int(value)


def validate_subsystem_for_department(
    department: OrgUnit,
    project_id: int | None,
    subsystem_or_id,
) -> tuple[Subsystem | None, int | None]:
    """
    Validate optional `subsystem_or_id` against `department` and `project_id`.
    Returns `(subsystem_or_None, effective_project_id)`.
    """
    subsystem_id = resolve_fk_id(subsystem_or_id)
    if subsystem_id is None:
        return None, project_id

    if department.type != OrgUnitType.TECHNICAL_DEPARTMENT:
        raise ValidationError({"subsystem": ["Subsystems can only be linked to technical departments."]})

    sub = Subsystem.objects.select_related("project", "org_unit").filter(pk=subsystem_id).first()
    if sub is None:
        raise ValidationError({"subsystem": ["Target subsystem does not exist."]})

    if sub.org_unit_id != department.id:
        raise ValidationError({"subsystem": ["Subsystem does not belong to this work order's department."]})

    if project_id is not None and sub.project_id != project_id:
        raise ValidationError({"subsystem": ["Subsystem does not belong to this work order's project."]})

    effective_project_id = project_id if project_id is not None else sub.project_id
    return sub, effective_project_id


def validate_lifecycle_step_for_deliverable(
    department: OrgUnit,
    project: Project | None,
    subsystem: Subsystem | None,
    step_or_id,
) -> LifecycleStep | None:
    """Validate optional `step_or_id` against technical department and subsystem/project lifecycle."""
    step_id = resolve_fk_id(step_or_id)
    if step_id is None:
        return None

    if department.type != OrgUnitType.TECHNICAL_DEPARTMENT:
        raise ValidationError(
            {"lifecycle_step": ["Lifecycle steps can only be linked to technical department deliverables."]}
        )

    step = LifecycleStep.objects.filter(pk=step_id).first()
    if step is None:
        raise ValidationError({"lifecycle_step": ["Target lifecycle step does not exist."]})

    if subsystem is not None:
        if not LifecycleService.step_applies_to_subsystem(step, subsystem):
            raise ValidationError(
                {
                    "lifecycle_step": [
                        f"Lifecycle step '{step.name}' is not part of subsystem '{subsystem.name}'s lifecycle."
                    ]
                }
            )
        return step

    if project is not None and not LifecycleService.step_applies_to_project(step, project):
        raise ValidationError(
            {"lifecycle_step": [f"Lifecycle step '{step.name}' does not apply to project '{project.name}'."]}
        )
    return step


def resolve_mandatory_subsystem_for_member(
    member_id: int,
    department: OrgUnit,
    project_id: int | None,
    *,
    context_label: str,
) -> Subsystem | None:
    """
    Enforce mandatory subsystem selection in technical departments when no explicit subsystem was given:
      - >= 2 active incomplete subsystems in this department (and project if set) -> 400 listing choices
      - == 1 active incomplete subsystem -> auto-default to that subsystem
      - == 0 active incomplete subsystems -> None (optional)
    """
    if department.type != OrgUnitType.TECHNICAL_DEPARTMENT:
        return None

    assignments = MemberSubsystemService.get_active_incomplete_subsystems(member_id)
    seen: set[int] = set()
    candidates: list[Subsystem] = []
    for row in assignments:
        sub = row.subsystem
        if sub.org_unit_id != department.id:
            continue
        if project_id is not None and sub.project_id != project_id:
            continue
        if sub.pk not in seen:
            seen.add(sub.pk)
            candidates.append(sub)

    if len(candidates) >= 2:
        choices = ", ".join(f"{c.name} (id={c.id})" for c in candidates)
        raise ValidationError(
            {
                "subsystem": [
                    f"{context_label} requires an explicit subsystem because the member "
                    f"works on multiple active incomplete subsystems: {choices}."
                ]
            }
        )
    if len(candidates) == 1:
        return candidates[0]
    return None


def auto_activate_subsystems(
    subsystem_ids: Iterable[int | None],
    *,
    actor=None,
    work_order=None,
    reason: str = "",
) -> list[Subsystem]:
    """Transition linked `planned` subsystems (and parent containers) to `active` safely."""
    ids = [sid for sid in subsystem_ids if sid is not None]
    if not ids:
        return []
    return SubsystemService.auto_activate_if_planned(
        ids,
        actor=actor,
        work_order=work_order,
        reason=reason,
    )
