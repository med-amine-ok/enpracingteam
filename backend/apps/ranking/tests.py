from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.communication.models import Notification, NotificationKind as Kind
from apps.meetings.access import TEAM_MANAGER_ROLE
from apps.members.models import MemberRoleType, Membership, Role, RoleScope
from apps.projects.work_fixtures import build_team, person
from apps.task_management.models import (
    Action, ActivityLog, Assignment, Blocker, BlockerValidation, Deliverable, DeliverableStatus,
    DeliverableWeightSnapshot, EntityType, FcssMember, FirstCompleteSubmissionSnapshot, QualityDataStatus,
    QualityInput, Review, ReviewDecision, Submission,
)
from apps.task_management.tests.fixtures import official_deliverable
from apps.tasks.models import Task, TaskAssignee, TaskStatus

from . import scoring
from .models import (
    ContributionPoint, ContributionStatus, MonthlyAssessment, MonthlyScore, RankingPublication, ScoreBasis,
)

OCTOBER = scoring.month_of(date(2026, 10, 1))
SEPTEMBER = scoring.month_of(date(2026, 9, 1))


def at(day, hour=12):
    return timezone.make_aware(datetime.combine(day, time(hour)))


def build_ranking_team():
    """build_team() (apps/projects/work_fixtures.py) plus `tm`, the Team Manager (in the FS team)."""
    t = build_team()
    role = Role.objects.create(
        code=TEAM_MANAGER_ROLE, name="Team Manager", role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
        scope=RoleScope.TECHNICAL, is_leadership=False,
    )
    t.tm = person("tm")
    Membership.objects.create(member=t.tm, org_unit=t.fs_team, role=role)
    return t


class RankingTestCase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build_ranking_team()

    def work(self, members, points, start, due, *, quality=None, submitted=None, validated=None, title="Deliverable",
             **fields):
        """A Deliverable worth `points` (a share of a budget of 5), started on `start` by its `members` (or its only
        member): submitted, validated and marked when the dates and the mark are given, else in progress."""
        members = members if isinstance(members, (list, tuple)) else [members]
        item = official_deliverable(
            self.t.ev, self.t.electronics, title, people=members, weight=Decimal(points) * 20, start_date=start,
            original_deadline=due, **fields,
        )
        type(item.work_order).objects.filter(pk=item.work_order_id).update(budget_tier=5)
        Assignment.objects.filter(deliverable=item).update(assigned_at=at(start))
        self.act(members[0], item, EntityType.DELIVERABLE, Action.STATUS_CHANGED, start, new_value={"status": "in_progress"})
        if submitted:
            self.submit(item, submitted)
        if validated:
            self.validate(item, validated)
        if quality is not None:
            self.mark(item, quality)
        return item

    def act(self, member, item, entity, action, day, **fields):
        event = ActivityLog.objects.create(
            entity_type=entity, entity_id=item.pk, deliverable=item, action=action, actor=member, **fields
        )
        ActivityLog.objects.filter(pk=event.pk).update(occurred_at=at(day))

    def submit(self, item, day):
        """A complete submission; the first one freezes who is credited."""
        submission = Submission.objects.create(
            deliverable=item, submission_number=item.submissions.count() + 1, is_complete=True
        )
        if not FirstCompleteSubmissionSnapshot.objects.filter(deliverable=item).exists():
            active = Assignment.objects.filter(deliverable=item, is_active=True).values_list("member_id", flat=True)
            first = FirstCompleteSubmissionSnapshot.objects.create(
                deliverable=item, submission=submission, first_submitted_at=at(day), member_count=len(active)
            )
            FcssMember.objects.bulk_create(FcssMember(snapshot=first, member_id=pk) for pk in active)
        Deliverable.objects.filter(pk=item.pk).update(status=DeliverableStatus.SUBMITTED)
        return submission

    def validate(self, item, day):
        review = Review.objects.create(submission=item.submissions.last(), decision=ReviewDecision.VALIDATED)
        Review.objects.filter(pk=review.pk).update(reviewed_at=at(day))
        Deliverable.objects.filter(pk=item.pk).update(status=DeliverableStatus.VALIDATED)

    def mark(self, item, quality, status=QualityDataStatus.COMPLETE):
        QualityInput.objects.update_or_create(
            deliverable=item, defaults={"raw_quality": quality, "data_status": status}
        )

    def assess(self, member, month=OCTOBER, **marks):
        return MonthlyAssessment.objects.create(member=member, month=month.first, **marks)

    def month(self, member, month=OCTOBER):
        return scoring.compute_month(month, members=[member.pk])[member.pk]

    def send(self, member, method, url, data=None):
        self.client.force_authenticate(member)
        with self.captureOnCommitCallbacks(execute=True):
            return getattr(self.client, method)(url, data or {}, format="json")

    def ok(self, member, method, url, data=None, status=200):
        response = self.send(member, method, url, data)
        self.assertEqual(response.status_code, status, response.content[:500])
        return response.json() if response.content else None


