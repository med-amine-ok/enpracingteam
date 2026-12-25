"""Work Orders: proposal, approval and lifecycle (specification §3, §7.2)."""

from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.projects.models import Project

from ..models import (
    Action, DeliverableStatus, DeliverableWeightSnapshot, EntityType, FormulaVersion, ProjectDepartment,
    ProposalStatus, WoBudgetRubric, WorkOrder, WorkOrderStatus, WorkOrderStatusHistory,
)
from . import _subsystem_helpers, formulas, notify
from .activity import log, scoring_audit
from .common import now, refuse, require_reason

EDITABLE = (
    "title", "description", "objectives", "justification", "estimated_effort_units", "priority", "coordinator",
    "project", "subsystem",
)
PROPOSAL_FIELDS = EDITABLE + ("season", "department")
# What its author may send for a decision: a draft, or a rejected proposal once corrected.
RESUBMITTABLE = (ProposalStatus.DRAFT, ProposalStatus.REJECTED)


def snapshot(work_order, fields=PROPOSAL_FIELDS):
    values = {}
    for name in fields:
        value = getattr(work_order, name)
        values[name] = value.pk if hasattr(value, "pk") else value
    return values


def next_code(season):
    prefix = f"WO-{season.year}-"
    taken = set(WorkOrder.objects.filter(code__startswith=prefix).values_list("code", flat=True))
    number = len(taken) + 1
    while f"{prefix}{number:03d}" in taken:
        number += 1
    return f"{prefix}{number:03d}"


def set_status(work_order, status, actor, reason=""):
    old = work_order.status
    work_order.status = status
    work_order.save(update_fields=["status", "updated_at"])
    WorkOrderStatusHistory.objects.create(
        work_order=work_order, from_status=old, to_status=status, changed_by=actor, reason=reason or ""
    )
    log(EntityType.WORK_ORDER, work_order.pk, Action.STATUS_CHANGED, actor,
        old={"status": old}, new={"status": status}, reason=reason, work_order=work_order)


def _validate_department_for_project(actor, department, project):
    """SEC-H05: Prevent a foreign Department Head from hijacking another team's project via join_project()."""
    if project is None:
        return
    from apps.members.access import is_club_system_admin

    if is_club_system_admin(actor):
        return
    if ProjectDepartment.objects.filter(project_id=project.pk, org_unit_id=department.pk).exists():
        return
    if project.departments.filter(pk=department.pk).exists():
        return
    if project.org_unit_id is not None and department.pk in set(project.org_unit.descendant_ids()):
        return
    raise ValidationError(
        {"department": [f"Department '{department.name}' does not participate in project '{project.name}'."]}
    )


def join_project(work_order):
    """A department with work in a project takes part in it (§6.3): in the project's own list too, which the
    project's page shows and edits."""
    if work_order.project_id:
        Project.objects.get(pk=work_order.project_id).departments.add(work_order.department_id)
        ProjectDepartment.objects.get_or_create(project_id=work_order.project_id, org_unit_id=work_order.department_id)


@transaction.atomic
def create(actor, data):
    """A Head creates an official Work Order; it stays a draft while its Deliverables are prepared (§3.1 A)."""
    data = dict(data)
    department = data["department"]
    project = data.get("project")
    _validate_department_for_project(actor, department, project)
    project_id = project.pk if project is not None else None
    sub, effective_project_id = _subsystem_helpers.validate_subsystem_for_department(
        department, project_id, data.get("subsystem")
    )
    data["subsystem"] = sub
    if project is None and effective_project_id is not None:
        data["project_id"] = effective_project_id
        data.pop("project", None)
    work_order = WorkOrder(created_by=actor, **data)
    work_order.code = next_code(work_order.season)
    work_order.save()
    WorkOrderStatusHistory.objects.create(work_order=work_order, to_status=work_order.status, changed_by=actor)
    log(EntityType.WORK_ORDER, work_order.pk, Action.CREATED, actor, new=snapshot(work_order), work_order=work_order)
    join_project(work_order)
    if work_order.coordinator_id and work_order.coordinator_id != actor.pk:
        notify.work_order_event("wo_assigned", work_order, [work_order.coordinator], actor)
    return work_order


