"""The state of a project, as in the team's Figma (decision D-022): in preparation, on track, at risk, on hold or
completed; at risk once one of its deliverables is late or blocked, or its progress lags well behind its calendar."""

from datetime import timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.members.models import OrgUnit
from apps.members.services.org_unit_service import OrgUnitService
from apps.task_management.models import (
    Deliverable, DeliverableStatus, ExecutionState, ProposalStatus, WorkOrder, WorkOrderStatus,
)
from apps.task_management.services.progress import project_progress
from apps.task_management.tests.fixtures import official_deliverable
from apps.tasks.models import Task

from .models import Project, ProjectHierarchyRole, ProjectStatus
from .work_fixtures import build_team


class ProjectHealthTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        cls.today = timezone.localdate()

    def row(self, project):
        self.client.force_authenticate(self.t.outsider)  # every member sees every project
        rows = self.client.get("/api/projects/").json()["results"]
        return next(row for row in rows if row["id"] == project.id)

    def schedule(self, project, days_gone, days_left):
        Project.objects.filter(pk=project.pk).update(
            status=ProjectStatus.ACTIVE, start_date=self.today - timedelta(days=days_gone),
            end_date=self.today + timedelta(days=days_left),
        )

    def test_the_state_follows_the_project_status(self):
        ev, ic = self.t.ev, self.t.ic
        self.assertEqual(self.row(ic)["health"], "planning")  # planned
        Project.objects.filter(pk=ic.pk).update(status=ProjectStatus.ON_HOLD)
        self.assertEqual(self.row(ic)["health"], "on_hold")
        Project.objects.filter(pk=ic.pk).update(status=ProjectStatus.COMPLETED)
        self.assertEqual(self.row(ic)["health"], "completed")
        self.assertEqual(self.row(ev)["health"], "on_track")  # active, nothing late, no calendar

    def deliverable(self, title="Pack CAD", project=None, **fields):
        return official_deliverable(project or self.t.ev, self.t.electronics, title, **fields)

    def test_a_late_deliverable_puts_the_project_at_risk(self):
        past = self.today - timedelta(days=2)
        late = self.deliverable("Order the cells", original_deadline=past)
        self.deliverable("Done late", original_deadline=past, validated_at=timezone.now())
        self.deliverable("In review", original_deadline=past, status=DeliverableStatus.SUBMITTED)
        self.deliverable("Dropped", original_deadline=past, status=DeliverableStatus.CANCELLED)
        row = self.row(self.t.ev)
        self.assertEqual((row["deliverables_total"], row["deliverables_done"], row["deliverables_overdue"]), (3, 1, 1))
        self.assertEqual(row["health"], "at_risk")
        # Relief approved for a blocker moves the deadline: not late any more.
        Deliverable.objects.filter(pk=late.pk).update(effective_deadline=self.today + timedelta(days=3))
        row = self.row(self.t.ev)
        self.assertEqual((row["deliverables_overdue"], row["health"]), (0, "on_track"))

    def test_a_blocked_deliverable_puts_the_project_at_risk(self):
        item = self.deliverable(execution_state=ExecutionState.PARTIALLY_BLOCKED)
        row = self.row(self.t.ev)
        self.assertEqual((row["deliverables_blocked"], row["health"]), (1, "at_risk"))
        Deliverable.objects.filter(pk=item.pk).update(status=DeliverableStatus.VALIDATED)
        self.assertEqual(self.row(self.t.ev)["health"], "on_track")

    def test_only_official_work_counts_and_the_tasks_do_not(self):
        past = self.today - timedelta(days=2)
        Task.objects.create(project=self.t.ev, title="An old task", due_date=past)
        cancelled = self.deliverable("Of a cancelled work order", original_deadline=past)
        WorkOrder.objects.filter(pk=cancelled.work_order_id).update(status=WorkOrderStatus.CANCELLED)
        self.deliverable("Only proposed", original_deadline=past, status=DeliverableStatus.DRAFT,
                         proposal_status=ProposalStatus.PENDING_REVIEW)
        row = self.row(self.t.ev)
        self.assertEqual((row["deliverables_total"], row["deliverables_overdue"], row["health"]), (0, 0, "on_track"))
        self.assertIsNone(row["work_progress"])

    def test_progress_well_behind_the_calendar_puts_it_at_risk(self):
        ev = self.t.ev
        self.schedule(ev, days_gone=60, days_left=40)
        self.assertEqual(self.row(ev)["health"], "on_track")  # nothing planned yet: nothing to be behind on
        self.deliverable(progress=25)
        row = self.row(ev)
        self.assertEqual((row["work_progress"], row["health"]), (25.0, "at_risk"))  # 60 % of the time gone
        self.schedule(ev, days_gone=30, days_left=70)  # 30 % gone, 25 % done: within 15 points
        self.assertEqual(self.row(ev)["health"], "on_track")

    def test_a_program_counts_the_work_of_its_parts(self):
        program, part = self.t.ev, self.t.ic
        Project.objects.filter(pk=part.pk).update(hierarchy_role=ProjectHierarchyRole.PART, parent_project=program)
        self.deliverable("Whole car", progress=40)
        self.deliverable("Engine map", project=part, progress=80, original_deadline=self.today - timedelta(days=1))
        row, part_row = self.row(program), self.row(part)
        self.assertEqual((row["deliverables_total"], row["deliverables_overdue"], row["work_progress"]), (2, 1, 60.0))
        self.assertEqual((part_row["deliverables_total"], part_row["work_progress"]), (1, 80.0))
        for project in Project.objects.filter(pk__in=[program.pk, part.pk]):  # the Work orders pages' own figure
            self.assertEqual(float(project_progress(project)[0]), self.row(project)["work_progress"])

    def test_the_detail_and_the_org_chart_give_the_same_state(self):
        self.deliverable(original_deadline=self.today - timedelta(days=1))
        self.client.force_authenticate(self.t.outsider)
        self.assertEqual(self.client.get(f"/api/projects/{self.t.ev.id}/").json()["health"], "at_risk")
        tree = OrgUnitService.build_project_structure(OrgUnit.objects.get(pk=self.t.fs_team.pk))
        self.assertEqual({row["name"]: row["health"] for row in tree["programs"]},
                         {"EV Test": "at_risk", "IC Test": "planning"})

    def test_the_list_reads_the_progress_of_every_project_at_once(self):
        def queries():
            with CaptureQueriesContext(connection) as found:
                self.client.get("/api/projects/")
            return sum("task_management_deliverable" in query["sql"] for query in found.captured_queries)

        self.client.force_authenticate(self.t.outsider)
        self.deliverable()
        before = queries()
        for index in range(3):
            project = Project.objects.create(name=f"More {index}", project_type=self.t.ev.project_type,
                                             hierarchy_role=self.t.ev.hierarchy_role, org_unit=self.t.fs_team)
            self.deliverable(project=project)
        self.assertEqual(queries(), before)