class DeliveryTests(RankingTestCase):
    def test_points_quality_and_timing_make_the_performance(self):
        t = self.t
        self.work(t.engineer, 3, date(2026, 10, 1), date(2026, 10, 15), quality=5, submitted=date(2026, 10, 14),
                  validated=date(2026, 10, 16))  # one day early: on time (1.0)
        self.work(t.engineer, 2, date(2026, 10, 1), date(2026, 10, 10), quality=4, submitted=date(2026, 10, 12),
                  validated=date(2026, 10, 13))  # 2 days late on 9: up to 25 % (0.8)
        self.work(t.engineer, 1, date(2026, 10, 1), date(2026, 10, 20), quality=5, submitted=date(2026, 10, 5),
                  validated=date(2026, 10, 6))  # 15 days early, quality 5: early (1.1)
        result = self.month(t.engineer)
        self.assertEqual([entry.timing for entry in result.entries], [1.0, 0.8, 1.1])
        self.assertEqual(round(result.performance, 1), 89.7)  # (3×1 + 2×0.8×0.8 + 1×1.1) ÷ 6
        self.assertEqual(round(result.delivered_points, 2), 5.6)
        self.assertEqual(result.load, 100.0)  # the team's median is 0: anything delivered is enough
        self.assertEqual(round(result.delivery, 1), 92.8)  # 0.7 × 89.7 + 0.3 × 100
        self.assertIsNone(self.month(t.engineer, SEPTEMBER).delivery)  # nothing that month: not calculable

    def test_the_load_compares_with_the_median_lowered_for_excused_weeks_or_no_work(self):
        t = self.t
        start, due, done = date(2026, 10, 1), date(2026, 10, 20), date(2026, 10, 19)
        for member, points, quality in ((t.lead, 4, 5), (t.engineer, 3, 5), (t.teammate, 3, 3), (t.outsider, 2, 5),
                                        (t.manager, 1, 5)):
            self.work(member, points, start, due, quality=quality, submitted=done, validated=done)
        self.assess(t.teammate, no_work_available=True)  # its own 3 points become the reference
        self.assess(t.manager, excused_weeks=1)
        months = scoring.compute_month(OCTOBER)
        # Delivered: tm 0, manager 1, teammate 1.8, outsider 2, engineer 3, lead 4: the team's median is 1.9
        # (the departments have fewer than 4 members).
        self.assertEqual(round(months[t.engineer.pk].reference_load, 2), 1.9)
        self.assertEqual(months[t.engineer.pk].load, 100.0)
        self.assertEqual(round(months[t.teammate.pk].load, 1), 60.0)  # 1.8 ÷ 3
        self.assertEqual(round(months[t.manager.pk].load, 1), 68.0)  # 1 ÷ (1.9 × (1 − 1 ÷ 4.43))

    def test_work_missing_at_month_end_is_not_delivered_then_scored_there_when_delivered(self):
        t = self.t
        item = self.work(t.engineer, 2, date(2026, 9, 1), date(2026, 9, 20))  # nothing, late by 10 of 19 days
        september = self.month(t.engineer, SEPTEMBER)
        self.assertEqual([(entry.not_delivered, entry.score) for entry in september.entries], [(True, 0.0)])
        self.assertEqual(september.performance, 0.0)
        self.submit(item, date(2026, 10, 4))
        self.validate(item, date(2026, 10, 5))
        self.mark(item, 4)
        september = self.month(t.engineer, SEPTEMBER)
        self.assertEqual(round(september.performance, 1), 16.0)  # quality 0.8 × timing 0.2: September recalculated
        self.assertIsNone(self.month(t.engineer).delivery)  # not counted again in October

    def test_a_deadline_still_to_come_this_month_is_not_a_failure_yet(self):
        today = timezone.localdate()
        self.work(self.t.engineer, 2, today - timedelta(days=20), today)
        self.assertEqual(self.month(self.t.engineer, scoring.month_of(today)).entries, [])
        self.assertEqual(self.month(self.t.engineer, scoring.month_of(today + timedelta(days=12))).entries, [])

    def test_approved_relief_makes_late_work_on_time_and_never_early(self):
        t = self.t
        dates = {"start": date(2026, 10, 1), "due": date(2026, 10, 10), "quality": 5}
        moved = {"effective_deadline": date(2026, 10, 20), "relief_days": 10}
        self.work(t.engineer, 1, **dates, submitted=date(2026, 10, 15), validated=date(2026, 10, 16))  # late: 5 of 9
        self.work(t.engineer, 1, **dates, submitted=date(2026, 10, 15), validated=date(2026, 10, 16), **moved)
        self.work(t.engineer, 1, **dates, submitted=date(2026, 10, 10), validated=date(2026, 10, 16), **moved)
        self.work(t.engineer, 1, **dates, submitted=date(2026, 10, 21), validated=date(2026, 10, 22), **moved)
        # The relief counts once: a day after the moved deadline is a day late.
        self.assertEqual([entry.timing for entry in self.month(t.engineer).entries], [0.2, 1.0, 1.0, 0.8])

    def test_the_first_complete_submission_decides_the_timing_not_the_review(self):
        t = self.t
        item = self.work(t.engineer, 2, date(2026, 9, 1), date(2026, 9, 15), quality=4, submitted=date(2026, 9, 15))
        self.assertEqual(self.month(t.engineer, SEPTEMBER).entries, [])  # waiting for its review: not a failure
        review = Review.objects.create(submission=item.submissions.get(), decision=ReviewDecision.REVISION_REQUESTED)
        Review.objects.filter(pk=review.pk).update(reviewed_at=at(date(2026, 10, 5)))
        self.submit(item, date(2026, 10, 8))
        self.validate(item, date(2026, 10, 9))
        self.assertEqual([entry.timing for entry in self.month(t.engineer).entries], [1.0])

    def test_the_points_are_shared_by_the_members_of_the_first_complete_submission(self):
        t = self.t
        item = self.work([t.engineer, t.teammate, t.outsider], 3, date(2026, 10, 1), date(2026, 10, 15))
        # Unassigned before the submission: still a contributor for the reviews, not credited.
        Assignment.objects.filter(deliverable=item, member=t.outsider).update(is_active=False)
        self.submit(item, date(2026, 10, 15))
        self.validate(item, date(2026, 10, 16))
        self.mark(item, Decimal("4.5"))
        months = scoring.compute_month(OCTOBER)
        self.assertEqual([entry.points for entry in months[t.engineer.pk].entries], [1.5])
        self.assertEqual(round(months[t.teammate.pk].delivered_points, 2), 1.35)
        self.assertEqual(months[t.outsider.pk].entries, [])

    def test_the_points_come_from_the_credit_plan_in_force(self):
        t = self.t
        item = self.work(t.engineer, 2, date(2026, 10, 1), date(2026, 10, 15), quality=5,
                         submitted=date(2026, 10, 15), validated=date(2026, 10, 16))
        self.assertEqual(self.month(t.engineer).entries[0].points, 2.0)  # budget 5 × 40 %
        DeliverableWeightSnapshot.objects.create(
            work_order=item.work_order, deliverable=item, budget_tier=5, weight=Decimal("60"),
            allocated_points=Decimal("3"),
        )
        self.assertEqual(self.month(t.engineer).entries[0].points, 3.0)

    def test_a_missing_quality_mark_is_left_out_never_a_zero(self):
        t = self.t
        self.work(t.engineer, 1, date(2026, 10, 1), date(2026, 10, 15), quality=5, submitted=date(2026, 10, 15),
                  validated=date(2026, 10, 16))
        waiting = self.work(t.engineer, 4, date(2026, 10, 1), date(2026, 10, 15), submitted=date(2026, 10, 15),
                            validated=date(2026, 10, 16), title="Unmarked")
        self.assess(t.engineer, communication_mark=5, workshop_mark=5, events_mark=5)
        result = self.month(t.engineer)
        self.assertEqual((result.performance, result.provisional), (100.0, True))
        self.assertEqual(result.details()["unmarked"], [{"id": waiting.pk, "title": "Unmarked"}])
        self.mark(waiting, 0, QualityDataStatus.REQUIRES_CORRECTION)  # not confirmed yet
        self.assertEqual(len(self.month(t.engineer).unmarked), 1)
        self.mark(waiting, 0)  # a real 0 counts
        result = self.month(t.engineer)
        self.assertEqual((result.performance, result.unmarked), (20.0, []))

    def test_a_validated_task_does_not_move_the_score(self):
        t = self.t
        before = self.month(t.engineer).details()
        task = Task.objects.create(
            project=t.ev, title="Old task", points=5, scored=True, quality_mark=5, status=TaskStatus.VALIDATED,
            start_date=date(2026, 10, 1), due_date=date(2026, 10, 9), started_at=at(date(2026, 10, 1)),
            submitted_at=at(date(2026, 10, 8)), validated_at=at(date(2026, 10, 9)),
        )
        TaskAssignee.objects.create(task=task, member=t.engineer, is_primary=True)
        result = self.month(t.engineer)
        self.assertEqual((result.details(), result.delivery), (before, None))