@transaction.atomic
def propose(actor, data, *, submit=True):
    """A member proposes a Work Order (§3.1 B). Not official work until a Head approves it."""
    data = {key: value for key, value in data.items() if key != "budget_tier"}
    department = data["department"]
    project = data.get("project")
    project_id = project.pk if project is not None else None
    if data.get("subsystem") is None:
        inferred = _subsystem_helpers.resolve_mandatory_subsystem_for_member(
            actor.pk, department, project_id, context_label="Work order proposal"
        )
        if inferred is not None:
            data["subsystem"] = inferred
    sub, effective_project_id = _subsystem_helpers.validate_subsystem_for_department(
        department, project_id, data.get("subsystem")
    )
    data["subsystem"] = sub
    if project is None and effective_project_id is not None:
        data["project_id"] = effective_project_id
        data.pop("project", None)
    work_order = WorkOrder(created_by=actor, proposed_by=actor, **data)
    work_order.proposal_status = ProposalStatus.PENDING_REVIEW if submit else ProposalStatus.DRAFT
    if submit:
        work_order.proposal_submitted_at = now()
    work_order.save()
    work_order.proposal_original = snapshot(work_order)
    work_order.save(update_fields=["proposal_original"])
    log(EntityType.WORK_ORDER, work_order.pk, Action.PROPOSED, actor, new=work_order.proposal_original,
        work_order=work_order)
    if submit:
        notify.work_order_event("wo_proposed", work_order, notify.deciders(work_order.department, actor), actor)
    return work_order


@transaction.atomic
def submit_proposal(actor, work_order):
    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    if work_order.proposed_by_id != actor.pk or work_order.proposal_status not in RESUBMITTABLE:
        refuse("Only its author submits a draft or rejected proposal.")
    work_order.proposal_status = ProposalStatus.PENDING_REVIEW
    work_order.proposal_submitted_at = now()
    work_order.proposal_original = snapshot(work_order)
    # The earlier decision stays in the activity log.
    work_order.proposal_decided_at = None
    work_order.proposal_decided_by = None
    work_order.proposal_note = ""
    work_order.save(update_fields=[
        "proposal_status", "proposal_submitted_at", "proposal_original", "proposal_decided_at", "proposal_decided_by",
        "proposal_note", "updated_at",
    ])
    log(EntityType.WORK_ORDER, work_order.pk, Action.PROPOSED, actor, new=work_order.proposal_original,
        work_order=work_order)
    notify.work_order_event("wo_proposed", work_order, notify.deciders(work_order.department, actor), actor)
    return work_order


