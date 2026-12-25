"""
The Team Manager's dashboard (decision D-014, knowledge base: PROJECTS/ERP/team_dashboard_design.md):
the members' status, the indicators with their colours, the early warnings and the departments. The work is the
official deliverables of the work orders (apps/task_management/services/figures.py); none of it is confidential.

`unit_ids`: the units of a department's view (a leader's); None: the whole team.
"""

from collections import defaultdict
from datetime import timedelta
from statistics import median

from django.db.models import Max
from django.utils import timezone

from apps.meetings.models import Attendance, ExcuseStatus, MeetingStatus
from apps.meetings.scores import STATUS_VALUES
from apps.members.models import Member, MemberStatus, Membership, OrgUnit, OrgUnitType
from apps.purchasing.models import PurchaseRequest
from apps.task_management.models import (
    ActivityLog, Assignment, AssignmentRole, Blocker, BlockerStatus, DeliverableStatus, Priority, Review, ReviewDecision,
)
from apps.task_management.services import figures
from apps.task_management.services.progress import official_work_orders
from apps.tasks.models import TaskComment, TaskEvent

INACTIVE_DAYS = 14  # without activity: inactive
AT_RISK_DAYS = 7  # without activity: at risk
AT_RISK_OVERDUE = 2  # overdue deliverables: at risk
PERIOD_DAYS = 30  # the attendance and completion rates, the deliverables validated
DEADLINE_CLOSE_DAYS = 3
CONCENTRATION_DELIVERABLES = 3  # high-priority deliverables led by one person
WORKLOAD_FACTOR = 1.5  # open deliverables above the team's median...
WORKLOAD_MIN_DELIVERABLES = 4  # ...and above this
DEPARTMENT_TYPES = (OrgUnitType.TECHNICAL_DEPARTMENT, OrgUnitType.CLUB_DEPARTMENT)

# The colours: for a count or a share, (green up to, orange up to); for a rate in %, (green from, orange
# from). One place to change them.
THRESHOLDS = {
    "inactive_share": (0, 0.25),
    "overdue_deliverables": (0, 3),
    "blocked_deliverables": (0, 2),
    "without_objectives_share": (0.10, 0.25),
    "unresolved_blockers": (0, 3),
    "attendance_rate": (80, 60),
    "completion_rate": (80, 60),
}
GRAVITY = {"neutral": 0, "green": 0, "orange": 1, "red": 2}
KIND_ORDER = [
    "critical_blocked", "department_overdue_critical", "member_inactive", "member_overdue", "member_at_risk",
    "knowledge_concentration", "workload", "deadline_close",
]


def at_most(value, key):
    """Lower is better (a count, a share)."""
    if value is None:
        return "neutral"
    green, orange = THRESHOLDS[key]
    return "green" if value <= green else "orange" if value <= orange else "red"


def at_least(value, key):
    """Higher is better (a rate in %)."""
    if value is None:
        return "neutral"
    green, orange = THRESHOLDS[key]
    return "green" if value >= green else "orange" if value >= orange else "red"


def worst(statuses):
    coloured = [status for status in statuses if status != "neutral"]
    return max(coloured, key=GRAVITY.__getitem__) if coloured else "neutral"


def summary(member):
    return {"id": member.pk, "first_name": member.first_name, "last_name": member.last_name}


# --- What is in the scope ---


def members_in(unit_ids=None):
    """The active members (an active account, a membership in progress, alumni excepted)."""
    active = Membership.objects.filter(end_date__isnull=True)
    if unit_ids is not None:
        active = active.filter(org_unit_id__in=unit_ids)
    return (
        Member.objects.filter(is_active=True, pk__in=active.values("member_id"))
        .exclude(status=MemberStatus.ALUMNI)
        .order_by("first_name", "last_name", "pk")
    )


def deliverables_in(unit_ids=None):
    """The official deliverables of these departments' work orders."""
    deliverables = figures.official_deliverables()
    if unit_ids is not None:
        deliverables = deliverables.filter(work_order__department_id__in=unit_ids)
    return deliverables