class ReliabilityAndTeamTests(RankingTestCase):
    def test_update_rate_and_the_communication_mark_capped_by_late_blockers(self):
        t = self.t
        item = self.work(t.engineer, 2, date(2026, 10, 1), date(2026, 10, 25), quality=4,
                         submitted=date(2026, 10, 19), validated=date(2026, 10, 20))
        self.act(t.engineer, item, EntityType.DELIVERABLE, Action.PROGRESS_UPDATED, date(2026, 10, 12))
        # Neither somebody else's update nor a plain edit of the Deliverable counts.
        self.act(t.lead, item, EntityType.DELIVERABLE, Action.PROGRESS_UPDATED, date(2026, 10, 19))
        self.act(t.engineer, item, EntityType.DELIVERABLE, Action.UPDATED, date(2026, 10, 19))
        # Known on 28 September, declared on 6 October; the second has no date: no penalty.
        for known_since in (date(2026, 9, 28), None):
            blocker = Blocker.objects.create(deliverable=item, description="Parts", severity="high",
                                             reported_by=t.engineer, known_since=known_since)
            Blocker.objects.filter(pk=blocker.pk).update(reported_at=at(date(2026, 10, 6)))
        self.assertEqual(self.month(t.engineer).late_blockers, 0)  # the Head has not confirmed the date yet
        BlockerValidation.objects.create(blocker=Blocker.objects.get(known_since__isnull=False), validated_by=t.lead)
        self.assess(t.engineer, communication_mark=5)
        result = self.month(t.engineer)
        # Weeks of October 2026 (Sunday to Saturday): 1-3, 4-10, 11-17, 18-24, 25-31. In progress: the first four;
        # updated: the 1st and the 3rd.
        self.assertEqual((result.weeks_in_progress, result.weeks_updated, result.update_rate), (4, 2, 50.0))
        self.assertEqual((result.late_blockers, result.communication_cap, result.communication_mark), (1, 4, 4))
        self.assertEqual(result.reliability, 65.0)  # 0.5 × 50 + 0.5 × 80

    def test_contribution_points_marks_na_and_the_bonuses(self):
        t = self.t
        for points, day, status in ((2, date(2026, 10, 3), ContributionStatus.VALIDATED),
                                    (1, date(2026, 10, 20), ContributionStatus.VALIDATED),
                                    (3, date(2026, 10, 21), ContributionStatus.PROPOSED),
                                    (2, date(2026, 9, 30), ContributionStatus.VALIDATED)):
            ContributionPoint.objects.create(member=t.engineer, points=points, description="Help", occurred_on=day,
                                             status=status)
        self.assess(t.engineer, workshop_mark=4, events_na_reason="No event this month", logistics_mark=3,
                    effort_mark=4)  # an effort without evidence: 2 at most
        result = self.month(t.engineer)
        self.assertEqual(result.contribution_points, 3)
        self.assertEqual(result.events, {"mark": None, "na": "No event this month", "score": None})
        self.assertEqual(result.effort_mark, 2)
        # Base (0.55 × 50 + 0.25 × 80) ÷ 0.80 = 59.4, bonus 2 × 3 + 2 × 2 = 10.
        self.assertEqual(round(result.team, 1), 69.4)

    def test_a_missing_part_gives_its_weight_to_the_others_and_the_score_is_provisional(self):
        t = self.t
        ContributionPoint.objects.create(member=t.outsider, points=3, description="CFD help",
                                         occurred_on=date(2026, 10, 9), status=ContributionStatus.VALIDATED)
        result = self.month(t.outsider)
        self.assertEqual((result.delivery, result.presence, result.reliability), (None, None, None))
        self.assertEqual((result.team, result.final, result.provisional), (50.0, 50.0, True))


