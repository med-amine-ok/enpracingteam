"""Who is told about what in the work module (plan §5.1). One notification kind, `work_event`, whose
`data.event` names the event; the screens and the e-mails (apps/communication/work_emails.py) write the sentence.
Never anything about points or scoring (guide §2.1): only titles, codes, dates and decisions.

One message per person for each action: when an action has several effects (a small job is created and started, a
Deliverable is validated and its blockers close), `told` names those who already hear of it.
The deadlines are apart: apps/communication/alerts.py, once a day."""

from apps.communication.models import NotificationKind
from apps.communication.notify import club_admins, excerpt, notify, unit_leaders
from apps.members.models import Member

from ..access import Access
from ..models import Assignment

# What asks somebody to act, or stops their work, is e-mailed too; the rest is read in the ERP.
EMAILED_EVENTS = frozenset({
    "wo_assigned", "wo_proposed", "wo_proposal_rejected",
    "deliverable_assigned", "deliverable_proposed", "deliverable_proposal_rejected",
    "deliverable_submitted", "deliverable_revision_requested",
    "blocker_reported", "blocker_assigned",
})


def heads_of(department):
    """The leaders of the department, else of the nearest unit above it (as for the tasks)."""
    return unit_leaders(department)


def deciders(department, *excluded):
    """Who decides on this department's work, never one of `excluded` (its author, its contributors): the
    department's leaders, else those above who may decide here, else the club admins."""
    out = {member.pk for member in excluded if member is not None}
    unit = department
    while unit is not None:
        people = [
            member for member in unit_leaders(unit)
            if member.pk not in out and (unit == department or Access(member).heads(department.pk))
        ]
        if people:
            return people
        unit = unit.parent
    return [member for member in club_admins() if member.pk not in out]


def project_manager_of(work_order):
    """The manager of its project, else of the Program this Part belongs to."""
    project = work_order.project
    if project is None:
        return None
    return project.project_manager or (project.parent_project and project.parent_project.project_manager)


def reviewers(deliverable, actor):
    """Who may review it, the project manager too: a contributor never does (§4.4)."""
    contributors = Member.objects.filter(
        pk__in=Assignment.objects.filter(deliverable=deliverable, is_contributor=True).values("member_id")
    )
    heads = deciders(deliverable.work_order.department, actor, *contributors)
    return [*heads, *without([project_manager_of(deliverable.work_order)], contributors)]


def assignees(deliverable):
    return list(Member.objects.filter(work_assignments__deliverable=deliverable, work_assignments__is_active=True))


def work_order_members(work_order):
    return list(
        Member.objects.filter(
            work_assignments__deliverable__work_order=work_order, work_assignments__is_active=True
        ).distinct()
    )


def without(people, told):
    told = {member.pk for member in told}
    return [member for member in people if member is not None and member.pk not in told]


def send(event, recipients, *, actor, target, **data):
    notify(NotificationKind.WORK_EVENT, recipients, target=target, actor=actor, data={"event": event, **data},
           email=event in EMAILED_EVENTS)


def context_of(work_order):
    """Where the work belongs, for the e-mails: its project, else its department."""
    place = {"project": work_order.project.name} if work_order.project_id else {"department": work_order.department.name}
    return {"work_order_id": work_order.pk, "work_order": work_order.title, **place}


def about_work_order(work_order):
    return {"title": work_order.title, "code": work_order.code or "", **context_of(work_order)}


def about_deliverable(deliverable):
    due = deliverable.effective_deadline or deliverable.original_deadline
    return {
        "title": deliverable.title, "code": deliverable.code or "", "deliverable_id": deliverable.pk,
        **context_of(deliverable.work_order), **({"due_date": due.isoformat()} if due else {}),
    }


def reason_of(reason):
    """What somebody wrote, shortened: absent when they wrote nothing."""
    return {"excerpt": excerpt(reason)} if (reason or "").strip() else {}


def work_order_event(event, work_order, recipients, actor, *, reason="", **data):
    send(event, recipients, actor=actor, target=("work_order", work_order.pk), **about_work_order(work_order),
         **reason_of(reason), **data)


def deliverable_event(event, deliverable, recipients, actor, *, reason="", **data):
    send(event, recipients, actor=actor, target=("deliverable", deliverable.pk), **about_deliverable(deliverable),
         **reason_of(reason), **data)


def people_blocked(blocker):
    """Whose work it stops: those assigned to its Deliverable, else to its Work Order."""
    return assignees(blocker.deliverable) if blocker.deliverable_id else work_order_members(blocker.work_order)


def blocker_event(event, blocker, recipients, actor, *, reason=""):
    target = blocker.deliverable or blocker.work_order
    work_order = blocker.deliverable.work_order if blocker.deliverable_id else blocker.work_order
    send(event, recipients, actor=actor, target=("blocker", blocker.pk), title=target.title, code=target.code or "",
         blocker_id=blocker.pk, severity=blocker.severity, **context_of(work_order), **reason_of(reason))
