"""
The monthly score of the Ranking System (decision D-017, knowledge base: PROJECTS/ERP/ranking_design.md):

    Final score = 0.55 × Delivery + 0.15 × Presence + 0.15 × Reliability + 0.15 × Team contribution

Every part is out of 100, None when it is not calculable (its weight then goes to the others and the score is
"provisional"). Computed on demand from the records of the month; the Team Manager publishes it (workflow.py), and a
published month then shows the scores kept that day, never recalculated ones.

Delivery and Reliability read the official Deliverables of the Work Orders. Points, weights and quality marks are
confidential: they leave this module only through the ranking pages (access.py). The season scoring
(task_management/services/scoring.py) is a separate score.
"""

import math
import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from django.db.models import Min, Q
from django.utils import timezone

from apps.meetings.scores import presence_score
from apps.members.models import Member, Membership, MemberStatus, OrgUnitType
from apps.task_management.models import (
    Action, ActivityLog, Assignment, Blocker, BlockerStatus, Deliverable, DeliverableStatus, EntityType,
    ReviewDecision,
)
from apps.task_management.services import formulas
from apps.task_management.services.blockers import declared_late
from apps.task_management.services.figures import official_deliverables
from apps.task_management.services.scoring import SCORED_WO_STATUSES, USABLE_QUALITY

from .models import Category, ContributionPoint, ContributionStatus, MonthlyAssessment, MonthlyScore, RankingPublication

WEIGHTS = {"delivery": 0.55, "presence": 0.15, "reliability": 0.15, "team": 0.15}
DEPARTMENT_TYPES = (OrgUnitType.TECHNICAL_DEPARTMENT, OrgUnitType.CLUB_DEPARTMENT)
MIN_PLANNED_DAYS = 7  # §3.2 "Short tasks": lateness is measured on 7 days at least
EARLY_SHARE = 0.15  # §3.2 early: before the deadline by 15 % of the planned duration (1 day at least)
NOT_DELIVERED_LATENESS = 0.5  # §1.1 open at month end and late by more than 50 %
SMALL_DEPARTMENT = 4  # §3.4 fewer members: the team-wide median
CONTRIBUTION_POINTS_FULL = 6  # §6 Points score = points ÷ 6 × 100
UNPROVEN_EFFORT_MAX = 2  # §6.4 effort without evidence
CATEGORY_A_LOAD = 60  # §7.2 category A needs an average Load score of 60
RANKING_MONTHS = 3  # §1.1 the last three calculable monthly scores
# §5.2 a meaningful update: the member's own action on a Deliverable they are assigned to. Starting it counts too
# (a status change to "in progress"), and so does declaring a blocker anywhere (see `update_days`).
MEANINGFUL = (
    (EntityType.SUBMISSION, Action.SUBMITTED), (EntityType.DELIVERABLE, Action.PROGRESS_UPDATED),
    (EntityType.MILESTONE, Action.COMPLETED), (EntityType.BLOCKER, Action.RESOLVED),
    (EntityType.RELIEF, Action.RELIEF_CLAIMED),
)


# --- Months ---


@dataclass(frozen=True)
class Month:
    first: date
    last: date

    @property
    def start(self):
        return timezone.make_aware(datetime.combine(self.first, time.min))

    @property
    def end(self):
        """The first moment after the month."""
        return timezone.make_aware(datetime.combine(self.last + timedelta(days=1), time.min))

    @property
    def key(self):
        return self.first.strftime("%Y-%m")

    def previous(self):
        return month_of(self.first - timedelta(days=1))

    def weeks(self):
        """Its weeks, Sunday to Saturday (the Algerian working week starts on Sunday), cut to the month."""
        start = self.first - timedelta(days=(self.first.weekday() + 1) % 7)
        while start <= self.last:
            yield max(start, self.first), min(start + timedelta(days=6), self.last)
            start += timedelta(days=7)


def month_of(day):
    first = day.replace(day=1)
    following = (first + timedelta(days=32)).replace(day=1)
    return Month(first, following - timedelta(days=1))


def parse_month(text):
    """"2026-10" → Month; ValueError when malformed."""
    year, month = text.split("-")
    return month_of(date(int(year), int(month), 1))