class RankingRulesTests(TestCase):
    def test_categories(self):
        cases = [(86, 60, "A"), (86, 59, "B"), (86, None, "B"), (70, None, "B"), (69.9, None, "C"),
                 (55, None, "C"), (40, None, "D"), (39.9, None, "E"), (None, None, "")]
        for score, load, expected in cases:
            self.assertEqual(scoring.category(score, load), expected, (score, load))

    def test_ranks_by_score_then_delivery_then_team_equal_rows_share(self):
        rows = [
            {"name": "a", "ranking_score": 80, "delivery": 70, "team": 50},
            {"name": "b", "ranking_score": 80, "delivery": 75, "team": 10},
            {"name": "c", "ranking_score": 80, "delivery": 75, "team": 10},
            {"name": "d", "ranking_score": 90, "delivery": None, "team": 0},
            {"name": "e", "ranking_score": None, "delivery": None, "team": 0},
        ]
        ranks = {row["name"]: row["rank"] for row in scoring.rank(rows)}
        self.assertEqual(ranks, {"d": 1, "b": 2, "c": 2, "a": 4, "e": None})

    def test_the_ranking_score_averages_the_last_three_calculable_months(self):
        t = build_ranking_team()
        for month, final, load in ((date(2026, 6, 1), 20, 10), (date(2026, 7, 1), 90, 70), (date(2026, 8, 1), 80, 50),
                                   (date(2026, 9, 1), None, None)):
            publication = RankingPublication.objects.create(month=month, published_at=at(month))
            MonthlyScore.objects.create(publication=publication, member=t.engineer, final=final, load=load)
        score, load = scoring.ranking_score(t.engineer.pk, OCTOBER, 60, None)
        self.assertEqual(score, (60 + 80 + 90) / 3)  # September is not calculable: June is too old
        self.assertEqual(load, 60)  # the loads of the same months: August 50, July 70


