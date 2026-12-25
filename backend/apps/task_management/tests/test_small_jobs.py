"""Small jobs: a Work Order with one Deliverable, made in one step by a Head, or proposed and then approved."""

from unittest.mock import patch

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.communication.models import Notification
from apps.projects.models import Project, ProjectStatus

from ..models import Assignment, Deliverable, SmallJob, Submission, WorkOrder
from ..services import figures
from .fixtures import build
from .test_workflows import EVIDENCE, Api

URL = "work-orders/small-job/"
REQUIRED = ("title", "project", "department", "person", "start_date", "deadline", "acceptance_criteria")


def figures_of(project):
    """How many deliverables the project counts, and how many are validated."""
    counted = figures.official_deliverables().filter(work_order__project=project)
    return counted.count(), counted.filter(status="validated").count()


class SmallJobTests(Api, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    def setUp(self):
        cache.clear()

    def body(self, **data):
        t = self.t
        return {
            "title": "Print the sensor bracket", "project": t.ev.pk, "department": t.electronics.pk,
            "person": t.engineer2.pk, "start_date": "2026-06-01", "deadline": "2026-06-20",
            "acceptance_criteria": "Fits on the hub", **data,
        }

    def small_job(self, member, expect=201, **data):
        return self.call(member, "post", URL, self.body(**data), expect).json()

    def decide(self, job, action, data=None, expect=200, member=None):
        return self.call(member or self.t.lead, "post", f"work-orders/{job['id']}/{action}/", data or {}, expect).json()

    def nothing_was_made(self):
        self.assertEqual((WorkOrder.objects.count(), Deliverable.objects.count(), SmallJob.objects.count()), (0, 0, 0))

    # --- A Head's ---

    def test_a_heads_small_job_is_ready_to_start_at_once(self):
        t = self.t
        job = self.small_job(t.lead)
        self.assertEqual((job["status"], job["proposal_status"], job["budget_tier"]), ("active", None, 1))
        self.assertEqual((job["small_job"], job["is_small_job_proposal"]), (None, False))
        item = Deliverable.objects.get(work_order=job["id"])
        self.assertEqual((item.title, item.status, item.weight), ("Print the sensor bracket", "ready", 100))
        self.assertEqual((str(item.start_date), str(item.original_deadline)), ("2026-06-01", "2026-06-20"))
        self.assertEqual(item.acceptance_criteria, "Fits on the hub")
        mine = self.call(t.engineer2, "get", "deliverables/?assignee=me", expect=200).json()["results"]
        self.assertEqual([row["id"] for row in mine], [item.pk])
        self.call(t.engineer2, "post", f"deliverables/{item.pk}/start/", None, 200)

    def test_the_head_chooses_the_budget_from_1_to_5(self):
        self.assertEqual(self.small_job(self.t.lead, budget_tier=3)["budget_tier"], 3)
        self.small_job(self.t.lead, 400, budget_tier=6)
        self.small_job(self.t.lead, 400, budget_tier=0)

    def test_a_head_who_may_not_see_budgets_gets_the_default(self):
        with patch("apps.task_management.access.Access.sees_budget", return_value=False):
            self.assertNotIn("budget_tier", self.small_job(self.t.lead, budget_tier=5))
            proposal = self.small_job(self.t.engineer)
            self.assertNotIn("budget_tier", self.decide(proposal, "approve", {"budget_tier": 5}))
        self.assertEqual(set(WorkOrder.objects.values_list("budget_tier", flat=True)), {1})

    def test_who_chooses_a_budget_is_told_so(self):
        told = {name: self.call(getattr(self.t, name), "get", "me/", expect=200).json()["sets_budgets"]
                for name in ("lead", "admin", "engineer")}
        self.assertEqual(told, {"lead": True, "admin": True, "engineer": False})

    def test_finishing_it_adds_one_to_the_projects_count(self):
        t = self.t
        before = figures_of(t.ev)
        item = Deliverable.objects.get(work_order=self.small_job(t.lead)["id"])
        self.call(t.engineer2, "post", f"deliverables/{item.pk}/start/", None, 200)
        self.call(t.engineer2, "post", f"deliverables/{item.pk}/submit/", {"evidence": EVIDENCE}, 201)
        self.call(t.lead, "post", f"submissions/{Submission.objects.get().pk}/review/", {"decision": "validated"}, 201)
        self.assertEqual(figures_of(t.ev), (before[0] + 1, before[1] + 1))
        self.assertEqual(WorkOrder.objects.get().status, "completed")

    # --- What is missing ---

    def test_each_missing_field_is_named_and_nothing_is_made(self):
        for member in (self.t.lead, self.t.engineer):
            for name in REQUIRED:
                body = self.body()
                body.pop(name)
                for sent in (body, {**body, name: ""}, {**body, name: None}):
                    answer = self.call(member, "post", URL, sent, 400).json()
                    self.assertEqual(list(answer), [name])
                    self.assertNotIn("required", str(answer))
        self.nothing_was_made()

    def test_the_deadline_is_not_before_the_start(self):
        for member in (self.t.lead, self.t.engineer):
            self.assertIn("deadline", self.small_job(member, 400, deadline="2026-05-31"))
        self.nothing_was_made()

    def test_an_error_on_the_way_undoes_everything(self):
        with patch("apps.task_management.services.work_orders.refresh_snapshot", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.small_job(self.t.lead)
        self.nothing_was_made()

        proposal = self.small_job(self.t.engineer)
        with patch("apps.task_management.services.work_orders.refresh_snapshot", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.decide(proposal, "approve")
        saved = WorkOrder.objects.get()
        self.assertEqual((saved.proposal_status, saved.code, saved.budget_tier), ("pending_review", None, None))
        self.assertFalse(Deliverable.objects.exists())

    def test_the_department_must_take_part_in_the_project(self):
        t = self.t
        foreign = Project.objects.create(name="Office", org_unit=t.office, status=ProjectStatus.ACTIVE)
        for member in (t.lead, t.engineer):
            self.assertIn("department", self.small_job(member, 400, project=foreign.pk))
        self.nothing_was_made()
        # Nor by changing a proposal, or approving one whose project no longer has the department.
        proposal = self.small_job(t.engineer)
        self.call(t.lead, "patch", f"work-orders/{proposal['id']}/", {"project": foreign.pk, "subsystem": None}, 400)
        self.call(t.lead, "patch", f"work-orders/{proposal['id']}/", {"project": None}, 400)
        WorkOrder.objects.update(project=foreign, subsystem=None)
        self.assertIn("department", self.decide(proposal, "approve", expect=400))
        self.assertFalse(foreign.departments.exists())

    # --- Anybody else's ---

    def test_a_members_small_job_is_a_proposal_without_a_budget(self):
        t = self.t
        job = self.small_job(t.engineer, budget_tier=5)
        self.assertEqual((job["proposal_status"], job["status"], job["code"]), ("pending_review", "draft", None))
        self.assertNotIn("budget_tier", job)
        self.assertEqual(job["small_job"]["person"]["id"], t.engineer2.pk)
        self.assertEqual((job["small_job"]["start_date"], job["small_job"]["deadline"]), ("2026-06-01", "2026-06-20"))
        self.assertIsNone(WorkOrder.objects.get().budget_tier)
        self.assertFalse(Deliverable.objects.exists())
        inbox = self.call(t.lead, "get", "proposals/", expect=200).json()["to_decide"]["work_orders"]
        self.assertEqual([(row["id"], row["is_small_job_proposal"]) for row in inbox], [(job["id"], True)])
        # The person is not told, nor sees anything, before the approval.
        self.assertFalse(Notification.objects.filter(member=t.engineer2).exists())
        self.call(t.engineer2, "get", f"work-orders/{job['id']}/", expect=404)

    def test_approving_as_proposed_starts_it(self):
        job = self.small_job(self.t.engineer)
        done = self.decide(job, "approve")
        self.assertEqual((done["proposal_status"], done["status"], done["budget_tier"]), ("approved", "active", 1))
        self.assertIsNone(done["small_job"])
        item = Deliverable.objects.get()
        self.assertEqual((item.status, item.weight, str(item.original_deadline)), ("ready", 100, "2026-06-20"))
        self.assertEqual(Assignment.objects.get().member, self.t.engineer2)
        self.decide(job, "approve", expect=400)  # once
        self.assertEqual(Deliverable.objects.count(), 1)

    def test_the_head_has_the_final_say(self):
        t = self.t
        job = self.small_job(t.engineer)
        done = self.decide(job, "approve", {
            "person": t.engineer.pk, "deadline": "2026-07-15", "start_date": "2026-06-10", "budget_tier": 2,
            "acceptance_criteria": "Holds 200 N", "note": "later",
        })
        item = Deliverable.objects.get()
        self.assertEqual((str(item.start_date), str(item.original_deadline)), ("2026-06-10", "2026-07-15"))
        self.assertEqual((item.acceptance_criteria, done["budget_tier"]), ("Holds 200 N", 2))
        self.assertEqual(Assignment.objects.get().member, t.engineer)
        # What was proposed stays readable.
        self.assertEqual((done["proposal_original"]["deadline"], done["proposal_original"]["person"]),
                         ("2026-06-20", t.engineer2.pk))

    def test_approving_with_something_wrong_changes_nothing(self):
        job = self.small_job(self.t.engineer)
        for wrong in ({"deadline": "2026-05-01"}, {"deadline": None}, {"person": None}, {"acceptance_criteria": ""},
                      {"budget_tier": 9}):
            self.assertEqual(list(self.decide(job, "approve", wrong, expect=400)), list(wrong))
        self.t.engineer2.is_active = False
        self.t.engineer2.save()
        self.assertIn("person", self.decide(job, "approve", expect=400))
        self.assertEqual(WorkOrder.objects.get().proposal_status, "pending_review")
        self.assertFalse(Deliverable.objects.exists())

    def test_only_a_head_of_the_department_decides(self):
        job = self.small_job(self.t.engineer)
        self.decide(job, "approve", member=self.t.engineer, expect=403)
        self.decide(job, "approve", member=self.t.aero_lead, expect=404)

    def test_a_rejected_one_is_corrected_and_sent_again(self):
        t = self.t
        job = self.small_job(t.engineer)
        url = f"work-orders/{job['id']}/"
        self.decide(job, "reject", {"note": "who?"})
        terms = {"person": t.engineer.pk, "start_date": "2026-06-02", "deadline": "2026-06-25",
                 "acceptance_criteria": "Fits, and photographed"}
        self.call(t.lead, "patch", url, {"small_job": terms}, 403)
        changed = self.call(t.engineer, "patch", url, {"title": "Bracket", "small_job": terms}, 200).json()
        self.assertEqual((changed["title"], changed["small_job"]["deadline"]), ("Bracket", "2026-06-25"))
        self.call(t.engineer, "patch", url, {"small_job": {**terms, "deadline": "2026-06-01"}}, 400)
        again = self.call(t.engineer, "post", url + "submit-proposal/", None, 200).json()
        self.assertEqual((again["proposal_status"], again["proposal_original"]["deadline"]),
                         ("pending_review", "2026-06-25"))
        self.decide(job, "approve")
        item = Deliverable.objects.get()
        self.assertEqual((item.title, str(item.original_deadline)), ("Bracket", "2026-06-25"))
        self.assertEqual(Assignment.objects.get().member, t.engineer)

    def test_an_ordinary_proposal_is_approved_as_before(self):
        proposal = self.work_order(self.t.engineer)
        self.assertFalse(proposal["is_small_job_proposal"])
        done = self.decide(proposal, "approve", {"note": "ok"})
        self.assertEqual((done["status"], done["budget_tier"]), ("draft", None))
        self.call(self.t.lead, "patch", f"work-orders/{proposal['id']}/", {"small_job": {
            "person": self.t.engineer.pk, "start_date": "2026-06-02", "deadline": "2026-06-25",
            "acceptance_criteria": "x"}}, 400)
