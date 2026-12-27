"""
The full member sheet (Team Manager – ERP Requirements §2, decision D-019): who the member is, how active they are,
their goals, deliverables, attendance, contributions, warnings, trainings and volunteering of the season. Read from the
other modules; seen by the member, their heads, the Team Manager and the Bureau (access.py).
"""

from datetime import date, datetime, time, timedelta

from django.utils import timezone

from apps.discipline.models import MemberWarning, season_of
from apps.meetings.scores import counted_attendances, presence_score
from apps.ranking.models import ContributionPoint, ContributionStatus, MonthlyScore
from apps.reporting.health import member_statuses, validated_between
from apps.task_management.services import figures

from . import workflow
from .models import Objective

CURRENT_DELIVERABLES = 10
RECENT_SESSIONS = 5
PUBLISHED_MONTHS = 6
VALIDATED_DAYS = 30


def aware(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def member_sheet(member, now=None, *, include_ranking=False):
    now = now or timezone.now()
    today = timezone.localdate(now)
    season = season_of(today)
    season_start = date(season, 9, 1)

    unit_ids = list(member.memberships.filter(end_date__isnull=True).values_list("org_unit_id", flat=True))
    health = next((row for row in member_statuses(now, unit_ids) if row["member"].pk == member.pk), None) if unit_ids \
        else None

    # The official deliverables they work on, as everywhere else (figures.py): no weight, points or quality mark here.
    deliverables = figures.official_deliverables().filter(
        pk__in=member.work_assignments.filter(is_active=True).values("deliverable_id")
    )
    open_deliverables = figures.not_done(deliverables)
    late = set(figures.overdue(deliverables, today).values_list("pk", flat=True))
    current = [
        {"id": item.pk, "title": item.title, "status": item.status, "deadline": item.deadline,
         "overdue": item.pk in late}
        for item in open_deliverables.order_by("deadline", "pk")[:CURRENT_DELIVERABLES]
    ]

    recent = sorted(
        counted_attendances(member, aware(season_start), now), key=lambda row: row.meeting.starts_at, reverse=True
    )[:RECENT_SESSIONS]

    contributions_data = None
    if include_ranking:
        points = ContributionPoint.objects.filter(
            member=member, status=ContributionStatus.VALIDATED, occurred_on__gte=season_start
        ).values_list("points", flat=True)
        scores = MonthlyScore.objects.filter(member=member).select_related("publication").order_by(
            "-publication__month"
        )[:PUBLISHED_MONTHS]
        contributions_data = {
            "season_points": sum(points),
            "scores": [
                {"month": score.publication.month.strftime("%Y-%m"), "final": score.final, "category": score.category,
                 "rank": score.rank}
                for score in scores
            ],
        }

    activities = member.volunteering.filter(date__gte=season_start).select_related("organiser")
    return {
        "member": member,
        "season": season,
        "health": {
            "status": health["status"] if health else None,
            "last_activity": health["last_activity"] if health else None,
            "idle_days": health["idle_days"] if health else None,
        },
        "objectives": Objective.objects.filter(member=member, season=season).select_related(
            "member", "set_by", "assessed_by"
        ),
        "deliverables": {
            "open": open_deliverables.count(),
            "overdue": len(late),
            "validated_recently": validated_between(deliverables, now - timedelta(days=VALIDATED_DAYS)).count(),
            "current": current,
        },
        "presence": {
            "month": presence_score(member, aware(today.replace(day=1)), now),
            "season": presence_score(member, aware(season_start), now),
            "recent": [
                {"id": row.meeting.pk, "title": row.meeting.title, "starts_at": row.meeting.starts_at,
                 "status": row.status}
                for row in recent
            ],
        },
        "contributions": contributions_data,
        "warnings": [
            {"id": warning.pk, "level": warning.level, "ground": warning.ground, "issued_at": warning.issued_at,
             "status": warning.status}
            for warning in MemberWarning.objects.filter(member=member, season=season)
        ],
        "trainings": member.trainings.select_related("member", "session", "updated_by"),
        "volunteering": {
            "activities": [
                {"id": activity.pk, "title": activity.title, "kind": activity.kind, "date": activity.date,
                 "status": activity.status}
                for activity in activities
            ],
            "months_covered": workflow.months_covered(member, season),
        },
    }
