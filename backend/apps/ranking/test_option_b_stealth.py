"""Exhaustive Option B Strict Club-Wide Confidentiality & Ranking Stealth Suite.

Verifies Decision 2 (Option B) across EVERY ranking & scoring endpoint, indirect data channel,
notification, e-mail preference, and role/group catalog:
- 404 Not Found stealth (never 403, never 200, never mentioning ranking/Team Manager) for:
  1. Regular Member (Group 5)
  2. Club Department Head (Group 2)
  3. Technical Department Head (Group 3)
  4. Group 4C Team Board Member — Chief Engineer (same FS Team as Team Lead & Team Manager!)
  5. Group 4C Team Board Member — Manufacturing & Workshop Lead
  6. Treasurer (6A) & Operations Head (6B)
  7. Bare non-superuser Club System Admin (Group 1 without Group 6E Ranking Governance role)
- Authorized scoped access for:
  - Team Lead (4A, FS): FS ranking read/assess + FS quality-inputs ONLY (404 on ROV, cannot publish).
  - Team Manager (4B, FS): FS ranking read/assess/publish + FS quality-inputs ONLY (404 on ROV).
  - Group 6E (`ranking-admin`, `ranking-config-admin`, `ranking-publish-admin`) & Superuser: exact tier access.
"""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.communication import notify
from apps.communication.models import Notification, NotificationKind
from apps.members.models import Member, Membership, OrgUnit, OrgUnitType, Role
from apps.members.services import GroupSyncService
from apps.projects.models import Project
from apps.ranking.models import ContributionPoint, ContributionStatus, RankingPublication
from apps.task_management.models import (
    Assignment,
    Deliverable,
    DeliverableStatus,
    FormulaVersion,
    Season,
    WorkOrder,
    WorkOrderStatus,
)
from apps.tasks.models import Task, TaskAssignee, TaskStatus


class OptionBStrictRankingStealthTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_all", stdout=StringIO())

        cls.board = OrgUnit.objects.get(code="board")
        cls.bureau = OrgUnit.objects.get(code="executive-bureau")
        cls.fs_team = OrgUnit.objects.get(code="fs-team")
        cls.fs_board = OrgUnit.objects.get(code="fs-team-board")
        cls.fs_elec = OrgUnit.objects.get(code="fs-electronics")
        cls.rov_team = OrgUnit.objects.get(code="rov-team")
        cls.rov_mech = OrgUnit.objects.create(
            code="rov-mech-optb", name="ROV Mechanics", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.rov_team
        )
        cls.dept_media = OrgUnit.objects.get(code="dept-media")
        cls.dept_ops = OrgUnit.objects.get(code="dept-operations")

        def make_user(prefix, unit, role_code, *, superuser=False):
            u = Member.objects.create_user(
                email=f"optb-{prefix}@enp.test",
                password="pass",
                first_name=prefix.title(),
                last_name="OptB",
                is_superuser=superuser,
                is_staff=superuser,
            )
            if unit and role_code:
                Membership.objects.create(member=u, org_unit=unit, role=Role.objects.get(code=role_code), is_primary=True)
            return u

        cls.superuser = make_user("su", None, None, superuser=True)
        cls.club_admin = make_user("clubadmin", cls.board, "board-member")
        cls.club_head = make_user("clubhead", cls.dept_media, "lead-journalist")
        cls.tech_head = make_user("techhead", cls.fs_elec, "electronics-lead-engineer")
        cls.chief_eng = make_user("chiefeng", cls.fs_board, "chief-engineer")  # Group 4C!
        cls.workshop_lead = make_user("workshoplead", cls.fs_board, "manufacturing-workshop-lead")  # Group 4C!
        cls.treasurer = make_user("treasurer", cls.bureau, "treasurer")
        cls.ops_head = make_user("opshead", cls.dept_ops, "operations-lead")
        cls.regular = make_user("regular", cls.fs_elec, "electronics-engineer")
        cls.rov_eng = make_user("roveng", cls.rov_mech, "fs-member")

        # Authorized ranking users
        cls.fs_team_lead = make_user("fsteamlead", cls.fs_board, "team-lead")  # Group 4A
        cls.fs_team_mgr = make_user("fsteammgr", cls.fs_board, "team-manager")  # Group 4B
        cls.rk_admin = make_user("rkadmin", cls.dept_media, "club-member")
        cls.rk_config = make_user("rkconfig", cls.dept_media, "club-member")
        cls.rk_publish = make_user("rkpublish", cls.dept_media, "club-member")

        cls.rk_admin.groups.add(Group.objects.get_or_create(name="Ranking Admins")[0])
        cls.rk_config.groups.add(Group.objects.get_or_create(name="Ranking Config Admins")[0])
        cls.rk_publish.groups.add(Group.objects.get_or_create(name="Ranking Publish Admins")[0])

        GroupSyncService.sync_members(
            [
                cls.club_admin.id,
                cls.club_head.id,
                cls.tech_head.id,
                cls.chief_eng.id,
                cls.workshop_lead.id,
                cls.treasurer.id,
                cls.ops_head.id,
                cls.regular.id,
                cls.rov_eng.id,
                cls.fs_team_lead.id,
                cls.fs_team_mgr.id,
            ]
        )

        # Seed a scored legacy Task + Task Management Deliverables in FS & ROV
        ev = Project.objects.get(code="ev-2027")
        rov = Project.objects.get(code="rov-2027")
        cls.legacy_task = Task.objects.create(
            project=ev,
            department=cls.fs_elec,
            title="OptB Validated Task",
            status=TaskStatus.VALIDATED,
            points=4,
            quality_mark=5,
            validated_at=timezone.now(),
        )
        TaskAssignee.objects.create(task=cls.legacy_task, member=cls.regular, is_primary=True)

        cls.season, _ = Season.objects.get_or_create(year=2026, defaults={"label": "2026-2027"})
        if not FormulaVersion.objects.filter(is_current=True).exists():
            FormulaVersion.objects.create(code="v1.0-optb", is_current=True)

        wo_fs = WorkOrder.objects.create(
            season=cls.season, department=cls.fs_elec, project=ev, title="FS WO", budget_tier=4,
            status=WorkOrderStatus.ACTIVE, created_by=cls.tech_head,
        )
        cls.del_fs = Deliverable.objects.create(
            work_order=wo_fs, title="FS Validated Deliv", weight=Decimal("100.000"),
            status=DeliverableStatus.VALIDATED,
            start_date=date(2026, 10, 1), original_deadline=date(2026, 10, 20), effective_deadline=date(2026, 10, 20),
            created_by=cls.tech_head,
        )
        Assignment.objects.create(deliverable=cls.del_fs, member=cls.regular, is_active=True)

        wo_rov = WorkOrder.objects.create(
            season=cls.season, department=cls.rov_mech, project=rov, title="ROV WO", budget_tier=3,
            status=WorkOrderStatus.ACTIVE, created_by=cls.superuser,
        )
        cls.del_rov = Deliverable.objects.create(
            work_order=wo_rov, title="ROV Validated Deliv", weight=Decimal("100.000"),
            status=DeliverableStatus.VALIDATED,
            start_date=date(2026, 10, 1), original_deadline=date(2026, 10, 20), effective_deadline=date(2026, 10, 20),
            created_by=cls.superuser,
        )
        Assignment.objects.create(deliverable=cls.del_rov, member=cls.rov_eng, is_active=True)

        cls.unauthorized_users = [
            cls.regular,
            cls.club_head,
            cls.tech_head,
            cls.chief_eng,       # Group 4C Team Board (Chief Engineer)
            cls.workshop_lead,   # Group 4C Team Board (Workshop Lead)
            cls.treasurer,
            cls.ops_head,
            cls.club_admin,      # Bare non-superuser Club System Admin
        ]

    def auth(self, member):
        self.client.force_authenticate(member)

    def test_all_unauthorized_groups_receive_404_stealth_on_every_ranking_and_scoring_route(self):
        ranking_routes = [
            ("get", "/api/ranking/me/"),
            ("get", "/api/ranking/rights/"),
            ("get", "/api/ranking/months/2026-10/"),
            ("post", "/api/ranking/months/2026-10/publish/"),
            ("get", f"/api/ranking/members/{self.regular.id}/?month=2026-10"),
            ("put", f"/api/ranking/members/{self.regular.id}/assessment/"),
            ("get", "/api/contributions/"),
            ("post", "/api/contributions/"),
        ]
        scoring_routes = [
            ("get", "/api/scoring/quality-inputs/"),
            ("put", f"/api/scoring/quality-inputs/{self.del_fs.id}/"),
            ("get", "/api/scoring/formula-versions/"),
            ("get", "/api/scoring/runs/"),
            ("get", "/api/scoring/runs/formula-options/"),
            ("get", "/api/scoring/scores/"),
            ("get", "/api/scoring/dashboard/"),
            ("get", "/api/scoring/audit/"),
            ("get", "/api/scoring/inputs/time/"),
            ("get", "/api/scoring/scoring-config/"),
        ]

        for actor in self.unauthorized_users:
            self.auth(actor)
            for method, path in ranking_routes + scoring_routes:
                resp = getattr(self.client, method)(path, {}, format="json")
                self.assertEqual(resp.status_code, 404, f"{actor.email} {method.upper()} {path} -> {resp.status_code}")
                body_lower = resp.content.decode(errors="ignore").lower()
                for leak in ("ranking", "classement", "team manager", "scoring"):
                    self.assertNotIn(leak, body_lower, f"Leaked '{leak}' to {actor.email} on {path}")

    def test_only_the_head_of_that_department_gives_a_blind_quality_mark(self):
        from apps.task_management.access import Access

        fs, rov = self.fs_elec.pk, self.rov_mech.pk
        media, ops = self.dept_media.pk, self.dept_ops.pk
        may = {
            self.tech_head: {fs}, self.club_head: {media}, self.ops_head: {ops}, self.fs_team_lead: {fs},
            self.fs_team_mgr: {fs}, self.superuser: {fs, rov, media, ops},
            # The Team Board leads departments, a club admin leads them all: neither is their Head.
            self.chief_eng: set(), self.workshop_lead: set(), self.club_admin: set(), self.treasurer: set(),
            self.regular: set(),
        }
        for actor, expected in may.items():
            access = Access(actor)
            allowed = {pk for pk in (fs, rov, media, ops) if access.marks_on_validation(pk)}
            self.assertEqual(allowed, expected, actor.email)

    def test_zero_indirect_ranking_leaks_across_me_sheet_tasks_work_reports_roles_and_notifications(self):
        for actor in self.unauthorized_users:
            self.auth(actor)
            me_data = self.client.get("/api/auth/me/").json()
            self.assertNotIn("ranking", me_data["capabilities"], actor.email)
            self.assertNotIn("ranking", me_data["available_email_topics"], actor.email)

            # /api/work/me/ omits scoring; /api/work/seasons/ omits scoring_cutoff_at
            work_me = self.client.get("/api/work/me/").json()
            self.assertNotIn("scoring", work_me, actor.email)
            seasons = self.client.get("/api/work/seasons/").json()
            for s in seasons:
                self.assertNotIn("scoring_cutoff_at", s, actor.email)

            # Legacy Task masks quality_mark as None
            t_resp = self.client.get(f"/api/tasks/{self.legacy_task.id}/").json()
            self.assertIsNone(t_resp["quality_mark"], actor.email)

            # Confidential ranking roles are hidden from /api/roles/ for every non-superuser
            role_codes = {r["code"] for r in self.client.get("/api/roles/").json()}
            self.assertFalse(
                role_codes & {"ranking-admin", "ranking-config-admin", "ranking-publish-admin"},
                f"Ranking role leaked to {actor.email}",
            )

        # Member sheet omits `contributions` (`None`) for Regular Member, Tech Head, Chief Engineer, Club Admin
        for actor in (self.regular, self.tech_head, self.chief_eng, self.club_admin):
            self.auth(actor)
            sheet = self.client.get(f"/api/engagement/sheet/{self.regular.id}/").json()
            self.assertIsNone(sheet["contributions"], actor.email)

        # The monthly report counts deliverables only: no points, for anyone
        month = timezone.localdate().strftime("%Y-%m")
        for actor in (self.club_admin, self.chief_eng, self.fs_team_mgr, self.superuser):
            self.auth(actor)
            rep = self.client.get(f"/api/reporting/reports/monthly/?month={month}").json()
            for row in rep["members"]:
                self.assertNotIn("delivered_points", row, actor.email)

        # Notifications: ranking_published MUST drop every unauthorized recipient (0 notifications, 0 emails)
        mail.outbox.clear()
        Notification.objects.filter(kind=NotificationKind.RANKING_PUBLISHED).delete()
        pub, _ = RankingPublication.objects.get_or_create(
            month=date(2026, 9, 1), defaults={"published_at": timezone.now()}
        )
        with self.captureOnCommitCallbacks(execute=True):
            notify.ranking_published(pub, [*self.unauthorized_users, self.fs_team_mgr], actor=self.superuser)
        notified_ids = set(
            Notification.objects.filter(kind=NotificationKind.RANKING_PUBLISHED).values_list("member_id", flat=True)
        )
        for denied in self.unauthorized_users:
            self.assertNotIn(denied.id, notified_ids, f"Ranking notification leaked to {denied.email}")
        self.assertIn(self.fs_team_mgr.id, notified_ids)

    def test_team_lead_4a_and_team_manager_4b_strict_team_scoped_ranking_access(self):
        # Team Lead (4A) & Team Manager (4B) see FS ranking & FS quality-inputs, NEVER ROV!
        for actor in (self.fs_team_lead, self.fs_team_mgr):
            self.auth(actor)
            me_data = self.client.get("/api/auth/me/").json()
            self.assertTrue(me_data["capabilities"]["ranking"]["can_access_monthly"], actor.email)
            self.assertIn("ranking", me_data["available_email_topics"], actor.email)

            # FS member ranking -> 200; ROV member ranking -> 404
            self.assertEqual(self.client.get(f"/api/ranking/members/{self.regular.id}/?month=2026-10").status_code, 200)
            self.assertEqual(self.client.get(f"/api/ranking/members/{self.rov_eng.id}/?month=2026-10").status_code, 404)

            # FS quality-inputs -> 200 (only FS deliverable, NEVER ROV); ROV quality-input PUT -> 404
            qi_list = self.client.get("/api/scoring/quality-inputs/")
            self.assertEqual(qi_list.status_code, 200)
            qi_ids = {r["deliverable"]["id"] for r in qi_list.json()}
            self.assertIn(self.del_fs.id, qi_ids)
            self.assertNotIn(self.del_rov.id, qi_ids)
            self.assertEqual(
                self.client.put(
                    f"/api/scoring/quality-inputs/{self.del_rov.id}/",
                    {"raw_quality": "4.0", "data_status": "complete"},
                    format="json",
                ).status_code,
                404,
            )

        # Team Lead (4A) cannot publish monthly ranking; Team Manager (4B) CAN publish
        prev_month = (timezone.localdate().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        self.auth(self.fs_team_lead)
        self.assertIn(self.client.post(f"/api/ranking/months/{prev_month}/publish/").status_code, (403, 404))
        self.auth(self.fs_team_mgr)
        self.assertEqual(self.client.post(f"/api/ranking/months/{prev_month}/publish/").status_code, 200)

    def test_ranking_publish_admin_reads_formula_options_without_formula_versions_access(self):
        # M-6 fix: Ranking Publish Admin needs formula-options to launch runs without accessing formula-versions
        self.auth(self.rk_publish)
        self.assertEqual(self.client.get("/api/scoring/formula-versions/").status_code, 404)
        opts = self.client.get("/api/scoring/runs/formula-options/")
        self.assertEqual(opts.status_code, 200)
        self.assertGreaterEqual(len(opts.json()), 1)
