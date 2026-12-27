"""Who hears of what in the work module, in the app and by e-mail, and only once for each action."""

from datetime import date, timedelta

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.communication.alerts import run_deliverable_alerts
from apps.communication.guards import contains_forbidden_ranking_terms
from apps.communication.models import Notification, NotificationLog

from ..models import (
    Assignment, Blocker, BlockerValidation, Deliverable, DeliverableComment, ProposalStatus, Submission, WorkOrder,
)
from .fixtures import build, official_deliverable
from .test_workflows import EVIDENCE, Api

TODAY = date(2026, 6, 10)
EMAIL = {"EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend", "REMINDER_DAYS_BEFORE": [3, 1],
         "DELIVERABLE_LATE_MAX_WARNINGS": 5}


class Told(Api):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    def setUp(self):
        cache.clear()
        self.last = 0
        self.names = {getattr(self.t, name).pk: name for name in (
            "admin", "lead", "engineer", "engineer2", "teammate", "aero_lead")}
        self.names[self.t.ev.project_manager_id] = "manager"

    def told(self, change):
        """What `change` sends: in the app, (who, event) in order, and the e-mail addresses it writes to."""
        self.last = max(Notification.objects.values_list("pk", flat=True), default=0)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.result = change()
        self.new = list(Notification.objects.filter(pk__gt=self.last).select_related("member"))
        for message in mail.outbox:
            self.assertNotIn("points", message.subject.lower())
        emails = [address for message in mail.outbox for address in message.to]
        by_email = {member.email: name for member in {row.member for row in self.new}
                    for name in [self.names.get(member.pk, member.email)]}
        app = sorted((self.names.get(row.member_id, row.member.email), row.data.get("event", row.kind)) for row in self.new)
        return app, sorted(by_email[address] for address in emails)

    def small_job(self, author, person, **data):
        return self.call(author, "post", "work-orders/small-job/", {
            "title": "Sensor bracket", "project": self.t.ev.pk, "department": self.t.electronics.pk,
            "person": person.pk, "start_date": "2026-06-01", "deadline": "2026-06-20", "acceptance_criteria": "It fits",
            **data,
        }, 201).json()

    def running_job(self):
        job = self.small_job(self.t.lead, self.t.engineer)
        item = Deliverable.objects.get(work_order=job["id"])
        self.call(self.t.engineer, "post", f"deliverables/{item.pk}/start/", None, 200)
        return item

    def submit(self, item, **data):
        return self.call(self.t.engineer, "post", f"deliverables/{item.pk}/submit/", {"evidence": EVIDENCE, **data}, 201)

    def review(self, **data):
        submission = Submission.objects.latest("pk")
        return self.call(self.t.lead, "post", f"submissions/{submission.pk}/review/", data, 201)

    def block(self, item, **data):
        return self.call(self.t.engineer, "post", "blockers/", {
            "deliverable": item.pk, "description": "The supplier has no more bolts", "severity": "high",
            "impact": "full", "origin": "resource", **data,
        }, 201).json()