def local_day(moment):
    return timezone.localdate(moment) if moment else None


def round1(value):
    return None if value is None else round(value, 1)


# --- Delivery (§3) ---


def scored_deliverables():
    """The Deliverables the month may score, with what it reads of them."""
    return (
        official_deliverables()
        .filter(work_order__status__in=SCORED_WO_STATUSES)
        .exclude(status=DeliverableStatus.DRAFT)
        .select_related("work_order", "first_complete", "quality_input")
        .prefetch_related("first_complete__members", "assignments", "submissions__review", "weight_snapshots")
        .order_by("pk")
    )


def allocated_points(deliverable):
    """Its share of the Work Order's budget: the credit plan in force (kept up to date when a cancelled
    Deliverable's weight is shared out), else budget × weight ÷ 100."""
    for snapshot in deliverable.weight_snapshots.all():
        if snapshot.work_order_id == deliverable.work_order_id:
            return float(snapshot.allocated_points)
    if deliverable.work_order.budget_tier is None:
        return 0.0
    return float(formulas.allocated_points(deliverable.work_order.budget_tier, deliverable.weight))


def first_submission(deliverable):
    """The first complete submission, as in the season scoring: the time a review takes never makes a member late."""
    return getattr(deliverable, "first_complete", None)


def submitted_day(deliverable):
    first = first_submission(deliverable)
    return local_day(first.first_submitted_at) if first else None


def validated_day(deliverable):
    if deliverable.status != DeliverableStatus.VALIDATED:
        return None
    reviews = [submission.review for submission in deliverable.submissions.all() if hasattr(submission, "review")]
    moments = [review.reviewed_at for review in reviews if review.decision == ReviewDecision.VALIDATED]
    return local_day(max(moments)) if moments else None


def credited_members(deliverable):
    """Who shares its points equally: the members frozen at its first complete submission; before one, those
    assigned today. Never everyone who was assigned one day (`is_contributor` only keeps reviewers independent)."""
    first = first_submission(deliverable)
    if first is not None:
        return [row.member_id for row in first.members.all()]
    return [row.member_id for row in deliverable.assignments.all() if row.is_active]


def quality_mark(deliverable):
    """The confirmed quality mark, 0 to 5; None while it is missing, which is never a 0."""
    quality = getattr(deliverable, "quality_input", None)
    if quality is None or quality.raw_quality is None or quality.data_status not in USABLE_QUALITY:
        return None
    return float(quality.raw_quality)


def planned_days(deliverable):
    """From its start to its deadline before any relief moved it."""
    if deliverable.start_date and deliverable.original_deadline:
        return max(1, (deliverable.original_deadline - deliverable.start_date).days)
    return None


def timing_factor(deliverable, quality):
    """§3.2, from its first complete submission. The deadline in force already includes the approved relief, which
    protects from lateness but never earns the early bonus."""
    submitted = submitted_day(deliverable)
    if submitted is None or deliverable.deadline is None:
        return 1.0
    planned = planned_days(deliverable)
    late = (submitted - deliverable.deadline).days
    if late <= 0:
        early = ((deliverable.original_deadline or deliverable.deadline) - submitted).days
        return 1.1 if early >= max(1, EARLY_SHARE * (planned or MIN_PLANNED_DAYS)) and quality >= 4 else 1.0
    ratio = late / max(MIN_PLANNED_DAYS, planned or 0)
    if ratio <= 0.25:
        return 0.8
    if ratio <= 0.5:
        return 0.5
    return 0.2


def not_delivered_month(deliverable):
    """The month at whose end nothing complete was submitted and it was late by more than 50 % (§1.1), or None.
    Work handed in and waiting for its review is delivered."""
    if deliverable.deadline is None:
        return None
    planned = max(MIN_PLANNED_DAYS, planned_days(deliverable) or 0)
    threshold = deliverable.deadline + timedelta(days=math.floor(planned * NOT_DELIVERED_LATENESS) + 1)
    if threshold > timezone.localdate():
        return None
    month = month_of(threshold)
    submitted = submitted_day(deliverable)
    return None if submitted is not None and submitted <= month.last else month