def blockers_in(unit_ids=None):
    """The blockers of the official work orders and of their deliverables."""
    work_orders = official_work_orders()
    if unit_ids is not None:
        work_orders = work_orders.filter(department_id__in=unit_ids)
    return Blocker.objects.filter(work_order__in=work_orders)


def open_blockers_in(unit_ids=None):
    return blockers_in(unit_ids).filter(status=BlockerStatus.OPEN)


def high_priority(deliverables):
    """Not finished, in a work order of high priority."""
    return figures.not_done(deliverables).filter(work_order__priority=Priority.HIGH)


def validated_between(deliverables, start, end=None):
    """Validated, by a review made in [start, end)."""
    reviews = Review.objects.filter(decision=ReviewDecision.VALIDATED, reviewed_at__gte=start)
    if end is not None:
        reviews = reviews.filter(reviewed_at__lt=end)
    return deliverables.filter(
        status=DeliverableStatus.VALIDATED, pk__in=reviews.values("submission__deliverable_id")
    )


def attendance_rate(member_ids, start, end):
    """The presence of these members at the mandatory, confirmed sessions starting in [start, end), as
    the presence score counts it (Ranking System §4); None when there was none."""
    rows = (
        Attendance.objects.filter(
            member_id__in=member_ids, meeting__is_mandatory=True, meeting__status=MeetingStatus.PLANNED,
            meeting__attendance_confirmed_at__isnull=False, meeting__starts_at__gte=start,
            meeting__starts_at__lt=end, status__in=list(STATUS_VALUES),
        )
        .exclude(excuse_status=ExcuseStatus.ACCEPTED)
        .select_related("meeting")
    )
    total = earned = 0.0
    for row in rows:
        total += row.meeting.weight
        earned += row.meeting.weight * STATUS_VALUES[row.status]
    return round(earned / total * 100, 1) if total else None


def completion_rate(deliverables, today):
    """The share of the deliverables due in the last 30 days that are validated; None when none was due."""
    due = deliverables.filter(deadline__gt=today - timedelta(days=PERIOD_DAYS), deadline__lte=today)
    count = due.count()
    return round(due.filter(status=DeliverableStatus.VALIDATED).count() / count * 100, 1) if count else None


# --- Members ---


def last_activities(member_ids):
    """Each member's latest action: on the work orders, on a task, a check-in, a purchase request."""
    found = {}
    sources = [
        (ActivityLog.objects.filter(actor_id__in=member_ids), "actor_id", "occurred_at"),
        (TaskEvent.objects.filter(actor_id__in=member_ids), "actor_id", "created_at"),
        (TaskComment.objects.filter(author_id__in=member_ids), "author_id", "created_at"),
        (Attendance.objects.filter(member_id__in=member_ids, checked_in_at__isnull=False), "member_id",
         "checked_in_at"),
        (PurchaseRequest.objects.filter(requested_by_id__in=member_ids), "requested_by_id", "created_at"),
    ]
    for rows, key, moment in sources:
        for row in rows.values(key).annotate(last=Max(moment)):
            current = found.get(row[key])
            if current is None or row["last"] > current:
                found[row[key]] = row["last"]
    return found