@override_settings(**EMAIL)
class WorkEventTests(Told, APITestCase):
    def test_a_small_job_tells_its_person_once(self):
        t = self.t
        self.assertEqual(self.told(lambda: self.small_job(t.lead, t.engineer)),
                         ([("engineer", "deliverable_assigned")], ["engineer"]))
        self.assertIn("Sensor bracket", mail.outbox[0].subject)
        self.assertIn(f"/work/deliverables/{self.new[0].related_entity_id}", mail.outbox[0].body)
        self.assertEqual(NotificationLog.objects.latest("pk").event_type, "deliverable_assigned")

    def test_a_proposed_small_job_then_its_approval(self):
        t = self.t
        self.assertEqual(self.told(lambda: self.small_job(t.engineer, t.engineer2)),
                         ([("lead", "wo_proposed")], ["lead"]))
        url = f"work-orders/{self.result['id']}/approve/"
        self.assertEqual(self.told(lambda: self.call(t.lead, "post", url, {}, 200)),
                         ([("engineer", "wo_proposal_approved"), ("engineer2", "deliverable_assigned")], ["engineer2"]))
        # Proposed for oneself: one message, not two.
        own = self.small_job(t.engineer, t.engineer)
        self.assertEqual(self.told(lambda: self.call(t.lead, "post", f"work-orders/{own['id']}/approve/", {}, 200)),
                         ([("engineer", "deliverable_assigned")], ["engineer"]))

    def test_a_rejected_proposal_says_why(self):
        t = self.t
        job = self.small_job(t.engineer, t.engineer)
        told = self.told(lambda: self.call(t.lead, "post", f"work-orders/{job['id']}/reject/",
                                           {"note": "Already done by Aero"}, 200))
        self.assertEqual(told, ([("engineer", "wo_proposal_rejected")], ["engineer"]))
        self.assertEqual(self.new[0].data["excerpt"], "Already done by Aero")
        self.assertIn("Already done by Aero", mail.outbox[0].body)

    def test_a_proposed_deliverable(self):
        t = self.t
        work_order, _items = self.active_plan()
        propose = {"work_order": work_order["id"], "title": "Spare part", "start_date": "2026-06-01",
                   "original_deadline": "2026-06-20", "acceptance_criteria": "ok"}
        told = self.told(lambda: self.call(t.engineer, "post", "deliverables/", propose, 201).json())
        self.assertEqual(told, ([("lead", "deliverable_proposed")], ["lead"]))
        url = f"deliverables/{self.result['id']}/reject/"
        self.assertEqual(self.told(lambda: self.call(t.lead, "post", url, {"note": "Not now"}, 200)),
                         ([("engineer", "deliverable_proposal_rejected")], ["engineer"]))

    def test_the_coordinator_of_a_work_order(self):
        t = self.t
        told = self.told(lambda: self.work_order(coordinator=t.engineer2.pk))
        self.assertEqual(told, ([("engineer2", "wo_assigned")], ["engineer2"]))

    def test_from_submission_to_validation(self):
        item = self.running_job()
        url = f"deliverables/{item.pk}/progress/"
        # The submission that follows says it.
        self.assertEqual(self.told(lambda: self.call(self.t.engineer, "post", url, {"progress": 100}, 200)), ([], []))
        # The Head and the project manager may both review it.
        self.assertEqual(self.told(lambda: self.submit(item)), (
            [("lead", "deliverable_submitted"), ("manager", "deliverable_submitted")], ["lead", "manager"]))
        told = self.told(lambda: self.review(decision="revision_requested", severity="minor",
                                             issues_summary="L'axe touche les points d'ancrage"))
        self.assertEqual(told, ([("engineer", "deliverable_revision_requested")], ["engineer"]))
        # "points" there is a word of the reviewer, about the part: the confidentiality guard lets it through.
        self.assertIn("L'axe touche les points d'ancrage", mail.outbox[0].body)
        self.assertNotIn("minor", mail.outbox[0].body)
        self.submit(item)
        # The only Deliverable of its Work Order, with a blocker still open: still one message.
        self.block(item)
        self.assertEqual(self.told(lambda: self.review(decision="validated")),
                         ([("engineer", "deliverable_validated")], []))
        self.assertEqual(Blocker.objects.get().status, "resolved")

    def test_a_submission_always_reaches_somebody_who_may_review_it(self):
        t = self.t
        item = self.running_job()
        for member in (t.lead, t.manager):
            Assignment.objects.create(deliverable=item, member=member)  # contributes: may not review
        app, emails = self.told(lambda: self.submit(item))
        self.assertTrue(app)
        self.assertFalse({"lead", "manager"} & {name for name, _event in app})
        self.assertEqual(len(emails), len(app))

    def test_cancelling_a_work_order_tells_each_person_once(self):
        t = self.t
        work_order, items = self.active_plan((50, 50), members=[t.engineer, t.engineer2])
        blocker = self.block(Deliverable.objects.get(pk=items[0]["id"]))
        self.call(t.lead, "patch", f"blockers/{blocker['id']}/", {"resolver": t.teammate.pk}, 200)
        url = f"work-orders/{work_order['id']}/cancel/"
        told = self.told(lambda: self.call(t.lead, "post", url, {"reason": "Dropped"}, 200))
        self.assertEqual(told, ([("engineer", "wo_cancelled"), ("engineer2", "wo_cancelled"),
                                 ("teammate", "blocker_cancelled")], []))
        self.assertNotIn("excerpt", next(row for row in self.new if row.member_id == t.teammate.pk).data)

    def test_a_blocker_from_report_to_resolution(self):
        t = self.t
        item = self.running_job()
        Assignment.objects.create(deliverable=item, member=t.teammate)
        told = self.told(lambda: self.block(item))
        self.assertEqual(told, ([("lead", "blocker_reported")], ["lead"]))
        self.assertIn("no more bolts", mail.outbox[0].body)
        url = f"blockers/{self.result['id']}/"
        told = self.told(lambda: self.call(t.lead, "patch", url, {"resolver": t.engineer2.pk}, 200))
        self.assertEqual(told, ([("engineer2", "blocker_assigned")], ["engineer2"]))
        self.assertEqual(self.told(lambda: self.call(t.lead, "patch", url, {"resolver": t.engineer2.pk}, 200)), ([], []))
        told = self.told(lambda: self.call(t.lead, "post", url + "validate-impact/", {"impact_confirmed": True}, 200))
        self.assertEqual(told, ([("engineer", "blocker_confirmed"), ("teammate", "blocker_confirmed")], []))
        # Whose work it stopped, who reported it, and the Head who confirmed it.
        told = self.told(lambda: self.call(t.engineer2, "post", url + "resolve/", {"note": "Bought elsewhere"}, 200))
        self.assertEqual(told, ([(name, "blocker_resolved") for name in ("engineer", "lead", "teammate")], []))
        self.assertEqual(self.new[0].data["excerpt"], "Bought elsewhere")

    def test_a_blocker_confirmed_with_extra_days_or_cancelled(self):
        t = self.t
        item = self.running_job()
        first = self.block(item)
        # Reported by somebody since taken off the Deliverable.
        Assignment.objects.filter(deliverable=item).update(member=t.teammate)
        told = self.told(lambda: self.call(t.lead, "post", f"blockers/{first['id']}/validate-impact/",
                                           {"impact_confirmed": True, "relief_approved": True, "relief_days": 3}, 200))
        self.assertEqual(told, ([("engineer", "blocker_confirmed"), ("teammate", "relief_approved")], []))
        told = self.told(lambda: self.call(t.lead, "post", f"blockers/{first['id']}/cancel/", {"reason": "A mistake"}, 200))
        self.assertEqual(told, ([("engineer", "blocker_cancelled"), ("teammate", "blocker_cancelled")], []))

    def test_an_email_turned_off_stays_in_the_app(self):
        self.t.engineer.muted_email_topics = ["tasks"]
        self.t.engineer.save()
        self.assertEqual(self.told(lambda: self.small_job(self.t.lead, self.t.engineer)),
                         ([("engineer", "deliverable_assigned")], []))

    def test_the_three_languages_and_nothing_confidential(self):
        for language, words in (("fr", "vous affecte"), ("en", "assigned you"), ("ar", "كلّفك")):
            self.t.engineer.language = language
            self.t.engineer.save()
            self.told(lambda: self.small_job(self.t.lead, self.t.engineer))
            body = mail.outbox[0].body
            self.assertIn(words, body)
            self.assertNotIn("%(", body)
            self.assertEqual(contains_forbidden_ranking_terms(body), [])


