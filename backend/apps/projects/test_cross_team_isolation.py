"""Cross-Team Isolation Regression Suite (Formula Student Team <-> MATE ROV Team).

Verifies strict server-side organizational boundary enforcement across:
- Projects (edit, PM designation, team management, blueprint cloning)
- Subsystems (CRUD, lifecycle validation, member assignment)
- BOM (document access, assembly/line mutations, project & global rate catalog SEC-M06)
- Task Management (`join_project()` isolation, WorkOrder/Deliverable scoping)
- Finance Budget Plan (`/api/finance/plan/*` SEC-C08 & `fs_ic_ev` vs `mate_rov` isolation)
- Meetings & Private Excuses (team-scoped excuse decisions & excuse privacy masking)
- Documents (unit/project upload scoping, ROOT/GOVERNING_BODY blocked)
- Discipline (SEC-H16 cross-team incident isolation)
"""

from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.bom.models import BomRateCatalogItem, BomTemplate, CostItemType
from apps.bom.services.bom_service import BomService
from apps.discipline.models import MemberWarning, Report
from apps.finance.models import BudgetBlockCode, BudgetItem
from apps.meetings.models import Attendance, ExcuseStatus, Meeting, MeetingKind
from apps.members.models import Member, Membership, OrgUnit, OrgUnitType, Role
from apps.members.services import GroupSyncService
from apps.projects.models import Project
from apps.subsystems.models import Subsystem
from apps.task_management.models import ProjectDepartment, ProposalStatus, Season, WorkOrder, WorkOrderStatus


class CrossTeamIsolationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_all", stdout=StringIO())
        call_command("seed_budget", "--season", "2026-2027", stdout=StringIO())

        cls.root = OrgUnit.objects.get(code="enp-racing-team")
        cls.board = OrgUnit.objects.get(code="board")
        cls.fs_team = OrgUnit.objects.get(code="fs-team")
        cls.fs_board = OrgUnit.objects.get(code="fs-team-board")
        cls.fs_elec = OrgUnit.objects.get(code="fs-electronics")
        cls.rov_team = OrgUnit.objects.get(code="rov-team")
        cls.rov_mech = OrgUnit.objects.create(
            code="rov-mech-iso", name="ROV Mech", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.rov_team
        )
        cls.dept_media = OrgUnit.objects.get(code="dept-media")

        cls.fs_proj = Project.objects.get(code="ev-2027")
        cls.rov_proj = Project.objects.get(code="rov-2027")

        def make(name, unit, role_code):
            u = Member.objects.create_user(
                email=f"iso-{name}@enp.test", password="pass", first_name=name.title(), last_name="Iso"
            )
            Membership.objects.create(member=u, org_unit=unit, role=Role.objects.get(code=role_code), is_primary=True)
            return u

        cls.fs_lead = make("fslead", cls.fs_board, "team-lead")
        cls.fs_tm = make("fstm", cls.fs_board, "team-manager")
        cls.fs_head = make("fshead", cls.fs_elec, "electronics-lead-engineer")
        cls.fs_eng = make("fseng", cls.fs_elec, "electronics-engineer")
        cls.rov_lead = make("rovlead", cls.rov_team, "team-lead")
        cls.rov_eng = make("roveng", cls.rov_mech, "fs-member")
        cls.media_member = make("mediamem", cls.dept_media, "club-member")

        GroupSyncService.sync_members(
            [
                cls.fs_lead.id,
                cls.fs_tm.id,
                cls.fs_head.id,
                cls.fs_eng.id,
                cls.rov_lead.id,
                cls.rov_eng.id,
                cls.media_member.id,
            ]
        )

    def auth(self, member):
        self.client.force_authenticate(member)

    def test_projects_isolation_between_fs_and_rov(self):
        # FS Team Lead can edit/designate PM on FS EV project, NEVER on ROV project
        self.auth(self.fs_lead)
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.rov_proj.id}/", {"description": "Hacked"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.rov_proj.id}/", {"project_manager_id": self.fs_lead.id}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/projects/{self.rov_proj.id}/members/",
                {"member_id": self.fs_eng.id, "role": "Intruder"},
                format="json",
            ).status_code,
            403,
        )

        # ROV Team Lead cannot edit or manage FS EV project
        self.auth(self.rov_lead)
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.fs_proj.id}/", {"description": "Hacked"}, format="json").status_code,
            403,
        )

    def test_subsystems_isolation_between_fs_and_rov(self):
        rov_sub = Subsystem.objects.create(
            project=self.rov_proj, org_unit=self.rov_mech, name="ROV Thruster Pod", code="rov-thruster-iso"
        )
        self.auth(self.fs_lead)
        self.assertEqual(
            self.client.post(
                "/api/subsystems/",
                {"name": "Sneaky ROV Sub", "project_id": self.rov_proj.id, "org_unit_id": self.rov_mech.id},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(f"/api/subsystems/{rov_sub.id}/", {"name": "Tampered"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/subsystems/{rov_sub.id}/members/",
                {"member_id": self.fs_eng.id, "member_level": "main"},
                format="json",
            ).status_code,
            403,
        )

    def test_bom_and_global_rate_catalog_isolation(self):
        tpl = BomTemplate.objects.get(code="generic_bom_v1")
        rov_bom = BomService.create_bom(
            project=self.rov_proj, template=tpl, title="ROV Iso BOM", code="rov-iso-bom", created_by=self.rov_lead
        )
        global_rate = BomRateCatalogItem.objects.filter(project__isnull=True).first()
        self.assertIsNotNone(global_rate)

        self.auth(self.fs_lead)
        # FS Team Lead cannot mutate ROV BOM or delete/create global rate catalog items (SEC-M06)
        self.assertEqual(
            self.client.post(
                f"/api/bom/{rov_bom.id}/sections/",
                {"code": "XX", "name": "Intrusion"},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/bom/rate-catalog/{global_rate.id}/").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/bom/rate-catalog/",
                {"item_type": CostItemType.MATERIAL, "name": "Rogue Global", "project": None, "default_unit": "kg", "default_unit_cost": "10"},
                format="json",
            ).status_code,
            403,
        )

    def test_task_management_join_project_and_work_order_isolation(self):
        season, _ = Season.objects.get_or_create(year=2026, defaults={"label": "2026-2027"})
        rov_wo = WorkOrder.objects.create(
            season=season, department=self.rov_mech, project=self.rov_proj, title="ROV Hull Proposal",
            status=WorkOrderStatus.DRAFT, proposal_status=ProposalStatus.PENDING_REVIEW, created_by=self.rov_eng,
        )
        # SEC-H05: FS Department Head cannot hijack ROV project via WorkOrder create -> join_project()
        self.auth(self.fs_head)
        hijack = self.client.post(
            "/api/work/work-orders/",
            {
                "season": season.id,
                "department": self.fs_elec.id,
                "project": self.rov_proj.id,
                "title": "Hijack ROV Project",
                "budget_tier": 3,
            },
            format="json",
        )
        self.assertIn(hijack.status_code, (400, 403))
        self.assertFalse(
            ProjectDepartment.objects.filter(project=self.rov_proj, org_unit=self.fs_elec).exists()
        )
        # FS Team Lead cannot mutate ROV project setup
        self.auth(self.fs_lead)
        self.assertIn(
            self.client.post(
                f"/api/work/projects/{self.rov_proj.id}/setup/",
                {"departments": [self.fs_elec.id]},
                format="json",
            ).status_code,
            (403, 404),
        )
        # FS Engineer cannot see private ROV proposal
        self.auth(self.fs_eng)
        self.assertEqual(self.client.get(f"/api/work/work-orders/{rov_wo.id}/").status_code, 404)

    def test_finance_plan_sec_c08_and_fs_vs_rov_block_isolation(self):
        fs_item = BudgetItem.objects.filter(block__code=BudgetBlockCode.FS_IC_EV).first()
        rov_item = BudgetItem.objects.filter(block__code=BudgetBlockCode.MATE_ROV).first()
        self.assertIsNotNone(fs_item)
        self.assertIsNotNone(rov_item)

        # Regular club member -> 403 on all /api/finance/plan/* endpoints
        self.auth(self.media_member)
        self.assertEqual(self.client.get("/api/finance/plan/summary/").status_code, 403)
        self.assertEqual(self.client.get("/api/finance/plan/blocks/").status_code, 403)
        self.assertEqual(self.client.get("/api/finance/plan/items/").status_code, 403)

        # FS Team Lead -> sees ONLY fs_ic_ev; 403/404 on mate_rov mutations & reads
        self.auth(self.fs_lead)
        blocks = self.client.get("/api/finance/plan/blocks/").json()["results"]
        self.assertEqual([b["code"] for b in blocks], [BudgetBlockCode.FS_IC_EV])
        summary = self.client.get("/api/finance/plan/summary/").json()
        self.assertEqual(list(summary["blocks_by_code"].keys()), [BudgetBlockCode.FS_IC_EV])
        self.assertIn(
            self.client.patch(f"/api/finance/plan/blocks/{BudgetBlockCode.MATE_ROV}/", {"contingency_rate": "0.5000"}, format="json").status_code,
            (403, 404),
        )
        self.assertEqual(
            self.client.post(
                "/api/finance/plan/items/",
                {"block": BudgetBlockCode.MATE_ROV, "category": "Hack", "name": "Hack", "quantity": "1", "unit_price": "10"},
                format="json",
            ).status_code,
            403,
        )
        self.assertIn(self.client.delete(f"/api/finance/plan/items/{rov_item.id}/").status_code, (403, 404))

        # ROV Team Lead -> sees ONLY mate_rov; cannot touch fs_ic_ev
        self.auth(self.rov_lead)
        rov_blocks = self.client.get("/api/finance/plan/blocks/").json()["results"]
        self.assertEqual([b["code"] for b in rov_blocks], [BudgetBlockCode.MATE_ROV])
        self.assertIn(self.client.delete(f"/api/finance/plan/items/{fs_item.id}/").status_code, (403, 404))

    def test_meetings_excuse_team_isolation_and_privacy_masking(self):
        now = timezone.now()
        rov_meeting = Meeting.objects.create(
            title="ROV Weekly", kind=MeetingKind.DEPARTMENT, org_unit=self.rov_mech,
            starts_at=now - timedelta(hours=2), ends_at=now - timedelta(hours=1),
            is_mandatory=True, organiser=self.rov_lead, created_by=self.rov_lead,
        )
        att = Attendance.objects.create(
            meeting=rov_meeting, member=self.rov_eng, status="absent",
            excuse_status=ExcuseStatus.REQUESTED, excuse_reason="illness", excuse_note="Private medical surgery note",
        )

        # FS Team Manager cannot see or decide ROV excuse
        self.auth(self.fs_tm)
        self.assertNotIn(att.id, [r["id"] for r in self.client.get("/api/meetings/excuses/").json()["results"]])
        self.assertEqual(
            self.client.post(f"/api/meetings/excuses/{att.id}/decide/", {"accept": True}, format="json").status_code,
            403,
        )

        # Organiser (rov_lead, without excuse decision capability) sees attendance row, NOT private medical note!
        self.auth(self.rov_lead)
        detail = self.client.get(f"/api/meetings/{rov_meeting.id}/").json()
        row = next(r for r in detail["attendances"] if r["member"]["id"] == self.rov_eng.id)
        self.assertEqual(row["excuse_reason"], "")
        self.assertEqual(row["excuse_note"], "")

    def test_documents_cannot_upload_to_foreign_team_or_root_or_board(self):
        fake_pdf = SimpleUploadedFile("spec.pdf", b"%PDF-1.4\n%fake\n", content_type="application/pdf")
        self.auth(self.fs_head)
        for bad_unit in (self.root.id, self.board.id, self.rov_mech.id):
            fake_pdf.seek(0)
            resp = self.client.post(
                "/api/documents/",
                {"title": "Unauthorized", "category": "technical", "org_unit_id": bad_unit, "file": fake_pdf},
            )
            self.assertIn(resp.status_code, (400, 403), f"unit={bad_unit}")

    def test_discipline_cross_team_incident_isolation_for_shared_member(self):
        # Shared member active in BOTH FS Electronics and ROV Mechanics
        shared = Member.objects.create_user(
            email="iso-shared@enp.test", password="pass", first_name="Shared", last_name="Member"
        )
        Membership.objects.create(member=shared, org_unit=self.fs_elec, role=Role.objects.get(code="electronics-engineer"), is_primary=True)
        Membership.objects.create(member=shared, org_unit=self.rov_mech, role=Role.objects.get(code="fs-member"), is_primary=False)

        rov_report = Report.objects.create(
            member=shared, org_unit=self.rov_mech, ground="commitments", facts="ROV private breach", reported_by=self.rov_lead
        )
        rov_warning = MemberWarning.objects.create(
            member=shared, org_unit=self.rov_mech, level=1, season=2026, ground="commitments",
            facts="ROV private warning", issued_by=self.rov_lead,
        )

        # FS Electronics Head (leads shared in FS, NOT ROV) must NOT see ROV-scoped report or warning!
        self.auth(self.fs_head)
        self.assertNotIn(rov_report.id, [r["id"] for r in self.client.get("/api/discipline/reports/").json()["results"]])
        self.assertNotIn(rov_warning.id, [w["id"] for w in self.client.get("/api/discipline/warnings/").json()["results"]])
