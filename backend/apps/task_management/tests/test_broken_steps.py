"""Steps that used to leave work stuck or figures wrong: finished work at 0 %, relief approved without effect,
activated work nobody could start, rejected proposals nobody could correct, and a project's list of departments."""

from datetime import timedelta
from importlib import import_module

from django.apps import apps as django_apps
from rest_framework.test import APITestCase

from apps.projects.models import Project

from ..models import ActivityLog, Deliverable, DeliverableProposal, Submission, WorkOrder
from .fixtures import build
from .test_workflows import DEADLINE, EVIDENCE, Api


class BrokenStepsTests(Api, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    def draft_plan(self, **deliverable):
        """An approved plan, not active yet, with one Deliverable assigned to `engineer`."""
        work_order = self.work_order(project=self.t.ev.pk)
        self.call(self.t.lead, "patch", f"work-orders/{work_order['id']}/", {"budget_tier": 3}, 200)
        item = self.deliverable(work_order, **{"member_ids": [self.t.engineer.pk], **deliverable})
        self.call(self.t.lead, "post", f"work-orders/{work_order['id']}/weights/",
                  {"weights": {str(item["id"]): "100"}}, 200)
        return work_order, item

    def activate(self, work_order):
        self.call(self.t.lead, "post", f"work-orders/{work_order['id']}/activate/", None, 200)

    def test_validated_work_is_at_100_percent(self):
        work_order, item = self.draft_plan()
        self.activate(work_order)
        self.call(self.t.engineer, "post", f"deliverables/{item['id']}/start/", None, 200)
        self.call(self.t.engineer, "post", f"deliverables/{item['id']}/submit/", {"evidence": EVIDENCE}, 201)
        self.call(self.t.lead, "post", f"submissions/{Submission.objects.get().pk}/review/",
                  {"decision": "validated"}, 201)
        self.assertEqual(Deliverable.objects.get(pk=item["id"]).progress, 100)
        detail = self.call(self.t.lead, "get", f"work-orders/{work_order['id']}/", expect=200).json()
        self.assertEqual((detail["status"], detail["progress"]), ("completed", 100))

    def test_activation_makes_the_complete_deliverables_ready(self):
        work_order, item = self.draft_plan()
        self.activate(work_order)
        self.call(self.t.engineer, "post", f"deliverables/{item['id']}/start/", None, 200)

    def test_activation_leaves_an_incomplete_deliverable_as_a_draft(self):
        work_order, item = self.draft_plan(member_ids=[])
        self.activate(work_order)
        self.assertEqual(Deliverable.objects.get(pk=item["id"]).status, "draft")
        self.call(self.t.lead, "post", f"deliverables/{item['id']}/mark-ready/", None, 400)
        self.call(self.t.lead, "post", f"deliverables/{item['id']}/assign/", {"member": self.t.engineer.pk})
        self.call(self.t.lead, "post", f"deliverables/{item['id']}/mark-ready/", None, 200)
        self.call(self.t.lead, "post", f"deliverables/{item['id']}/mark-ready/", None, 200)  # twice changes nothing

    def blocker(self, item, **data):
        return self.call(self.t.engineer, "post", "blockers/", {
            "deliverable": item["id"], "severity": "high", "impact": "full", "description": "Supplier late", **data,
        }, 201).json()

    def confirm(self, blocker, expect=200, **data):
        return self.call(self.t.lead, "post", f"blockers/{blocker['id']}/validate-impact/",
                         {"impact_confirmed": True, **data}, expect)

    def test_relief_approved_with_the_impact_moves_the_deadline(self):
        _, (item,) = self.active_plan()
        first = self.blocker(item)
        self.confirm(first, 400, relief_approved=True, relief_days=0)
        self.confirm(first, relief_approved=True, relief_days=10)
        saved = Deliverable.objects.get(pk=item["id"])
        self.assertEqual((saved.relief_days, saved.effective_deadline), (10, DEADLINE + timedelta(days=10)))
        self.assertEqual(saved.original_deadline, DEADLINE)
        # A second blocker of the same days adds nothing: the days count once.
        self.confirm(self.blocker(item), relief_approved=True, relief_days=4)
        self.assertEqual(Deliverable.objects.get(pk=item["id"]).relief_days, 10)

    def test_no_relief_unless_it_is_approved(self):
        _, (item,) = self.active_plan()
        self.confirm(self.blocker(item))
        self.confirm(self.blocker(item), impact_confirmed=False, relief_approved=True, relief_days=5)
        saved = Deliverable.objects.get(pk=item["id"])
        self.assertEqual((saved.relief_days, saved.relief_intervals.count()), (0, 0))

    def test_a_rejected_work_order_is_corrected_and_sent_again_by_its_author(self):
        t = self.t
        url = f"work-orders/{self.work_order(t.engineer)['id']}/"
        rejected = self.call(t.lead, "post", url + "reject/", {"note": "too vague"}, 200).json()
        self.assertFalse(rejected["rights"]["edit"])  # the Head's answer is given: the author corrects it
        self.call(t.lead, "patch", url, {"title": "x"}, 403)
        self.call(t.lead, "post", url + "submit-proposal/", None, 400)
        rights = self.call(t.engineer, "get", url, expect=200).json()["rights"]
        self.assertEqual((rights["edit"], rights["submit_proposal"]), (True, True))
        self.call(t.engineer, "patch", url, {"title": "Upright, front left"}, 200)
        again = self.call(t.engineer, "post", url + "submit-proposal/", None, 200).json()
        self.assertEqual((again["proposal_status"], again["proposal_note"]), ("pending_review", ""))
        self.assertTrue(ActivityLog.objects.filter(action="rejected", reason="too vague").exists())
        approved = self.call(t.lead, "post", url + "approve/", {}, 200).json()
        self.assertEqual((approved["proposal_status"], approved["title"]), ("approved", "Upright, front left"))

    def test_a_rejected_deliverable_is_corrected_and_sent_again_by_its_author(self):
        t = self.t
        work_order = self.work_order()
        url = f"deliverables/{self.deliverable(work_order, t.engineer, title='Cover')['id']}/"
        self.call(t.lead, "post", url + "reject/", {"note": "no criteria"}, 200)
        self.call(t.lead, "patch", url, {"title": "x"}, 403)
        self.call(t.engineer, "patch", url, {"title": "Aero cover"}, 200)
        self.call(t.engineer, "post", url + "submit-proposal/", None, 200)
        proposal = DeliverableProposal.objects.get()
        self.assertEqual((proposal.status, proposal.proposed_title, proposal.decision_note),
                         ("pending_review", "Aero cover", ""))
        self.call(t.lead, "post", url + "approve/", {}, 200)

    def test_nothing_is_sent_again_to_a_cancelled_work_order(self):
        work_order = self.work_order()
        url = f"deliverables/{self.deliverable(work_order, self.t.engineer)['id']}/"
        self.call(self.t.lead, "post", url + "reject/", {"note": "no"}, 200)
        self.call(self.t.lead, "post", f"work-orders/{work_order['id']}/cancel/", {"reason": "stopped"}, 200)
        self.assertFalse(self.call(self.t.engineer, "get", url, expect=200).json()["rights"]["submit_proposal"])
        self.call(self.t.engineer, "post", url + "submit-proposal/", None, 400)

    def test_the_department_joins_the_project_own_list(self):
        self.work_order(project=self.t.ev.pk)
        self.assertIn(self.t.electronics, Project.objects.get(pk=self.t.ev.pk).departments.all())

    def test_the_migration_repairs_the_earlier_records(self):
        work_order, item = self.draft_plan()
        self.t.ev.departments.clear()
        Deliverable.objects.filter(pk=item["id"]).update(status="validated", progress=0)
        self.work_order(self.t.engineer, project=self.t.ic.pk)  # only proposed
        name = "apps.task_management.migrations.0004_validated_progress_and_project_departments"
        import_module(name).repair(django_apps, None)
        self.assertEqual(Deliverable.objects.get(pk=item["id"]).progress, 100)
        self.assertEqual(list(self.t.ev.departments.all()), [self.t.electronics])
        self.assertFalse(self.t.ic.departments.exists())
        self.assertTrue(WorkOrder.objects.filter(pk=work_order["id"]).exists())