def member_statuses(now, unit_ids=None):
    """Each member: inactive (no activity for 14 days), at risk (for 7 days, or 2 overdue deliverables or more) or
    active, with their open work. A member who arrived less than 14 days ago is never inactive."""
    today = timezone.localdate(now)
    members = list(members_in(unit_ids))
    ids = [member.pk for member in members]
    activity = last_activities(ids)
    late = set(figures.overdue(figures.official_deliverables(), today).values_list("pk", flat=True))
    work = defaultdict(lambda: {"open_deliverables": 0, "overdue": 0, "priority_led": 0})
    rows = Assignment.objects.filter(
        member_id__in=ids, is_active=True, deliverable__in=figures.not_done(figures.official_deliverables())
    )
    for row in rows.select_related("deliverable__work_order"):
        mine = work[row.member_id]
        mine["open_deliverables"] += 1
        mine["overdue"] += row.deliverable_id in late
        mine["priority_led"] += (
            row.role == AssignmentRole.LEAD and row.deliverable.work_order.priority == Priority.HIGH
        )
    units = defaultdict(list)
    for member_id, name in (
        Membership.objects.filter(member_id__in=ids, end_date__isnull=True)
        .order_by("org_unit__name").values_list("member_id", "org_unit__name")
    ):
        if name not in units[member_id]:
            units[member_id].append(name)

    result = []
    for member in members:
        last = activity.get(member.pk)
        idle = (now - last) if last else None
        new = member.join_date is not None and (today - member.join_date).days < INACTIVE_DAYS
        load = work[member.pk]
        if not new and (idle is None or idle >= timedelta(days=INACTIVE_DAYS)):
            status = "inactive"
        elif load["overdue"] >= AT_RISK_OVERDUE or (idle is not None and idle >= timedelta(days=AT_RISK_DAYS)):
            status = "at_risk"
        else:
            status = "active"
        result.append({
            "member": member, "status": status, "last_activity": last, "units": units[member.pk],
            "idle_days": idle.days if idle else None, **load,
        })
    return result


# --- Indicators, warnings, departments ---


def without_goals(member_ids, today):
    """The members without a goal in progress this season (decision D-019)."""
    from apps.discipline.models import season_of
    from apps.engagement.models import Objective, ObjectiveStatus

    with_goal = set(Objective.objects.filter(
        member_id__in=member_ids, season=season_of(today), status=ObjectiveStatus.IN_PROGRESS
    ).values_list("member_id", flat=True))
    return [member_id for member_id in member_ids if member_id not in with_goal]


def indicators(now, unit_ids, statuses):
    today = timezone.localdate(now)
    deliverables = deliverables_in(unit_ids)
    members = len(statuses)
    flagged = sum(1 for row in statuses if row["status"] != "active")
    without = len(without_goals([row["member"].pk for row in statuses], today))
    share = lambda count: count / members if members else None  # noqa: E731
    attendance = attendance_rate([row["member"].pk for row in statuses], now - timedelta(days=PERIOD_DAYS), now)
    completion = completion_rate(deliverables, today)
    late = figures.overdue(deliverables, today).count()
    stuck = figures.blocked(deliverables).count()
    blockers = open_blockers_in(unit_ids).count()
    return {
        "active_members": {"value": members, "total": None, "status": "neutral"},
        "inactive_members": {
            "value": flagged, "total": members, "status": at_most(share(flagged), "inactive_share"),
        },
        "attendance_rate": {"value": attendance, "total": None, "status": at_least(attendance, "attendance_rate")},
        "completion_rate": {"value": completion, "total": None, "status": at_least(completion, "completion_rate")},
        "overdue_deliverables": {"value": late, "total": None, "status": at_most(late, "overdue_deliverables")},
        "blocked_deliverables": {"value": stuck, "total": None, "status": at_most(stuck, "blocked_deliverables")},
        "priority_deliverables": {
            "value": high_priority(deliverables).count(), "total": None, "status": "neutral",
        },
        "members_without_objectives": {
            "value": without, "total": members, "status": at_most(share(without), "without_objectives_share"),
        },
        "unresolved_blockers": {"value": blockers, "total": None, "status": at_most(blockers, "unresolved_blockers")},
    }


def warning(kind, severity, *, member=None, deliverable=None, department=None, count=None, days=None):
    return {
        "kind": kind, "severity": severity,
        "member": summary(member) if member is not None else None,
        "deliverable": {"id": deliverable.pk, "title": deliverable.title} if deliverable is not None else None,
        "department": {"id": department.pk, "name": department.name} if department is not None else None,
        "count": count, "days": days,
    }


def departments_in(unit_ids=None):
    units = OrgUnit.objects.filter(type__in=DEPARTMENT_TYPES, is_active=True)
    if unit_ids is not None:
        units = units.filter(pk__in=unit_ids)
    return list(units.order_by("name"))