@dataclass
class Entry:
    """A Deliverable a member is scored on: `points` is the member's share."""

    deliverable: Deliverable
    points: float
    quality: float
    timing: float
    not_delivered: bool = False

    @property
    def score(self):
        return self.quality / 5 * self.timing

    def as_dict(self):
        return {
            "id": self.deliverable.pk, "title": self.deliverable.title, "points": round(self.points, 2),
            "quality": self.quality, "timing": self.timing, "not_delivered": self.not_delivered,
        }


def month_entries(member_ids, month):
    """Per member: what they are scored on in the month, and the validated Deliverables left out until their quality
    mark is entered."""
    entries = {member_id: [] for member_id in member_ids}
    unmarked = {member_id: [] for member_id in member_ids}
    for deliverable in scored_deliverables():
        validated = validated_day(deliverable)
        late_month = not_delivered_month(deliverable)
        if late_month is not None:
            if late_month != month:
                continue
        elif validated is None or not month.first <= validated <= month.last or submitted_day(deliverable) is None:
            continue
        members = credited_members(deliverable)
        points = allocated_points(deliverable)
        if not members or points <= 0:
            continue
        if validated is None:
            entry = Entry(deliverable, points / len(members), 0.0, 0.0, True)
        else:
            quality = quality_mark(deliverable)
            if quality is None:
                for member_id in members:
                    if member_id in unmarked:
                        unmarked[member_id].append(deliverable)
                continue
            # Delivered after the month it was missing from: its real score there, timing 0.2.
            timing = 0.2 if late_month is not None else timing_factor(deliverable, quality)
            entry = Entry(deliverable, points / len(members), quality, timing)
        for member_id in members:
            if member_id in entries:
                entries[member_id].append(entry)
    return entries, unmarked


# --- Departments ---


def department_of(member):
    """The department of the member's main membership (or of any), climbing the units; None if none."""
    memberships = sorted(
        member.memberships.all(), key=lambda membership: (not membership.is_primary, membership.pk)
    )
    for membership in memberships:
        if membership.end_date is not None:
            continue
        unit = membership.org_unit
        while unit is not None:
            if unit.type in DEPARTMENT_TYPES:
                return unit
            unit = unit.parent
    return None


def ranked_members():
    """The members the ranking covers: active accounts with a membership in progress, alumni excepted."""
    active = Membership.objects.filter(end_date__isnull=True).values("member_id")
    return (
        Member.objects.filter(is_active=True, pk__in=active)
        .exclude(status=MemberStatus.ALUMNI)
        .prefetch_related("memberships__org_unit__parent__parent__parent")
        .order_by("first_name", "last_name", "pk")
    )


# --- The month of every member ---


@dataclass
class MemberMonth:
    member: Member
    month: Month
    department: object = None
    entries: list = field(default_factory=list)
    unmarked: list = field(default_factory=list)
    delivered_points: float = 0.0
    assigned_points: float = 0.0
    performance: float | None = None
    load: float | None = None
    reference_load: float | None = None
    delivery: float | None = None
    presence: float | None = None
    update_rate: float | None = None
    weeks_in_progress: int = 0
    weeks_updated: int = 0
    communication_mark: int | None = None
    communication_cap: int = 5
    late_blockers: int = 0
    reliability: float | None = None
    contribution_points: int = 0
    workshop: dict = field(default_factory=dict)
    events: dict = field(default_factory=dict)
    logistics_mark: int | None = None
    effort_mark: int | None = None
    team: float | None = None
    final: float | None = None
    provisional: bool = True
    assessment: MonthlyAssessment | None = None

    def details(self):
        return {
            "deliverables": [entry.as_dict() for entry in self.entries],
            "unmarked": [{"id": item.pk, "title": item.title} for item in self.unmarked],
            "tasks": [],  # only the months published when tasks were scored have some
            "delivered_points": round(self.delivered_points, 2),
            "reference_load": None if self.reference_load is None else round(self.reference_load, 2),
            "weeks_in_progress": self.weeks_in_progress,
            "weeks_updated": self.weeks_updated,
            "update_rate": round1(self.update_rate),
            "communication_mark": self.communication_mark,
            "communication_cap": self.communication_cap,
            "late_blockers": self.late_blockers,
            "contribution_points": self.contribution_points,
            "workshop": self.workshop,
            "events": self.events,
            "logistics_mark": self.logistics_mark,
            "effort_mark": self.effort_mark,
        }