@transaction.atomic
def update(actor, work_order, data, *, reason=""):
    """Edit details. Per D-4, once active the point budget is hard-locked (superuser emergency override with reason only)."""
    work_order = WorkOrder.objects.select_for_update(of=("self",)).select_related("department").get(pk=work_order.pk)
    if work_order.status in (WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED):
        refuse("A completed or cancelled Work Order no longer changes.")
    if work_order.proposal_status == ProposalStatus.CANCELLED:
        refuse("A cancelled proposal no longer changes.")
    if work_order.proposal_status == ProposalStatus.REJECTED and work_order.proposed_by_id != actor.pk:
        refuse("Only its author corrects a rejected proposal.")
    data = dict(data)
    if "subsystem" in data or "project" in data:
        target_project = data["project"] if "project" in data else work_order.project
        target_project_id = target_project.pk if target_project is not None else None
        target_subsystem = data["subsystem"] if "subsystem" in data else work_order.subsystem
        sub, effective_project_id = _subsystem_helpers.validate_subsystem_for_department(
            work_order.department, target_project_id, target_subsystem
        )
        if "subsystem" in data:
            data["subsystem"] = sub
        if target_project is None and effective_project_id is not None:
            data["project_id"] = effective_project_id
            data.pop("project", None)
    old = snapshot(work_order, tuple(k for k in data if hasattr(work_order, k)))
    old_budget = work_order.budget_tier
    old_coordinator_id = work_order.coordinator_id
    for name, value in data.items():
        setattr(work_order, name, value)
    if "budget_tier" in data and work_order.budget_tier != old_budget:
        if not work_order.is_official:
            refuse("The budget is set once the proposal is approved.", "budget_tier")
        if work_order.is_locked:
            if not getattr(actor, "is_superuser", False):
                refuse(
                    "The point budget is locked once the Work Order is active (superuser emergency override required).",
                    "budget_tier",
                )
            reason = require_reason(reason, "An emergency budget override on an active Work Order requires a reason.")
        log(EntityType.WORK_ORDER, work_order.pk, Action.BUDGET_CHANGED, actor,
            old={"budget_tier": old_budget}, new={"budget_tier": work_order.budget_tier}, reason=reason,
            work_order=work_order)
        if work_order.is_locked:
            refresh_snapshot(work_order, actor)
    work_order.save()
    changed_keys = tuple(k for k in old if hasattr(work_order, k))
    changed = {key: value for key, value in snapshot(work_order, changed_keys).items() if old.get(key) != value}
    changed.pop("budget_tier", None)
    if changed:
        log(EntityType.WORK_ORDER, work_order.pk, Action.UPDATED, actor,
            old={key: old[key] for key in changed}, new=changed, reason=reason, work_order=work_order)
    join_project(work_order)
    if (
        work_order.coordinator_id
        and work_order.coordinator_id != old_coordinator_id
        and work_order.coordinator_id != actor.pk
    ):
        notify.work_order_event("wo_assigned", work_order, [work_order.coordinator], actor)
    return work_order


def decide_guard(actor, work_order):
    if work_order.proposal_status != ProposalStatus.PENDING_REVIEW:
        refuse("This proposal is not awaiting a decision.")
    if work_order.proposed_by_id == actor.pk:
        raise PermissionDenied("Nobody decides on their own proposal.")


@transaction.atomic
def approve(actor, work_order, note="", *, told=()):
    """Approve: the proposal, as edited by the Head, becomes an official Work Order (draft) (§3.1).
    `told`: those who hear of it another way."""
    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    decide_guard(actor, work_order)
    work_order.proposal_status = ProposalStatus.APPROVED
    work_order.proposal_decided_at = now()
    work_order.proposal_decided_by = actor
    work_order.proposal_note = note or ""
    work_order.code = next_code(work_order.season)
    work_order.save()
    WorkOrderStatusHistory.objects.create(work_order=work_order, to_status=work_order.status, changed_by=actor,
                                          reason="proposal approved")
    log(EntityType.WORK_ORDER, work_order.pk, Action.APPROVED, actor, old=work_order.proposal_original,
        new=snapshot(work_order), reason=note, work_order=work_order)
    join_project(work_order)
    notify.work_order_event("wo_proposal_approved", work_order, notify.without([work_order.proposed_by], told), actor)
    return work_order


@transaction.atomic
def reject(actor, work_order, note):
    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    decide_guard(actor, work_order)
    note = require_reason(note, "Explain the rejection.")
    work_order.proposal_status = ProposalStatus.REJECTED
    work_order.proposal_decided_at = now()
    work_order.proposal_decided_by = actor
    work_order.proposal_note = note
    work_order.save()
    log(EntityType.WORK_ORDER, work_order.pk, Action.REJECTED, actor, reason=note, work_order=work_order)
    notify.work_order_event("wo_proposal_rejected", work_order, [work_order.proposed_by], actor, reason=note)
    return work_order


def active_deliverables(work_order):
    return [
        deliverable for deliverable in work_order.deliverables.select_for_update().order_by("pk")
        if deliverable.is_active
    ]


