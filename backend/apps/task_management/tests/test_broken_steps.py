"""Steps that used to leave work stuck or figures wrong: finished work at 0 %, relief approved without effect,
activated work nobody could start, rejected proposals nobody could correct, and a project's list of departments."""

from datetime import timedelta
from importlib import import_module

from django.apps import apps as django_apps
from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.projects.models import Project

from ..models import (
    ActivityLog, Blocker, Deliverable, DeliverableProposal, DependencyLink, Submission, WorkOrder,
)
from .fixtures import build
from .test_workflows import DEADLINE, EVIDENCE, Api


class BrokenStepsTests(Api, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    def setUp(self):
        cache.clear()  # the limit of requests per minute, shared by these tests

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

    def test_a_refused_weight_leaves_nothing_behind(self):
        t = self.t
        work_order, item = self.draft_plan()  # its only Deliverable already weighs 100 %
        body = {"work_order": work_order["id"], "title": "One more", "weight": "4", "member_ids": [t.engineer.pk]}
        self.assertIn("104", str(self.call(t.lead, "post", "deliverables/", body, 400).json()))
        self.assertEqual(Deliverable.objects.count(), 1)
        self.call(t.lead, "post", "deliverables/", {**body, "weight": "0"}, 201)
        # Editing: a refused detail does not keep the new weight either.
        url = f"deliverables/{item['id']}/"
        self.call(t.lead, "patch", url, {"weight": "60", "original_deadline": "2000-01-01"}, 400)
        self.assertEqual(Deliverable.objects.get(pk=item["id"]).weight, 100)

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

    def finish(self, item):
        self.call(self.t.engineer, "post", f"deliverables/{item['id']}/start/", None, 200)
        self.call(self.t.engineer, "post", f"deliverables/{item['id']}/submit/", {"evidence": EVIDENCE}, 201)
        self.call(self.t.lead, "post", f"submissions/{Submission.objects.latest('pk').pk}/review/",
                  {"decision": "validated"}, 201)

    def test_validated_work_is_no_longer_blocked(self):
        _, (item,) = self.active_plan()
        blocker = self.blocker(item)
        self.finish(item)
        self.assertEqual(Deliverable.objects.get(pk=item["id"]).execution_state, "normal")
        saved = Blocker.objects.get(pk=blocker["id"])
        self.assertEqual((saved.status, saved.resolved_by), ("resolved", self.t.lead))
        self.assertIn("validated", saved.resolution.resolution_note)
        self.confirm(blocker, relief_approved=True, relief_days=2)  # its impact was real: still confirmed
        self.call(self.t.engineer, "post", "blockers/", {
            "deliverable": item["id"], "severity": "high", "impact": "full", "description": "Late",
        }, 400)

    def test_cancelled_work_is_no_longer_blocked(self):
        work_order, (one, two) = self.active_plan(weights=(50, 50))
        first, second = self.blocker(one), self.blocker(two)
        self.call(self.t.lead, "post", f"deliverables/{one['id']}/cancel/", {"reason": "dropped"}, 200)
        self.assertEqual(Blocker.objects.get(pk=first["id"]).status, "cancelled")
        self.assertEqual(Blocker.objects.get(pk=second["id"]).status, "open")
        self.call(self.t.lead, "post", f"work-orders/{work_order['id']}/cancel/", {"reason": "stopped"}, 200)
        self.assertEqual(Blocker.objects.get(pk=second["id"]).status, "cancelled")
        self.assertEqual(set(Deliverable.objects.values_list("execution_state", flat=True)), {"normal"})

    def test_a_cancelled_blocker_gives_no_relief(self):
        _, (item,) = self.active_plan()
        claim = {"needed_at": "2026-06-10", "waiting_started_at": "2026-06-10", "impact_description": "late",
                 "team_ready": True, "directly_prevented": True}
        confirmed, unconfirmed = self.blocker(item), self.blocker(item)
        self.confirm(confirmed)
        url = f"deliverables/{item['id']}/relief/"
        self.call(self.t.engineer, "post", url, {**claim, "blocker": confirmed["id"]}, 201)
        for blocker in (confirmed, unconfirmed):
            self.call(self.t.lead, "post", f"blockers/{blocker['id']}/cancel/", {"reason": "a mistake"}, 200)
        self.confirm(unconfirmed, 400, relief_approved=True, relief_days=5)
        self.assertFalse(self.call(self.t.lead, "get", f"blockers/{unconfirmed['id']}/", expect=200)
                         .json()["rights"]["validate_impact"])
        self.call(self.t.engineer, "post", url, {**claim, "blocker": confirmed["id"]}, 400)
        saved = Deliverable.objects.get(pk=item["id"])
        self.call(self.t.lead, "post", f"relief/{saved.relief_intervals.get().pk}/decide/",
                  {"approve": True, "approved_start": "2026-06-10", "approved_end": "2026-06-16"}, 400)
        self.assertEqual(saved.relief_days, 0)

    def change(self, link, condition):
        proposal = self.call(self.t.engineer, "post", "dependency-proposals/", {
            "action": "change", "dependency_link": link["id"], "link_type": "blocks", "release_condition": condition,
            "reason": "needs the final version",
        }, 201).json()
        self.call(self.t.lead, "post", f"dependency-proposals/{proposal['id']}/approve/", {}, 200)

    def test_a_stricter_condition_is_awaited_again(self):
        _, (first, second) = self.active_plan(weights=(50, 50))
        link = self.call(self.t.lead, "post", "dependencies/", {
            "prerequisite": first["id"], "dependent": second["id"], "release_condition": "submitted"}, 201).json()

        def state():
            return Deliverable.objects.get(pk=second["id"]).dep_state

        self.call(self.t.engineer, "post", f"deliverables/{first['id']}/start/", None, 200)
        self.call(self.t.engineer, "post", f"deliverables/{first['id']}/submit/", {"evidence": EVIDENCE}, 201)
        self.assertEqual(state(), "released")
        released_at = DependencyLink.objects.get().released_at
        self.change(link, "submitted")  # the same condition: nothing moves
        self.assertEqual(DependencyLink.objects.get().released_at, released_at)
        self.change(link, "validated")
        self.assertEqual(state(), "waiting")
        self.call(self.t.lead, "post", f"submissions/{Submission.objects.get().pk}/review/",
                  {"decision": "validated"}, 201)
        self.assertEqual(state(), "released")

    def test_a_manual_release_survives_a_stricter_condition(self):
        _, (first, second) = self.active_plan(weights=(50, 50))
        link = self.call(self.t.lead, "post", "dependencies/", {
            "prerequisite": first["id"], "dependent": second["id"], "release_condition": "submitted"}, 201).json()
        self.call(self.t.lead, "post", f"dependencies/{link['id']}/manual-release/", {"reason": "sent by mail"}, 200)
        self.change(link, "validated")
        self.assertEqual(Deliverable.objects.get(pk=second["id"]).dep_state, "released")

    def test_the_migration_closes_the_blockers_left_open(self):
        _, items = self.active_plan(weights=(40, 30, 30))
        blockers = [self.blocker(item) for item in items]
        for item, status in zip(items, ("validated", "cancelled", "in_progress"), strict=True):
            Deliverable.objects.filter(pk=item["id"]).update(status=status)
        import_module("apps.task_management.migrations.0005_close_blockers_of_finished_deliverables").close(
            django_apps, None)
        self.assertEqual([Blocker.objects.get(pk=b["id"]).status for b in blockers], ["resolved", "cancelled", "open"])
        self.assertEqual([Deliverable.objects.get(pk=i["id"]).execution_state for i in items],
                         ["normal", "normal", "fully_blocked"])

    def test_the_search_gives_the_exact_code_first(self):
        _, (item,) = self.active_plan()
        Deliverable.objects.bulk_create(
            Deliverable(work_order_id=Deliverable.objects.get(pk=item["id"]).work_order_id, title=f"Part {n}", code=code)
            for n, code in enumerate([*(f"DX-1{n}" for n in range(12)), "DX-1"])
        )
        found = self.call(self.t.lead, "get", "search/?q=dx-1", expect=200).json()["deliverables"]
        self.assertEqual((len(found), found[0]["code"]), (10, "DX-1"))