def weighted(parts, weights):
    """Σ (weight × score) ÷ Σ weights of the parts that are not None; None when none is."""
    present = [(weights[name], value) for name, value in parts.items() if value is not None]
    total = sum(weight for weight, _value in present)
    return sum(weight * value for weight, value in present) / total if total else None


def mark_or_na(mark, reason):
    """A Team Contribution criterion: its score, "N/A" with its reason, or not given yet."""
    if mark is not None:
        return {"mark": mark, "score": mark * 20}
    if reason:
        return {"mark": None, "na": reason, "score": None}
    return {"mark": None, "score": None, "missing": True}


def compute_month(month, members=None):
    """Every member's month (the medians need the whole team): {member id: MemberMonth}."""
    everyone = list(ranked_members())
    results = {member.pk: MemberMonth(member, month, department_of(member)) for member in everyone}
    ids = list(results)
    assessments = {a.member_id: a for a in MonthlyAssessment.objects.filter(member_id__in=ids, month=month.first)}
    entries, unmarked = month_entries(ids, month)

    # Delivery: the Deliverables of the month, then the load against the department's median.
    for member_id, result in results.items():
        result.assessment = assessments.get(member_id)
        result.entries, result.unmarked = entries[member_id], unmarked[member_id]
        result.assigned_points = sum(entry.points for entry in result.entries)
        result.delivered_points = sum(entry.points * entry.quality / 5 for entry in result.entries)
        if result.assigned_points:
            score = sum(entry.points * entry.score for entry in result.entries) / result.assigned_points
            result.performance = min(100.0, score * 100)
    team_median = statistics.median([r.delivered_points for r in results.values()]) if results else 0
    by_department = {}
    for result in results.values():
        if result.department is not None:
            by_department.setdefault(result.department.pk, []).append(result.delivered_points)
    weeks_in_month = ((month.last - month.first).days + 1) / 7
    for result in results.values():
        if result.performance is None:
            continue
        points = by_department.get(result.department.pk, []) if result.department else []
        reference = statistics.median(points) if len(points) >= SMALL_DEPARTMENT else team_median
        assessment = result.assessment
        if assessment is not None and assessment.no_work_available:
            reference = result.assigned_points
        elif assessment is not None and assessment.excused_weeks:
            reference *= max(0.0, 1 - float(assessment.excused_weeks) / weeks_in_month)
        result.reference_load = reference
        if reference > 0:
            result.load = min(100.0, result.delivered_points / reference * 100)
        else:
            result.load = 100.0 if result.delivered_points > 0 else 0.0
        result.delivery = 0.70 * result.performance + 0.30 * result.load

    wanted = results if members is None else {pk: results[pk] for pk in members if pk in results}
    for result in wanted.values():
        result.presence = presence_score(result.member, month.start, month.end)
        reliability(result, month)
        team_contribution(result, month)
        parts = {"delivery": result.delivery, "presence": result.presence, "reliability": result.reliability,
                 "team": result.team}
        result.final = weighted(parts, WEIGHTS)
        assessment = result.assessment
        result.provisional = (
            any(value is None for value in parts.values())
            or bool(result.unmarked)
            or assessment is None
            or assessment.communication_mark is None
            or bool(result.workshop.get("missing"))
            or bool(result.events.get("missing"))
        )
    return wanted


def work_spans(member, month):
    """The days each Deliverable of the member was in progress for them: from its start (or their assignment, if
    later) to its validation or the end of their assignment. None: still going on."""
    rows = list(
        Assignment.objects.filter(member=member, deliverable__in=official_deliverables(), assigned_at__lt=month.end)
        .select_related("deliverable").prefetch_related("deliverable__submissions__review")
    )
    started = dict(
        ActivityLog.objects.filter(
            deliverable_id__in=[row.deliverable_id for row in rows], entity_type=EntityType.DELIVERABLE,
            action=Action.STATUS_CHANGED, new_value__status=DeliverableStatus.IN_PROGRESS,
        ).order_by().values_list("deliverable_id").annotate(first=Min("occurred_at"))
    )
    spans = []
    for row in rows:
        if row.deliverable_id not in started:
            continue
        ends = [day for day in (validated_day(row.deliverable), local_day(row.unassigned_at)) if day is not None]
        start = max(local_day(started[row.deliverable_id]), local_day(row.assigned_at))
        spans.append((start, min(ends) if ends else None))
    return spans