def credit_plan_problems(work_order, deliverables):
    """Why the Work Order cannot be active for scoring yet (§3.1, §7.3): budget, Deliverables, dates, 100 %."""
    problems = []
    if work_order.budget_tier is None:
        problems.append("Set the point budget (1 to 5).")
    if not deliverables:
        problems.append("Add at least one Deliverable.")
    for deliverable in deliverables:
        if deliverable.start_date is None or deliverable.original_deadline is None:
            problems.append(f"{deliverable.code or deliverable.title}: set its start date and deadline.")
    total = sum((deliverable.weight for deliverable in deliverables), Decimal("0"))
    if deliverables and total != formulas.HUNDRED:
        problems.append(f"The Deliverable weights total {total.normalize():f} %, not 100 %.")
    return problems


@transaction.atomic
def to_planning(actor, work_order):
    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    if work_order.status != WorkOrderStatus.DRAFT or not work_order.is_official:
        refuse("Only an official draft goes to planning.")
    set_status(work_order, WorkOrderStatus.PLANNING, actor)
    return work_order


def refresh_snapshot(work_order, actor):
    """Records the credit plan in force (activation, or an audited change of an active plan)."""
    for deliverable in work_order.deliverables.all():
        if not deliverable.is_active:
            DeliverableWeightSnapshot.objects.filter(work_order=work_order, deliverable=deliverable).delete()
            continue
        DeliverableWeightSnapshot.objects.update_or_create(
            work_order=work_order, deliverable=deliverable,
            defaults={
                "budget_tier": work_order.budget_tier, "weight": deliverable.weight, "snapshotted_by": actor,
                "allocated_points": formulas.allocated_points(work_order.budget_tier, deliverable.weight),
            },
        )


@transaction.atomic
def activate(actor, work_order, *, told=()):
    """Planning → active once the credit plan is valid; the budget and the weights freeze (§7.2). Its complete
    Deliverables become ready, so that their members can start; one with something missing stays a draft.
    `told`: those who hear of it another way (assigned in the same step)."""
    from . import deliverables as deliverable_service

    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    if work_order.status not in (WorkOrderStatus.DRAFT, WorkOrderStatus.PLANNING) or not work_order.is_official:
        refuse("Only an official Work Order in draft or planning is activated.")
    active = active_deliverables(work_order)
    problems = credit_plan_problems(work_order, active)
    if problems:
        refuse(" ".join(problems))
    set_status(work_order, WorkOrderStatus.ACTIVE, actor)
    refresh_snapshot(work_order, actor)
    for deliverable in active:
        if deliverable.status == DeliverableStatus.DRAFT and not deliverable_service.missing_for_ready(deliverable):
            deliverable_service.set_status(actor, deliverable, DeliverableStatus.READY, "Work Order activated")
    _subsystem_helpers.auto_activate_subsystems(
        [work_order.subsystem_id, *(item.subsystem_id for item in active)],
        actor=actor,
        work_order=work_order,
        reason=f"Work order {work_order.code or work_order.pk} activated",
    )
    notify.work_order_event("wo_activated", work_order, notify.without(notify.work_order_members(work_order), told), actor)
    return work_order


@transaction.atomic
def complete(actor, work_order, reason=""):
    """Explicitly complete an active/in-progress Work Order once all active official Deliverables are validated."""
    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    if work_order.status == WorkOrderStatus.COMPLETED:
        return work_order
    if work_order.status not in (WorkOrderStatus.ACTIVE, WorkOrderStatus.IN_PROGRESS) or not work_order.is_official:
        refuse("Only an active or in-progress official Work Order can be completed.")
    active = active_deliverables(work_order)
    if not active:
        refuse("A Work Order needs at least one validated Deliverable before completion.")
    unvalidated = [item.code or item.title for item in active if item.status != DeliverableStatus.VALIDATED]
    if unvalidated:
        refuse("All active Deliverables must be validated before completing this Work Order: " + ", ".join(unvalidated) + ".")
    set_status(work_order, WorkOrderStatus.COMPLETED, actor, reason or "explicitly completed")
    notify.work_order_event("wo_completed", work_order, notify.heads_of(work_order.department), actor)
    return work_order