@override_settings(**EMAIL)
class CommentTests(Told, APITestCase):
    def test_comments_are_read_by_all_and_deleted_by_their_author(self):
        t = self.t
        item = self.running_job()
        WorkOrder.objects.filter(pk=item.work_order_id).update(coordinator=t.engineer2)
        url = f"deliverables/{item.pk}/comments/"
        told = self.told(lambda: self.call(t.teammate, "post", url, {"content": "Which bolts?"}, 201).json())
        self.assertEqual(told, ([(name, "deliverable_commented") for name in ("engineer", "engineer2", "lead")], []))
        self.assertEqual(self.new[0].data["excerpt"], "Which bolts?")
        comment = self.result
        self.assertTrue(comment["can_delete"])
        seen = self.call(t.engineer, "get", url, expect=200).json()
        self.assertEqual([(row["content"], row["can_delete"]) for row in seen], [("Which bolts?", False)])
        self.call(t.engineer, "delete", f"{url}{comment['id']}/", expect=403)
        self.call(t.teammate, "delete", f"{url}{comment['id']}/", expect=204)
        self.assertFalse(DeliverableComment.objects.exists())

    def test_an_empty_comment_or_a_proposal_one_does_not_see(self):
        t = self.t
        item = self.running_job()
        self.call(t.teammate, "post", f"deliverables/{item.pk}/comments/", {"content": "  "}, 400)
        self.call(t.teammate, "post", f"deliverables/{item.pk}/comments/", {"content": "x" * 5001}, 400)
        Deliverable.objects.filter(pk=item.pk).update(
            proposal_status=ProposalStatus.PENDING_REVIEW, proposed_by=t.engineer, status="draft"
        )
        self.call(t.teammate, "get", f"deliverables/{item.pk}/comments/", expect=404)
        self.call(t.teammate, "post", f"deliverables/{item.pk}/comments/", {"content": "Hello"}, 404)

    def test_a_comment_of_another_deliverable_is_not_found(self):
        t = self.t
        item, other = self.running_job(), self.running_job()
        comment = self.call(t.engineer, "post", f"deliverables/{item.pk}/comments/", {"content": "Hello"}, 201).json()
        self.call(t.engineer, "delete", f"deliverables/{other.pk}/comments/{comment['id']}/", expect=404)