def update_days(member, month):
    """The days of the month with a meaningful update of the member (§5.2)."""
    own = Assignment.objects.filter(member=member).values("deliverable_id")
    on_own_work = Q(entity_type=EntityType.DELIVERABLE, action=Action.STATUS_CHANGED,
                    new_value__status=DeliverableStatus.IN_PROGRESS)
    for entity, action in MEANINGFUL:
        on_own_work |= Q(entity_type=entity, action=action)
    moments = ActivityLog.objects.filter(
        (on_own_work & Q(deliverable_id__in=own)) | Q(entity_type=EntityType.BLOCKER, action=Action.CREATED),
        actor=member, occurred_at__gte=month.start, occurred_at__lt=month.end,
    ).values_list("occurred_at", flat=True)
    return {local_day(moment) for moment in moments}


def reliability(result, month):
    """§5: the share of the weeks with a Deliverable in progress that had a meaningful update, and the communication
    mark capped by the blockers declared late in the month."""
    member = result.member
    spans = work_spans(member, month)
    updated = update_days(member, month)
    for first, last in month.weeks():
        if any(start <= last and (end is None or end >= first) for start, end in spans):
            result.weeks_in_progress += 1
            if any(first <= day <= last for day in updated):
                result.weeks_updated += 1
    if result.weeks_in_progress:
        result.update_rate = result.weeks_updated / result.weeks_in_progress * 100

    declared = list(
        Blocker.objects.filter(reported_by=member, reported_at__gte=month.start, reported_at__lt=month.end)
        .exclude(status=BlockerStatus.CANCELLED).select_related("validation")
    )
    total = len(declared)
    result.late_blockers = sum(declared_late(blocker) for blocker in declared)
    if result.late_blockers >= 2 or (total and result.late_blockers > total / 2):
        result.communication_cap = 2
    elif result.late_blockers == 1:
        result.communication_cap = 4
    assessment = result.assessment
    if assessment is not None and assessment.communication_mark is not None:
        result.communication_mark = min(assessment.communication_mark, result.communication_cap)
    if result.update_rate is None:
        return
    if result.communication_mark is None:
        result.reliability = result.update_rate
    else:
        result.reliability = 0.5 * result.update_rate + 0.5 * result.communication_mark * 20


def team_contribution(result, month):
    """§6: the contribution points of the month, the workshop and event marks (or N/A), and the bonuses."""
    points = ContributionPoint.objects.filter(
        member=result.member, status=ContributionStatus.VALIDATED, occurred_on__gte=month.first,
        occurred_on__lte=month.last,
    ).values_list("points", flat=True)
    result.contribution_points = sum(points)
    points_score = min(100.0, result.contribution_points / CONTRIBUTION_POINTS_FULL * 100)
    assessment = result.assessment
    result.workshop = mark_or_na(
        assessment.workshop_mark if assessment else None, assessment.workshop_na_reason if assessment else ""
    )
    result.events = mark_or_na(
        assessment.events_mark if assessment else None, assessment.events_na_reason if assessment else ""
    )
    base = weighted(
        {"points": points_score, "workshop": result.workshop["score"], "events": result.events["score"]},
        {"points": 0.55, "workshop": 0.25, "events": 0.20},
    )
    bonus = 0
    if assessment is not None:
        result.logistics_mark = assessment.logistics_mark
        effort = assessment.effort_mark
        if effort is not None and not assessment.effort_evidence.strip():
            effort = min(effort, UNPROVEN_EFFORT_MAX)
        result.effort_mark = effort
        bonus = 2 * (result.logistics_mark or 0) + 2 * (effort or 0)
    result.team = min(100.0, base + bonus)


# --- Ranking (§1.1 and §7) ---


