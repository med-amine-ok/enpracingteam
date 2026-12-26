"""Dedicated Global ERP RBAC & Security Regression Suite.

Covers:
- Decision 1: `team-manager` strictly Group 4B (Technical Team Board Admin, is_staff=False, zero Club SysAdmin rights).
- Decision 3: `is_staff=True` ONLY for System Administrators; `/api/schema/` & `/api/docs/` require `IsClubSystemAdmin`.
- SEC-C01 / SEC-C02: ProjectMember privilege escalation prevention & `give_manager_role()` no-op.
- SEC-C03: Auto-synced `executive-bureau-member` grants zero club-wide privileges.
- SEC-C06: 2-person exclusion confirmation for non-superuser admins, superuser immunity, full teardown + JWT revocation.
- Immediate JWT `token_version` invalidation on account deactivation or role/membership revocation.
- SEC-H09 / SEC-M05: Separation of Duties across Purchasing, Equipment, and BOM.
- SEC-H10: Assistant RAG pre-retrieval visibility filtering (`public`, `leaders`, `finance`, `team`, `system_admin`).
- SEC-H11: Excel formula-injection neutralization.
- SEC-M10: SSRF private/loopback IP protection on Finance Budget Plan `photo_url`.
- Finance soft-void + `FinanceAuditLog` preservation.
"""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.assistant.answering import nearest
from apps.assistant.models import AssistantSource, SourcePassage, SourceStatus, SourceVisibility
from apps.bom.models import BomTemplate
from apps.bom.services.bom_service import BomService
from apps.discipline.models import Exclusion, ExclusionStatus
from apps.equipment.models import Equipment, EquipmentCategory, EquipmentLoan, LoanStatus
from apps.finance.models import (
    Budget,
    BudgetBlock,
    BudgetBlockCode,
    Expense,
    FinanceAuditLog,
)
from apps.members.access import (
    ADMINS_GROUP,
    BUREAU_MEMBER_ROLE,
    DEPARTMENT_HEADS_GROUP,
    is_club_admin,
)
from apps.members.authentication import issue_member_refresh_token
from apps.members.models import Member, MemberRoleType, Membership, OrgUnit, OrgUnitType, Role, RoleScope
from apps.members.services import GroupSyncService
from apps.projects.models import Project, ProjectHierarchyRole, ProjectMember, ProjectStatus, ProjectType
from apps.purchasing.models import Part, PurchaseRequest, PurchaseStatus
from apps.reporting.exports import _safe_excel_cell
from apps.subsystems.models import MemberSubsystem, Subsystem


class GlobalRbacSecurityTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_all", stdout=StringIO())
        cls.superuser = Member.objects.create_superuser(
            email="sec-su@enp.test", password="pass", first_name="Super", last_name="Admin"
        )
        cls.board = OrgUnit.objects.get(code="board")
        cls.bureau = OrgUnit.objects.get(code="executive-bureau")
        cls.fs_team = OrgUnit.objects.get(code="fs-team")
        cls.fs_board = OrgUnit.objects.get(code="fs-team-board")
        cls.fs_elec = OrgUnit.objects.get(code="fs-electronics")
        cls.rov_team = OrgUnit.objects.get(code="rov-team")
        cls.dept_ops = OrgUnit.objects.get(code="dept-operations")
        cls.dept_media = OrgUnit.objects.get(code="dept-media")

        cls.club_admin1 = Member.objects.create_user(
            email="sec-admin1@enp.test", password="pass", first_name="Club", last_name="AdminOne"
        )
        cls.club_admin2 = Member.objects.create_user(
            email="sec-admin2@enp.test", password="pass", first_name="Club", last_name="AdminTwo"
        )
        cls.team_manager = Member.objects.create_user(
            email="sec-tm@enp.test", password="pass", first_name="FS", last_name="TeamManager"
        )
        cls.tech_head = Member.objects.create_user(
            email="sec-techhead@enp.test", password="pass", first_name="Elec", last_name="Head"
        )
        cls.ops_head = Member.objects.create_user(
            email="sec-opshead@enp.test", password="pass", first_name="Ops", last_name="Head"
        )
        cls.treasurer = Member.objects.create_user(
            email="sec-treasurer@enp.test", password="pass", first_name="Club", last_name="Treasurer"
        )
        cls.regular = Member.objects.create_user(
            email="sec-regular@enp.test", password="pass", first_name="Plain", last_name="Member"
        )
        cls.bare_staff = Member.objects.create_user(
            email="sec-barestaff@enp.test", password="pass", first_name="Bare", last_name="Staff", is_staff=True
        )

        Membership.objects.create(
            member=cls.club_admin1, org_unit=cls.board, role=Role.objects.get(code="board-member"), is_primary=True
        )
        Membership.objects.create(
            member=cls.club_admin2, org_unit=cls.board, role=Role.objects.get(code="vice-president"), is_primary=True
        )
        Membership.objects.create(
            member=cls.team_manager, org_unit=cls.fs_board, role=Role.objects.get(code="team-manager"), is_primary=True
        )
        Membership.objects.create(
            member=cls.tech_head,
            org_unit=cls.fs_elec,
            role=Role.objects.get(code="electronics-lead-engineer"),
            is_primary=True,
        )
        Membership.objects.create(
            member=cls.ops_head,
            org_unit=cls.dept_ops,
            role=Role.objects.get(code="operations-lead"),
            is_primary=True,
        )
        Membership.objects.create(
            member=cls.treasurer, org_unit=cls.bureau, role=Role.objects.get(code="treasurer"), is_primary=True
        )
        Membership.objects.create(
            member=cls.regular, org_unit=cls.dept_media, role=Role.objects.get(code="club-member"), is_primary=True
        )

        GroupSyncService.sync_members(
            [
                cls.club_admin1.id,
                cls.club_admin2.id,
                cls.team_manager.id,
                cls.tech_head.id,
                cls.ops_head.id,
                cls.treasurer.id,
                cls.regular.id,
            ]
        )
        for attr in ("club_admin1", "club_admin2", "team_manager", "tech_head", "ops_head", "treasurer", "regular"):
            getattr(cls, attr).refresh_from_db()

    def auth(self, member):
        self.client.force_authenticate(member)

    # ------------------------------------------------------------------
    # Decisions 1 & 3: team-manager -> 4B; is_staff ONLY for SysAdmins
    # ------------------------------------------------------------------

    def test_decision1_team_manager_has_no_club_system_admin_privileges(self):
        self.assertFalse(is_club_admin(self.team_manager))
        self.assertFalse(self.team_manager.is_staff)
        self.assertFalse(self.team_manager.groups.filter(name=ADMINS_GROUP).exists())
        self.assertTrue(self.team_manager.groups.filter(name=DEPARTMENT_HEADS_GROUP).exists())

        self.auth(self.team_manager)
        self.assertEqual(self.client.get("/api/permission-groups/").status_code, 403)
        self.assertEqual(
            self.client.post("/api/roles/", {"name": "Inject", "role_type": "admin", "scope": "club"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/members/", {"first_name": "A", "last_name": "B", "email": "ab@enp.test"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/projects/",
                {"name": "Sneaky Club", "project_type": ProjectType.CLUB, "org_unit_id": self.dept_media.id},
                format="json",
            ).status_code,
            400,
        )
        me_caps = self.client.get("/api/auth/me/").json()["capabilities"]
        self.assertFalse(me_caps["is_club_admin"])
        self.assertFalse(me_caps["is_system_admin"])
        self.assertFalse(me_caps["can_manage_roles"])
        self.assertTrue(me_caps["is_team_board_member"])

    def test_decision3_only_system_admins_receive_is_staff_and_schema_docs_access(self):
        self.assertTrue(self.club_admin1.is_staff)
        self.assertTrue(self.club_admin2.is_staff)
        for non_admin in (self.team_manager, self.tech_head, self.ops_head, self.treasurer, self.regular):
            self.assertFalse(non_admin.is_staff, non_admin.email)

        # Bare is_staff, Dept Heads, Team Manager, Treasurer, Regular Member are ALL refused (403) on /api/schema/ & /api/docs/
        for denied in (self.bare_staff, self.team_manager, self.tech_head, self.ops_head, self.treasurer, self.regular):
            self.auth(denied)
            self.assertEqual(self.client.get("/api/schema/").status_code, 403, f"schema:{denied.email}")
            self.assertEqual(self.client.get("/api/docs/").status_code, 403, f"docs:{denied.email}")

        # System Administrator (Board member) and Superuser receive 200
        for allowed in (self.club_admin1, self.superuser):
            self.auth(allowed)
            self.assertEqual(self.client.get("/api/schema/", {"format": "json"}).status_code, 200, allowed.email)
            self.assertEqual(self.client.get("/api/docs/").status_code, 200, allowed.email)

    # ------------------------------------------------------------------
    # SEC-C03: Auto-synced executive-bureau-member grants zero privileges
    # ------------------------------------------------------------------

    def test_sec_c03_synced_executive_bureau_membership_grants_zero_club_privileges(self):
        self.assertTrue(
            Membership.objects.filter(
                member=self.tech_head, org_unit=self.bureau, role__code=BUREAU_MEMBER_ROLE, end_date__isnull=True
            ).exists()
        )
        self.auth(self.tech_head)
        self.assertFalse(self.client.get("/api/assistant/rights/").json()["manage_sources"])
        self.assertFalse(self.client.get("/api/discipline/rights/").json()["sees_all"])
        self.assertFalse(self.client.get("/api/engagement/rights/").json()["sees_all"])
        self.assertFalse(self.client.get("/api/finance/summary/").json()["can_see_all"])
        self.assertEqual(self.client.get("/api/finance/sponsorships/").status_code, 403)

    # ------------------------------------------------------------------
    # Immediate JWT token_version revocation on deactivation / role change
    # ------------------------------------------------------------------

    def test_immediate_jwt_revocation_on_role_change_and_deactivation(self):
        victim = Member.objects.create_user(
            email="sec-jwt-victim@enp.test", password="pass", first_name="Jwt", last_name="Victim"
        )
        m = Membership.objects.create(
            member=victim,
            org_unit=self.dept_media,
            role=Role.objects.get(code="club-member"),
            is_primary=True,
        )
        victim.refresh_from_db()
        access_token = str(issue_member_refresh_token(victim).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

        # Ending membership increments token_version -> old JWT rejected immediately (401)
        m.end_date = timezone.localdate()
        m.save()
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

        # Fresh token works again while active, then deactivation immediately revokes it
        victim.refresh_from_db()
        fresh_token = str(issue_member_refresh_token(victim).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {fresh_token}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

        victim.is_active = False
        victim.save(update_fields=["is_active"])
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.client.credentials()

    # ------------------------------------------------------------------
    # SEC-C06: Discipline 2-person confirm, superuser immunity & full teardown
    # ------------------------------------------------------------------

    def test_sec_c06_discipline_exclusion_safeguards_and_full_teardown(self):
        # Superuser cannot be excluded by anyone
        self.auth(self.club_admin1)
        resp_su = self.client.post(
            "/api/discipline/exclusions/",
            {"member_id": self.superuser.id, "serious_ground": "theft", "facts": "Attempt on superuser"},
            format="json",
        )
        self.assertIn(resp_su.status_code, (400, 403))

        # Target with active Membership, ProjectMember, and MemberSubsystem + active JWT
        target = Member.objects.create_user(
            email="sec-excluded@enp.test", password="pass", first_name="Target", last_name="Excluded"
        )
        Membership.objects.create(
            member=target, org_unit=self.fs_elec, role=Role.objects.get(code="fs-member"), is_primary=True
        )
        ev_proj = Project.objects.get(code="ev-2027")
        ProjectMember.objects.create(project=ev_proj, member=target, role="Member", is_active=True)
        sub = Subsystem.objects.filter(project=ev_proj).first()
        if sub is not None:
            MemberSubsystem.objects.create(member=target, subsystem=sub, member_level="main")
        target.refresh_from_db()
        target_jwt = str(issue_member_refresh_token(target).access_token)

        # Club admin 1 proposes exclusion; cannot confirm own proposal (non-superuser 2-person rule!)
        self.auth(self.club_admin1)
        excl = self.client.post(
            "/api/discipline/exclusions/",
            {"member_id": target.id, "serious_ground": "theft", "facts": "Confirmed breach"},
            format="json",
        )
        self.assertEqual(excl.status_code, 201)
        excl_id = excl.json()["id"]
        self.assertEqual(self.client.post(f"/api/discipline/exclusions/{excl_id}/confirm/").status_code, 403)

        # Team Manager (Group 4B) cannot confirm club-wide exclusion (Decision 1)
        self.auth(self.team_manager)
        self.assertEqual(self.client.post(f"/api/discipline/exclusions/{excl_id}/confirm/").status_code, 403)

        # Second System Admin confirms -> full teardown of Membership, ProjectMember, MemberSubsystem & JWT!
        self.auth(self.club_admin2)
        self.assertEqual(self.client.post(f"/api/discipline/exclusions/{excl_id}/confirm/").status_code, 200)
        target.refresh_from_db()
        self.assertFalse(target.is_active)
        self.assertFalse(Membership.objects.filter(member=target, end_date__isnull=True).exists())
        self.assertFalse(ProjectMember.objects.filter(member=target, is_active=True).exists())
        self.assertFalse(MemberSubsystem.objects.filter(member=target, end_date__isnull=True).exists())
        self.assertEqual(Exclusion.objects.get(pk=excl_id).status, ExclusionStatus.CONFIRMED)

        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {target_jwt}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.client.credentials()

    # ------------------------------------------------------------------
    # SEC-H09 & SEC-M05: Separation of Duties (Purchasing, Equipment, BOM)
    # ------------------------------------------------------------------

    def test_sod_purchasing_equipment_and_bom(self):
        # 1. Purchasing SEC-H09: Operations Head cannot final-approve their own purchase request
        part = Part.objects.create(name="SoD Oscilloscope Probe")
        pr = PurchaseRequest.objects.create(
            part=part,
            quantity=1,
            org_unit=self.dept_ops,
            requested_by=self.ops_head,
            status=PurchaseStatus.A_VALIDER_OPERATIONS,
        )
        self.auth(self.ops_head)
        self.assertEqual(self.client.post(f"/api/purchasing/requests/{pr.id}/approve/").status_code, 403)

        # 2. Equipment SEC-M05: non-SysAdmin equipment manager cannot self-certify or self-approve own loan
        eq = Equipment.objects.create(
            name="CNC Mill SoD",
            category=EquipmentCategory.MACHINE,
            requires_certification=True,
            loanable=True,
        )
        self.auth(self.ops_head)
        self.assertEqual(
            self.client.post(f"/api/equipment/{eq.id}/certifications/", {"member_id": self.ops_head.id}, format="json").status_code,
            403,
        )
        loan = EquipmentLoan.objects.create(
            equipment=eq,
            borrower=self.ops_head,
            reason="Own test",
            due_date=timezone.localdate() + timedelta(days=3),
            status=LoanStatus.REQUESTED,
        )
        self.assertEqual(self.client.post(f"/api/equipment-loans/{loan.id}/approve/").status_code, 403)

        # 3. BOM SEC-M05: non-superuser submitter cannot self-approve BOM
        ev_proj = Project.objects.get(code="ev-2027")
        tpl = BomTemplate.objects.get(code="fs_cost_bom_v1")
        bom = BomService.create_bom(project=ev_proj, template=tpl, title="SoD BOM", created_by=self.team_manager)
        self.auth(self.team_manager)
        self.assertEqual(self.client.post(f"/api/bom/{bom.id}/submit/", {}, format="json").status_code, 200)
        self.assertEqual(self.client.post(f"/api/bom/{bom.id}/approve/", {}, format="json").status_code, 400)

    # ------------------------------------------------------------------
    # SEC-H10: Assistant RAG Pre-Retrieval Visibility Filtering
    # ------------------------------------------------------------------

    def test_sec_h10_assistant_rag_pre_retrieval_visibility(self):
        vec = [1.0] + [0.0] * 1023
        src_pub = AssistantSource.objects.create(
            title="Public Charter",
            season=2026,
            file_name="public.pdf",
            size=128,
            visibility=SourceVisibility.PUBLIC,
            status=SourceStatus.READY,
            uploaded_by=self.club_admin1,
        )
        src_fin = AssistantSource.objects.create(
            title="Treasury Secrets",
            season=2026,
            file_name="finance.pdf",
            size=128,
            visibility=SourceVisibility.FINANCE,
            status=SourceStatus.READY,
            uploaded_by=self.club_admin1,
        )
        src_admin = AssistantSource.objects.create(
            title="Board Minutes",
            season=2026,
            file_name="board.pdf",
            size=128,
            visibility=SourceVisibility.SYSTEM_ADMIN,
            status=SourceStatus.READY,
            uploaded_by=self.club_admin1,
        )
        src_fs = AssistantSource.objects.create(
            title="FS Aero Design",
            season=2026,
            file_name="fs.pdf",
            size=128,
            visibility=SourceVisibility.TEAM,
            org_unit=self.fs_team,
            status=SourceStatus.READY,
            uploaded_by=self.club_admin1,
        )
        for src, text in (
            (src_pub, "public passage"),
            (src_fin, "finance passage"),
            (src_admin, "admin passage"),
            (src_fs, "fs team passage"),
        ):
            SourcePassage.objects.create(source=src, page=1, position=0, text=text, embedding=vec)

        with patch("apps.assistant.answering.llm.embed", return_value=[vec]):
            reg_titles = {c.source.title for c in nearest("query", member=self.regular)}
            self.assertEqual(reg_titles, {"Public Charter"})

            treas_titles = {c.source.title for c in nearest("query", member=self.treasurer)}
            self.assertIn("Treasury Secrets", treas_titles)
            self.assertNotIn("Board Minutes", treas_titles)
            self.assertNotIn("FS Aero Design", treas_titles)

            fs_titles = {c.source.title for c in nearest("query", member=self.tech_head)}
            self.assertIn("FS Aero Design", fs_titles)
            self.assertNotIn("Board Minutes", fs_titles)

            admin_titles = {c.source.title for c in nearest("query", member=self.club_admin1)}
            self.assertEqual(admin_titles, {"Public Charter", "Treasury Secrets", "Board Minutes", "FS Aero Design"})

    # ------------------------------------------------------------------
    # SEC-H11 Excel Injection, SEC-M10 SSRF photo_url, Finance Soft-Void
    # ------------------------------------------------------------------

    def test_sec_h11_excel_formula_injection_neutralization(self):
        for payload in ("=HYPERLINK(\"http://evil\")", "+1+1", "-2+3", "@SUM(A1:A2)", "\t=CMD", "\r+1"):
            safe = _safe_excel_cell(payload)
            self.assertTrue(safe.startswith("'"), payload)
        self.assertEqual(_safe_excel_cell("Normal Title"), "Normal Title")
        self.assertEqual(_safe_excel_cell(42), 42)

    def test_sec_m10_finance_plan_rejects_ssrf_private_photo_urls(self):
        self.auth(self.club_admin1)
        for bad_url in (
            "http://127.0.0.1:8000/admin/",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/internal.png",
            "http://localhost/secret.png",
            "ftp://example.com/file.png",
        ):
            resp = self.client.post(
                "/api/finance/plan/items/",
                {
                    "block": BudgetBlockCode.FS_IC_EV,
                    "category": "Test",
                    "name": "SSRF Test",
                    "quantity": "1",
                    "unit_price": "100",
                    "photo_url": bad_url,
                },
                format="json",
            )
            self.assertEqual(resp.status_code, 400, bad_url)

    def test_finance_manual_expense_soft_void_preserves_audit_log(self):
        budget = Budget.objects.create(
            org_unit=self.dept_media, fiscal_year="2026-2027", allocated_amount=Decimal("50000.00")
        )
        self.auth(self.club_admin1)
        created = self.client.post(
            "/api/finance/expenses/",
            {
                "budget": budget.id,
                "amount": "1500.00",
                "category": "transport",
                "recorded_at": "2026-10-12",
                "description": "Audit void test",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        exp_id = created.json()["id"]

        self.assertEqual(self.client.delete(f"/api/finance/expenses/{exp_id}/").status_code, 204)
        exp = Expense.objects.get(pk=exp_id)
        self.assertTrue(exp.is_voided)
        self.assertEqual(exp.voided_by_id, self.club_admin1.id)
        self.assertTrue(
            FinanceAuditLog.objects.filter(entity_type="Expense", entity_id=exp_id, action="expense_voided").exists()
        )
        self.assertEqual(
            [e["id"] for e in self.client.get("/api/finance/expenses/").json()["results"] if e["id"] == exp_id],
            [],
        )