@override_settings(**EMAIL)
class DeadlineTests(Told, APITestCase):
    def item(self, days, people=None, **fields):
        people = [self.t.engineer] if people is None else people
        return official_deliverable(self.t.ev, self.t.electronics, "Harness", people=people,
                                    original_deadline=TODAY + timedelta(days=days), **fields)

    def alerts(self, after=0):
        return self.told(lambda: run_deliverable_alerts(today=TODAY + timedelta(days=after)))

    def test_late_work_tells_the_leaders_once_and_the_members_five_days(self):
        t = self.t
        self.item(-1, [t.engineer, t.engineer2, t.teammate])
        everybody = ["engineer", "engineer2", "lead", "manager", "teammate"]
        self.assertEqual(self.alerts(), ([(name, "deliverable_late") for name in everybody], everybody))
        self.assertEqual(self.alerts(), ([], []))  # run twice the same day
        for day in range(1, 14):
            self.alerts(day)
        counts = {name: Notification.objects.filter(member=member, kind="deliverable_late").count()
                  for name, member in (("engineer", t.engineer), ("lead", t.lead), ("manager", t.ev.project_manager))}
        self.assertEqual(counts, {"engineer": 5, "lead": 1, "manager": 1})

    def test_a_reminder_catches_up_a_missed_day(self):
        self.item(3)
        reminder = ([("engineer", "deliverable_reminder")], ["engineer"])
        self.assertEqual([self.alerts(1), self.alerts(1), self.alerts(2)], [reminder, ([], []), reminder])
        self.assertEqual(self.alerts(3), ([], []))
        self.item(0)
        self.assertEqual(self.alerts(), reminder)
        self.assertIn("aujourd'hui", mail.outbox[0].subject)

    def test_nothing_once_submitted_or_stopped_by_a_confirmed_blocker(self):
        self.item(-1, status="submitted")
        stopped = self.item(-1)
        blocker = Blocker.objects.create(deliverable=stopped, work_order=stopped.work_order, severity="high",
                                         impact="full", description="No parts", reported_by=self.t.engineer)
        verdict = BlockerValidation.objects.create(blocker=blocker, impact_confirmed=True)
        self.assertEqual(self.alerts(), ([], []))
        verdict.impact_confirmed = False
        verdict.save()
        self.assertEqual(len(self.alerts()[0]), 3)

    def test_a_draft_or_work_without_anybody_tells_the_leaders_only(self):
        self.item(-1, [])
        self.assertEqual(self.alerts(), ([("lead", "deliverable_late")], ["lead"]))
        self.assertEqual(self.new[0].data["issue"], "unassigned")
        self.assertIn("Personne n'y est affecté", mail.outbox[0].body)
        self.item(3, status="draft")
        self.assertEqual(self.alerts(), ([("lead", "deliverable_reminder")], ["lead"]))
        self.assertEqual(self.new[0].data["issue"], "draft")

    def test_a_deadline_that_moves_starts_again(self):
        item = self.item(-1)
        for day in range(6):
            self.alerts(day)
        self.assertEqual(self.alerts(6), ([], []))
        Deliverable.objects.filter(pk=item.pk).update(effective_deadline=TODAY + timedelta(days=6))
        self.assertEqual([name for name, _kind in self.alerts(7)[0]], ["engineer", "lead", "manager"])

    def test_somebody_with_two_parts_hears_once(self):
        self.t.ev.project_manager = self.t.lead
        self.t.ev.save()
        self.item(-1, [self.t.lead])
        self.assertEqual(self.alerts(), ([("lead", "deliverable_late")], ["lead"]))