def category(score, load):
    if score is None:
        return ""
    if score >= 85:
        return Category.A if load is not None and load >= CATEGORY_A_LOAD else Category.B
    if score >= 70:
        return Category.B
    if score >= 55:
        return Category.C
    if score >= 40:
        return Category.D
    return Category.E


def ranking_score(member_id, month, final, load):
    """The average of the last three calculable monthly scores (this one, then the published months before it),
    with the average load of the same months (for category A)."""
    finals = [] if final is None else [(final, load)]
    earlier = MonthlyScore.objects.filter(
        member_id=member_id, publication__month__lt=month.first, final__isnull=False
    ).order_by("-publication__month").values_list("final", "load")[: RANKING_MONTHS - len(finals)]
    finals.extend(earlier)
    if not finals:
        return None, None
    loads = [value for _final, value in finals if value is not None]
    return (
        sum(value for value, _load in finals) / len(finals),
        sum(loads) / len(loads) if loads else None,
    )


def rank(rows):
    """Rows with "ranking_score", "delivery" and "team": their rank, highest first; equal rows share it."""
    def key(row):
        return tuple(-1 if row[name] is None else row[name] for name in ("ranking_score", "delivery", "team"))

    ordered = sorted((row for row in rows if row["ranking_score"] is not None), key=key, reverse=True)
    previous, position = None, 0
    for index, row in enumerate(ordered, start=1):
        if key(row) != previous:
            position, previous = index, key(row)
        row["rank"] = position
    for row in rows:
        row.setdefault("rank", None)
    return rows


SAVED_PARTS = ("delivery", "performance", "load", "presence", "reliability", "team", "final", "ranking_score", "rank")


def row_of(result, month):
    score, load = ranking_score(result.member.pk, month, round1(result.final), round1(result.load))
    return {
        "member": result.member, "department": result.department, "delivery": round1(result.delivery),
        "performance": round1(result.performance), "load": round1(result.load),
        "presence": round1(result.presence), "reliability": round1(result.reliability),
        "team": round1(result.team), "final": round1(result.final), "provisional": result.provisional,
        "ranking_score": round1(score), "category": category(round1(score), load), "details": result.details(),
    }


def publication_of(month):
    return RankingPublication.objects.filter(month=month.first).select_related("published_by").first()


def empty_details(member, month):
    blank = MemberMonth(member, month, workshop=mark_or_na(None, ""), events=mark_or_na(None, ""))
    return blank.details()


def saved_row(score, month):
    """A published score exactly as it was kept."""
    return {
        "member": score.member, "department": department_of(score.member),
        **{name: getattr(score, name) for name in SAVED_PARTS}, "provisional": score.provisional,
        "category": score.category, "details": {**empty_details(score.member, month), **score.details},
    }


def saved_scores(publication):
    return publication.scores.select_related("member").prefetch_related(
        "member__memberships__org_unit__parent__parent__parent"
    )


def member_row(month, member_id):
    """One member's month: the score kept if the month is published, else computed now, without the others' (so
    without a rank). None when the member is not ranked."""
    publication = publication_of(month)
    if publication is not None:
        saved = saved_scores(publication).filter(member_id=member_id).first()
        if saved is not None:
            return saved_row(saved, month)
        member = ranked_members().filter(pk=member_id).first()
        if member is None:
            return None
        # In the team now, but not when the month was published: no score.
        return {
            "member": member, "department": department_of(member), **dict.fromkeys(SAVED_PARTS), "provisional": False,
            "category": "", "details": empty_details(member, month),
        }
    result = compute_month(month, members=[member_id]).get(member_id)
    return None if result is None else {**row_of(result, month), "rank": None}


def computed_rows(month):
    """Every member's month computed now, with their rank among the whole team."""
    return rank([row_of(result, month) for result in compute_month(month).values()])


def month_rows(month, member_ids=None):
    """The table of a month: every member's parts, final, ranking score, category and rank (rank among the whole
    team, then cut to `member_ids`). The scores kept if the month is published, else computed now."""
    publication = publication_of(month)
    if publication is not None:
        rows = [saved_row(score, month) for score in saved_scores(publication)]
    else:
        rows = computed_rows(month)
    if member_ids is not None:
        rows = [row for row in rows if row["member"].pk in member_ids]
    return rows