def warnings(now, unit_ids, statuses):
    """The early warnings (§5), the reds first."""
    today = timezone.localdate(now)
    deliverables = deliverables_in(unit_ids)
    found = []
    for row in statuses:
        member = row["member"]
        if row["status"] == "inactive":
            found.append(warning("member_inactive", "red", member=member, days=row["idle_days"]))
        elif row["status"] == "at_risk":
            found.append(warning("member_at_risk", "orange", member=member, days=row["idle_days"]))
        if row["overdue"] >= AT_RISK_OVERDUE:
            severity = "red" if row["overdue"] > AT_RISK_OVERDUE else "orange"
            found.append(warning("member_overdue", severity, member=member, count=row["overdue"]))
        if row["priority_led"] >= CONCENTRATION_DELIVERABLES:
            found.append(warning("knowledge_concentration", "orange", member=member, count=row["priority_led"]))
    loads = [row["open_deliverables"] for row in statuses]
    middle = median(loads) if loads else 0
    for row in statuses:
        count = row["open_deliverables"]
        if count > WORKLOAD_MIN_DELIVERABLES and count > WORKLOAD_FACTOR * middle:
            found.append(warning("workload", "orange", member=row["member"], count=count))
    for deliverable in figures.blocked(high_priority(deliverables)).order_by("deadline", "pk"):
        found.append(warning("critical_blocked", "red", deliverable=deliverable))
    for unit in departments_in(unit_ids):
        count = figures.overdue(high_priority(deliverables_in(unit.descendant_ids())), today).count()
        if count >= 2:
            found.append(warning("department_overdue_critical", "red", department=unit, count=count))
    close = (
        deliverables.exclude(status__in=figures.DELIVERED)
        .exclude(work_order__priority=Priority.LOW)
        .filter(deadline__gte=today, deadline__lte=today + timedelta(days=DEADLINE_CLOSE_DAYS))
    )
    for deliverable in close.order_by("deadline", "pk"):
        found.append(warning(
            "deadline_close", "orange", deliverable=deliverable, days=(deliverable.deadline - today).days
        ))

    def label(row):
        return (row["member"] or {}).get("first_name") or (row["deliverable"] or {}).get("title") or ""

    return sorted(found, key=lambda row: (-GRAVITY[row["severity"]], KIND_ORDER.index(row["kind"]), label(row)))


def department_rows(now, unit_ids=None):
    """Each department (§7), with the units below it."""
    today = timezone.localdate(now)
    rows = []
    for unit in departments_in(unit_ids):
        ids = unit.descendant_ids()
        deliverables = deliverables_in(ids)
        late = figures.overdue(deliverables, today).count()
        blockers = open_blockers_in(ids).count()
        members = list(members_in(ids).values_list("pk", flat=True))
        attendance = attendance_rate(members, now - timedelta(days=PERIOD_DAYS), now)
        rows.append({
            "unit": {"id": unit.pk, "name": unit.name, "type": unit.type},
            "members": len(members),
            "validated": validated_between(deliverables, now - timedelta(days=PERIOD_DAYS)).count(),
            "in_progress": figures.not_done(deliverables).count(),
            "overdue": late,
            "priority": high_priority(deliverables).count(),
            "blockers": blockers,
            "attendance_rate": attendance,
            "status": worst([
                at_most(late, "overdue_deliverables"), at_most(blockers, "blocked_deliverables"),
                at_least(attendance, "attendance_rate"),
            ]),
        })
    return rows


def dashboard(now, unit_ids=None):
    statuses = member_statuses(now, unit_ids)
    measures = indicators(now, unit_ids, statuses)
    return {
        "scope": "team" if unit_ids is None else "department",
        "generated_at": now,
        "overall": worst([indicator["status"] for indicator in measures.values()]),
        "indicators": measures,
        "warnings": warnings(now, unit_ids, statuses),
        "departments": department_rows(now, unit_ids),
        "members": [
            {
                "member": summary(row["member"]), "status": row["status"], "last_activity": row["last_activity"],
                "units": row["units"], "overdue": row["overdue"], "open_deliverables": row["open_deliverables"],
            }
            for row in statuses
        ],
    }