def follow_deliverables(work_order, actor=None, *, told=()):
    """In progress once a Deliverable starts; completed once every active Deliverable is validated (§17.2,
    plan decision: validated or cancelled, at least one validated). `told`: those who hear of the validation."""
    work_order.refresh_from_db()
    if work_order.status in (WorkOrderStatus.CANCELLED, WorkOrderStatus.DRAFT, WorkOrderStatus.PLANNING):
        return
    active = [deliverable for deliverable in work_order.deliverables.all() if deliverable.is_active]
    if active and all(deliverable.status == DeliverableStatus.VALIDATED for deliverable in active):
        if work_order.status != WorkOrderStatus.COMPLETED:
            set_status(work_order, WorkOrderStatus.COMPLETED, actor, "every Deliverable validated")
            notify.work_order_event("wo_completed", work_order,
                                    notify.without(notify.heads_of(work_order.department), told), actor)
        return
    started = any(deliverable.status != DeliverableStatus.READY and deliverable.status != DeliverableStatus.DRAFT
                  for deliverable in active)
    if work_order.status == WorkOrderStatus.COMPLETED:
        set_status(work_order, WorkOrderStatus.IN_PROGRESS, actor, "a Deliverable was reopened")
    elif work_order.status == WorkOrderStatus.ACTIVE and started:
        set_status(work_order, WorkOrderStatus.IN_PROGRESS, actor)


@transaction.atomic
def cancel(actor, work_order, reason):
    """Cancels the Work Order and its Deliverables not validated yet (their weights are not redistributed:
    the whole package stops). A validated Deliverable keeps its result."""
    from . import deliverables as deliverable_service

    work_order = WorkOrder.objects.select_for_update().get(pk=work_order.pk)
    if work_order.status in (WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED):
        refuse("This Work Order is already completed or cancelled.")
    if not work_order.is_official:
        refuse("A proposal is rejected, not cancelled.")
    reason = require_reason(reason, "Give the reason for the cancellation.")
    recipients = notify.work_order_members(work_order)
    for deliverable in work_order.deliverables.select_for_update():
        if deliverable.is_active and deliverable.status != DeliverableStatus.VALIDATED:
            deliverable_service.close(actor, deliverable, reason, share_weight=False, told=recipients)
    set_status(work_order, WorkOrderStatus.CANCELLED, actor, reason)
    notify.work_order_event("wo_cancelled", work_order, recipients, actor)
    return work_order


def current_formula():
    formula = FormulaVersion.objects.filter(is_current=True).first()
    if formula is None:
        refuse("No scoring formula is configured yet: run the seed_task_management command.")
    return formula


@transaction.atomic
def set_rubric(actor, work_order, ratings):
    """The Head's four ratings; the system suggests the budget, the Head confirms it (§7.1). Stored with the
    confidential scoring data."""
    formula = current_formula()
    score = formulas.budget_score(
        ratings["effort"], ratings["complexity"], ratings["uncertainty"], ratings["responsibility"], formula
    )
    tier = formulas.suggested_tier(score)
    rubric, _ = WoBudgetRubric.objects.update_or_create(
        work_order=work_order,
        defaults={
            "effort_rating": ratings["effort"], "complexity_rating": ratings["complexity"],
            "uncertainty_rating": ratings["uncertainty"], "responsibility_rating": ratings["responsibility"],
            "budget_score": score, "suggested_tier": tier, "entered_by": actor,
        },
    )
    scoring_audit("budget_rubric_set", "work_order", work_order.pk, actor, new={**ratings, "score": score,
                                                                              "suggested_tier": tier})
    return rubric
