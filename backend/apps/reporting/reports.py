"""
The weekly team report and the monthly performance report (decision D-014, "Team Manager – ERP
Requirements" §11), as data: the screens show it, exports.py turns it into a PDF or an Excel workbook.
They cover the whole team; their texts are in French or English only (the user's choice).
"""

from datetime import datetime, timedelta

from django.db.models import Case, Prefetch, Q, Value, When
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.meetings.scores import presence_score
from apps.projects.health import deliverable_counts
from apps.projects.models import Project
from apps.task_management.models import Assignment, BlockerSeverity, BlockerStatus, Priority
from apps.task_management.services import figures
from apps.task_management.services.progress import projects_progress

from . import health

LANGUAGES = ("fr", "en")
WEEK_DAYS = 7


def deliverable_row(deliverable, today=None):
    work_order = deliverable.work_order
    row = {
        "id": deliverable.pk, "title": deliverable.title,
        "project": work_order.project.name if work_order.project_id else "", "department": work_order.department.name,
        "priority": work_order.priority, "deadline": deliverable.deadline,
        "people": [f"{row.member.first_name} {row.member.last_name}" for row in deliverable.team],
    }
    if today is not None and deliverable.deadline is not None:
        row["days_late"] = (today - deliverable.deadline).days
    return row


def with_people(deliverables):
    team = Assignment.objects.filter(is_active=True).select_related("member")
    return deliverables.select_related("work_order__project", "work_order__department").prefetch_related(
        Prefetch("assignments", queryset=team, to_attr="team")
    )


def with_targets(blockers):
    return blockers.select_related("deliverable", "work_order").order_by("reported_at", "pk")


def blocker_row(blocker):
    target = blocker.deliverable or blocker.work_order
    return {
        "target": {
            "kind": "deliverable" if blocker.deliverable_id else "work_order", "id": target.pk,
            "code": target.code or "", "title": target.title,
        },
        "description": blocker.description, "severity": blocker.severity, "status": blocker.status,
        "reported_at": blocker.reported_at, "resolved_at": blocker.resolved_at,
    }


def is_major(blocker):
    """High or critical, or on a work order of high priority."""
    return (
        blocker.severity in (BlockerSeverity.HIGH, BlockerSeverity.CRITICAL)
        or blocker.work_order.priority == Priority.HIGH
    )


PRIORITY_ORDER = Case(
    When(work_order__priority=Priority.HIGH, then=Value(0)),
    When(work_order__priority=Priority.LOW, then=Value(2)),
    default=Value(1),
)


def weekly(now, lang="fr", *, unit_ids=None):
    """The last 7 days, and the priorities of the next 7."""
    today = timezone.localdate(now)
    start = now - timedelta(days=WEEK_DAYS)
    board = health.dashboard(now, unit_ids)
    deliverables = health.deliverables_in(unit_ids)
    risks = [row for row in board["warnings"] if row["severity"] == "red"]
    with translation.override(lang):
        title = _("Weekly team report")
    return {
        "kind": "weekly", "title": title, "language": lang,
        "start": timezone.localdate(start), "end": today, "generated_at": now,
        "overall": board["overall"], "indicators": board["indicators"],
        "achievements": [
            deliverable_row(deliverable)
            for deliverable in with_people(health.validated_between(deliverables, start)).order_by("-deadline", "pk")
        ],
        "delayed": [
            deliverable_row(deliverable, today)
            for deliverable in with_people(figures.overdue(deliverables, today)).order_by("deadline", "pk")
        ],
        "critical_blockers": [
            blocker_row(blocker) for blocker in with_targets(health.open_blockers_in(unit_ids)) if is_major(blocker)
        ],
        "attention": [
            row for row in board["members"] if row["status"] != "active" or row["overdue"] >= health.AT_RISK_OVERDUE
        ],
        "departments": board["departments"],
        "workload": [row for row in board["warnings"] if row["kind"] in ("workload", "knowledge_concentration")],
        "risks": risks,
        "priorities": [
            deliverable_row(deliverable) for deliverable in with_people(
                figures.not_done(deliverables).filter(
                    deadline__gt=today, deadline__lte=today + timedelta(days=WEEK_DAYS)
                )
            ).order_by(PRIORITY_ORDER, "deadline", "pk")
        ],
    }


def month_bounds(year, month):
    start = timezone.make_aware(datetime(year, month, 1))
    following = datetime(year + month // 12, month % 12 + 1, 1)
    return start, timezone.make_aware(following)


def monthly(year, month, now, lang="fr", *, unit_ids=None):
    """One calendar month: what each member and department delivered, the trends week by week, the
    major blockers, the projects' progress and the risks of today."""
    start, end = month_bounds(year, month)
    until = min(end, now)
    deliverables = health.deliverables_in(unit_ids)
    validated = health.validated_between(deliverables, start, end)
    statuses = health.member_statuses(now, unit_ids)
    members = []
    for row in statuses:
        member = row["member"]
        mine = Assignment.objects.filter(member=member, is_active=True)
        members.append({
            "member": health.summary(member), "units": row["units"], "status": row["status"],
            "validated": validated.filter(pk__in=mine.values("deliverable_id")).count(),
            "presence": presence_score(member, start, end), "open_deliverables": row["open_deliverables"],
        })
    departments = []
    for unit in health.departments_in(unit_ids):
        ids = unit.descendant_ids()
        theirs = health.deliverables_in(ids)
        departments.append({
            "unit": {"id": unit.pk, "name": unit.name, "type": unit.type},
            "validated": health.validated_between(theirs, start, end).count(),
            "overdue": figures.overdue(theirs, timezone.localdate(now)).count(),
            "attendance_rate": health.attendance_rate(list(health.members_in(ids).values_list("pk", flat=True)),
                                                      start, end),
        })
    trends = []
    week = start
    team = list(health.members_in(unit_ids).values_list("pk", flat=True))
    while week < until:
        following = min(week + timedelta(days=WEEK_DAYS), end)
        trends.append({
            "start": timezone.localdate(week),
            "attendance_rate": health.attendance_rate(team, week, following),
            "validated": health.validated_between(deliverables, week, following).count(),
            "created": deliverables.filter(created_at__gte=week, created_at__lt=following).count(),
        })
        week = following
    blockers = with_targets(health.blockers_in(unit_ids).filter(
        Q(reported_at__gte=start, reported_at__lt=end) | Q(resolved_at__gte=start, resolved_at__lt=end)
        | Q(status=BlockerStatus.OPEN, reported_at__lt=end)
    ))
    project_qs = Project.objects.all()
    if unit_ids is not None:
        project_qs = project_qs.filter(org_unit_id__in=unit_ids)
    planned = list(
        project_qs.annotate(**deliverable_counts(timezone.localdate(now)))
        .filter(deliverables_total__gt=0).order_by("name")
    )
    progress = projects_progress(planned)
    projects = [
        {
            "project": {"id": project.pk, "name": project.name}, "deliverables": project.deliverables_total,
            "validated": project.deliverables_done, "progress": progress[project.pk],
        }
        for project in planned
    ]
    with translation.override(lang):
        title = _("Monthly performance report")
    return {
        "kind": "monthly", "title": title, "language": lang, "month": f"{year:04d}-{month:02d}",
        "start": timezone.localdate(start), "end": timezone.localdate(end - timedelta(seconds=1)),
        "generated_at": now,
        "members": members, "departments": departments, "trends": trends,
        "major_blockers": [blocker_row(blocker) for blocker in blockers if is_major(blocker)],
        "projects": projects,
        "risks": [row for row in health.warnings(now, unit_ids, statuses) if row["severity"] == "red"],
    }