class RankingApiTests(RankingTestCase):
    def previous_month(self):
        return scoring.month_of(timezone.localdate()).previous()

    def test_each_member_sees_their_score_leaders_their_department_the_tm_everyone(self):
        t = self.t
        # Option B Strict Club-Wide Confidentiality: Regular Members and Dept Heads get 404 everywhere in /api/ranking/
        for unauthorized in (t.engineer, t.teammate, t.lead):
            self.assertEqual(self.send(unauthorized, "get", "/api/ranking/me/").status_code, 404, unauthorized.first_name)
            self.assertEqual(self.send(unauthorized, "get", "/api/ranking/rights/").status_code, 404, unauthorized.first_name)
            self.assertEqual(self.send(unauthorized, "get", "/api/ranking/months/2026-10/").status_code, 404, unauthorized.first_name)
            self.assertEqual(
                self.send(unauthorized, "get", f"/api/ranking/members/{t.engineer.id}/?month=2026-10").status_code,
                404,
                unauthorized.first_name,
            )

        # Authorized ranking viewers: Team Manager (4B, scoped to FS team) & Superuser/Admin (global)
        mine_tm = self.ok(t.tm, "get", "/api/ranking/me/")
        self.assertEqual(mine_tm["month"], scoring.month_of(timezone.localdate()).key)
        self.assertTrue(mine_tm["score"]["provisional"])
        self.assertEqual(mine_tm["history"], [])
        url = f"/api/ranking/members/{t.engineer.id}/?month=2026-10"
        for viewer in (t.tm, t.admin):
            self.assertEqual(self.ok(viewer, "get", url)["member"]["id"], t.engineer.id)
        rows_tm = self.ok(t.tm, "get", "/api/ranking/months/2026-10/")["rows"]
        # Decision 1: tm sees FS team members only (Engineer, Lead, Outsider, Teammate, Tm = 5; excludes Club Manager)
        self.assertEqual(len(rows_tm), 5)
        rows_admin = self.ok(t.admin, "get", "/api/ranking/months/2026-10/")["rows"]
        self.assertEqual(len(rows_admin), 6)
        self.assertEqual(self.ok(t.tm, "get", "/api/ranking/rights/")["publish"], True)
        self.assertEqual(self.ok(t.admin, "get", "/api/ranking/rights/")["publish"], True)

    def test_the_department_head_assesses_never_themself(self):
        t = self.t
        url = f"/api/ranking/members/{t.engineer.id}/assessment/"
        body = {"month": "2026-10", "communication_mark": 4, "workshop_mark": None, "workshop_na_reason": "Remote",
                "events_mark": 3, "excused_weeks": "1.0"}
        # Option B: Regular Members and Dept Heads get 404 on ranking assessments
        for unauthorized in (t.teammate, t.lead):
            self.assertEqual(self.send(unauthorized, "put", url, body).status_code, 404, unauthorized.first_name)
        data = self.ok(t.tm, "put", url, body)
        self.assertEqual(data["score"]["details"]["workshop"], {"mark": None, "na": "Remote", "score": None})
        assessment = MonthlyAssessment.objects.get(member=t.engineer, month=date(2026, 10, 1))
        self.assertEqual((assessment.communication_mark, assessment.assessed_by), (4, t.tm))
        self.ok(t.admin, "put", url, {**body, "communication_mark": 5})  # Superuser corrects
        self.assertEqual(MonthlyAssessment.objects.get(pk=assessment.pk).communication_mark, 5)
        own = f"/api/ranking/members/{t.tm.id}/assessment/"
        self.assertIn(self.send(t.tm, "put", own, body).status_code, (403, 404))
        self.assertEqual(self.send(t.tm, "put", url, {**body, "events_mark": 6}).status_code, 400)
        both = {**body, "workshop_mark": 2, "workshop_na_reason": "Remote"}
        self.assertEqual(self.send(t.tm, "put", url, both).status_code, 400)  # a mark or N/A, not both

    def test_contribution_points_proposed_then_decided_by_the_department_head(self):
        t = self.t
        body = {"member_id": t.engineer.id, "points": 2, "description": "Helped Aero with the CFD",
                "occurred_on": "2026-10-05"}
        # Option B: Regular Members and Dept Heads get 404 on /api/contributions/
        for unauthorized in (t.engineer, t.teammate, t.lead, t.outsider):
            self.assertEqual(self.send(unauthorized, "get", "/api/contributions/").status_code, 404, unauthorized.first_name)
            self.assertEqual(self.send(unauthorized, "post", "/api/contributions/", body).status_code, 404, unauthorized.first_name)
        # Team Manager enters contribution for own-team member -> directly validated
        direct = self.ok(t.tm, "post", "/api/contributions/", {**body, "points": 3}, status=201)
        self.assertEqual(direct["status"], ContributionStatus.VALIDATED)
        # Pending contribution proposed for review can be validated/rejected by Team Manager / Superuser
        pending = ContributionPoint.objects.create(
            member=t.engineer, points=2, description="Workshop help", occurred_on=date(2026, 10, 6),
            proposed_by=t.admin, status=ContributionStatus.PROPOSED,
        )
        self.assertEqual(self.ok(t.tm, "post", f"/api/contributions/{pending.id}/validate/")["status"],
                         ContributionStatus.VALIDATED)
        pending2 = ContributionPoint.objects.create(
            member=t.engineer, points=1, description="Duplicate", occurred_on=date(2026, 10, 7),
            proposed_by=t.admin, status=ContributionStatus.PROPOSED,
        )
        self.assertEqual(self.send(t.tm, "post", f"/api/contributions/{pending2.id}/reject/", {"note": ""}).status_code, 400)
        self.ok(t.tm, "post", f"/api/contributions/{pending2.id}/reject/", {"note": "Part of the member's own task"})
        self.assertEqual(self.send(t.tm, "post", "/api/contributions/", {**body, "points": 4}).status_code, 400)
        rows = self.ok(t.tm, "get", "/api/contributions/?status=proposed")["results"]
        self.assertEqual(rows, [])

    def test_the_team_manager_publishes_a_past_month_and_the_members_are_told(self):
        t = self.t
        month = self.previous_month()
        ContributionPoint.objects.create(member=t.engineer, points=3, description="Help", occurred_on=month.first,
                                         status=ContributionStatus.VALIDATED)
        current = scoring.month_of(timezone.localdate()).key
        self.assertEqual(self.send(t.tm, "post", f"/api/ranking/months/{current}/publish/").status_code, 400)
        url = f"/api/ranking/months/{month.key}/publish/"
        # Option B: unauthorized members get 404 (stealth)
        for member in (t.engineer, t.lead):
            self.assertEqual(self.send(member, "post", url).status_code, 404)
        data = self.ok(t.tm, "post", url)
        self.assertIsNotNone(data["published_at"])
        score = MonthlyScore.objects.get(member=t.engineer, publication__month=month.first)
        self.assertEqual((score.final, score.category, score.rank), (50.0, "D", 1))
        self.assertEqual(MonthlyScore.objects.filter(publication__month=month.first).count(), 6)
        # Option B: RANKING_PUBLISHED notification is NEVER sent to regular members or dept heads
        told_names = set(Notification.objects.filter(kind=Kind.RANKING_PUBLISHED).values_list("member__first_name", flat=True))
        self.assertNotIn("Engineer", told_names)
        self.assertNotIn("Lead", told_names)
        self.assertNotIn("Teammate", told_names)
        # What changes after the publication does not change the scores shown, until the month is published again.
        ContributionPoint.objects.create(member=t.engineer, points=3, description="More help", occurred_on=month.first,
                                         status=ContributionStatus.VALIDATED)
        shown = {row["member"]["id"]: row for row in self.ok(t.tm, "get", f"/api/ranking/months/{month.key}/")["rows"]}
        self.assertEqual((shown[t.engineer.id]["final"], shown[t.engineer.id]["rank"]), (50.0, 1))
        self.ok(t.tm, "post", url)  # published again: replaced, not doubled
        self.assertEqual(MonthlyScore.objects.get(member=t.engineer, publication__month=month.first).final, 100.0)
        MonthlyScore.objects.filter(member=t.engineer).update(final=50.0, category="D")
        self.assertEqual(MonthlyScore.objects.filter(publication__month=month.first).count(), 6)
        # Authorized viewer inspects member score; regular member still gets 404
        self.assertEqual(self.send(t.engineer, "get", "/api/ranking/me/").status_code, 404)
        detail = self.ok(t.tm, "get", f"/api/ranking/members/{t.engineer.id}/?month={month.key}")
        self.assertEqual((detail["score"]["final"], detail["score"]["category"]), (50.0, "D"))

    def test_a_month_published_when_tasks_were_scored_keeps_its_scores_for_good(self):
        t = self.t
        month = self.previous_month()
        publication = RankingPublication.objects.create(
            month=month.first, published_at=timezone.now(), published_by=t.tm, basis=ScoreBasis.TASKS
        )
        details = {
            "tasks": [{"id": 7, "title": "Old task", "points": 3, "quality": 5, "timing": 1.1, "not_delivered": False}],
            "delivered_points": 3.0, "reference_load": 1.9, "weeks_in_progress": 4, "weeks_updated": 2,
            "update_rate": 50.0, "communication_mark": 4, "communication_cap": 5, "late_blockers": 0,
            "contribution_points": 0, "workshop": {"mark": 4, "score": 80}, "events": {"mark": 3, "score": 60},
            "logistics_mark": None, "effort_mark": None,
        }
        kept = MonthlyScore.objects.create(
            publication=publication, member=t.engineer, delivery=91.2, performance=88.0, load=98.7, presence=75.0,
            reliability=65.0, team=70.0, final=81.7, ranking_score=80.1, category="B", rank=1, details=details,
        )
        self.work(t.engineer, 5, month.first, month.first + timedelta(days=9), quality=1,
                  submitted=month.first + timedelta(days=9), validated=month.first + timedelta(days=10))

        table = self.ok(t.tm, "get", f"/api/ranking/months/{month.key}/")
        self.assertEqual((table["closed"], table["permissions"]["publish"]), (True, False))
        self.assertEqual([(row["final"], row["delivery"], row["rank"]) for row in table["rows"]], [(81.7, 91.2, 1)])
        shown = self.ok(t.tm, "get", f"/api/ranking/members/{t.engineer.id}/?month={month.key}")
        self.assertEqual((shown["score"]["final"], shown["score"]["category"]), (81.7, "B"))
        self.assertEqual((shown["score"]["details"]["tasks"][0]["title"], shown["score"]["details"]["deliverables"]),
                         ("Old task", []))
        self.assertFalse(shown["permissions"]["assess"])

        assessment = f"/api/ranking/members/{t.engineer.id}/assessment/"
        self.assertEqual(self.send(t.tm, "put", assessment, {"month": month.key, "events_mark": 1}).status_code, 400)
        for publisher in (t.tm, t.admin):
            self.assertEqual(self.send(publisher, "post", f"/api/ranking/months/{month.key}/publish/").status_code, 400)
        kept.refresh_from_db()
        self.assertEqual((kept.final, kept.details), (81.7, details))
        # Somebody who was not in that ranking has no score there.
        other = self.ok(t.tm, "get", f"/api/ranking/members/{t.teammate.id}/?month={month.key}")
        self.assertIsNone(other["score"]["final"])

    def test_the_table_counts_the_work_waiting_for_a_quality_mark(self):
        t = self.t
        self.work([t.engineer, t.teammate], 2, date(2026, 10, 1), date(2026, 10, 15), submitted=date(2026, 10, 15),
                  validated=date(2026, 10, 16))
        self.assertEqual(self.ok(t.tm, "get", "/api/ranking/months/2026-10/")["missing_quality"], 1)

    def test_the_team_manager_is_reminded_once_in_the_first_week_to_publish_the_last_month(self):
        from apps.communication import notify

        november = date(2026, 11, 1)
        self.assertEqual(notify.ranking_reminders(november + timedelta(days=9)), 0)  # after the first week
        with self.captureOnCommitCallbacks(execute=True):
            created = notify.ranking_reminders(november + timedelta(days=1))
        self.assertGreaterEqual(created, 1)
        self.assertEqual(notify.ranking_reminders(november + timedelta(days=2)), 0)  # once
        reminded = set(Notification.objects.filter(kind=Kind.RANKING_TO_PUBLISH).values_list("member__first_name", flat=True))
        self.assertIn("Tm", reminded)
        self.assertNotIn("Engineer", reminded)
        self.assertNotIn("Lead", reminded)
        self.assertEqual(len(mail.outbox), created)
        RankingPublication.objects.create(month=november, published_at=timezone.now())
        self.assertEqual(notify.ranking_reminders(date(2026, 12, 3)), 0)  # November is published
        out = StringIO()
        call_command("send_deadline_reminders", stdout=out)
        self.assertIn("Ranking reminders:", out.getvalue())
