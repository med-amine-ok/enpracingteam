"""Phase 1 tests: 7-group dual-lane sync, technical-team RBAC isolation (SEC-03), OrgUnit/Role/Membership CRUD,
Charter enforcement on MembershipService, SEC-11 member immutability, and canonical Project B seed verification."""

from io import StringIO

from django.contrib.auth.models import Group
from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.projects.models import Project, ProjectStatus, ProjectType

from .access import (
    is_club_admin,
    is_technical_team_admin,
    is_technical_team_admin_for_org,
    scope_of,
)
from .models import (
    Member,
    MemberRoleType,
    MemberStatus,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
    StudyLevel,
)
from .services import GroupSyncService, PREDEFINED_PERMISSION_GROUPS


class Phase1RBACAndHierarchyTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.groups, _ = GroupSyncService.sync_group_permissions()

        cls.root = OrgUnit.objects.create(
            code="enp-racing-team", name="ENP Racing Team", type=OrgUnitType.ROOT, is_system_seeded=True
        )
        cls.board = OrgUnit.objects.create(
            code="board", name="Board of Directors", type=OrgUnitType.GOVERNING_BODY,
            parent=cls.root, is_system_seeded=True,
        )
        cls.bureau = OrgUnit.objects.create(
            code="executive-bureau", name="Executive Bureau", type=OrgUnitType.GOVERNING_BODY,
            parent=cls.root, is_system_seeded=True,
        )
        cls.dept_projet = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT,
            parent=cls.root, is_system_seeded=True,
        )
        cls.dept_biz = OrgUnit.objects.create(
            code="dept-business-projects", name="Business & Innovation Department",
            type=OrgUnitType.CLUB_DEPARTMENT, parent=cls.root, is_system_seeded=True,
        )
        cls.fs_team = OrgUnit.objects.create(
            code="fs-team", name="Formula Student Team", type=OrgUnitType.TECHNICAL_TEAM,
            parent=cls.dept_projet, is_system_seeded=True,
        )
        cls.fs_elec = OrgUnit.objects.create(
            code="fs-electronics", name="Electronics", type=OrgUnitType.TECHNICAL_DEPARTMENT,
            parent=cls.fs_team, is_system_seeded=True,
        )
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team", name="MATE ROV Team", type=OrgUnitType.TECHNICAL_TEAM,
            parent=cls.dept_projet, is_system_seeded=True,
        )
        cls.rov_elec = OrgUnit.objects.create(
            code="rov-electronics", name="ROV Electronics", type=OrgUnitType.TECHNICAL_DEPARTMENT,
            parent=cls.rov_team,
        )

        cls.bureau_role = Role.objects.create(
            code="executive-bureau-member", name="Executive Bureau Member",
            role_type=MemberRoleType.ADMIN, scope=RoleScope.CLUB,
            permission_group=cls.groups["Admins"], is_leadership=True, grants_executive_bureau=True,
            is_system_seeded=True,
        )
        cls.board_role = Role.objects.create(
            code="board-member", name="Board Member",
            role_type=MemberRoleType.ADMIN, scope=RoleScope.CLUB,
            permission_group=cls.groups["Admins"], is_leadership=True, grants_executive_bureau=True,
            is_system_seeded=True,
        )
        cls.chief_eng_role = Role.objects.create(
            code="chief-engineer", name="Chief Engineer",
            role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL,
            permission_group=cls.groups["Admins"], is_leadership=True, grants_executive_bureau=True,
            is_system_seeded=True,
        )
        cls.rov_admin_role = Role.objects.create(
            code="rov-team-lead", name="ROV Team Lead",
            role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL,
            permission_group=cls.groups["Admins"], is_leadership=True, grants_executive_bureau=False,
            can_be_project_manager=True,
        )
        cls.head_role = Role.objects.create(
            code="electronics-lead-engineer", name="Electronics Lead Engineer",
            role_type=MemberRoleType.HEAD_OF_DEPARTMENT, scope=RoleScope.TECHNICAL,
            permission_group=cls.groups["Department Heads"], is_leadership=True, grants_executive_bureau=True,
            is_system_seeded=True,
        )
        cls.member_role = Role.objects.create(
            code="fs-member", name="Member",
            role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL,
            permission_group=cls.groups["Members"], is_system_seeded=True,
        )
        cls.club_member_role = Role.objects.create(
            code="club-member", name="Member",
            role_type=MemberRoleType.MEMBER, scope=RoleScope.CLUB,
            permission_group=cls.groups["Members"], is_system_seeded=True,
        )
        cls.ranking_role = Role.objects.create(
            code="ranking-admin", name="Ranking Administrator",
            role_type=MemberRoleType.MEMBER, scope=RoleScope.CLUB,
            permission_group=cls.groups["Ranking Admins"],
            is_leadership=False, grants_executive_bureau=False, is_system_seeded=True,
        )

        cls.club_admin = Member.objects.create_user(
            email="board@p1.example.invalid", first_name="Board", last_name="Admin"
        )
        Membership.objects.create(member=cls.club_admin, org_unit=cls.board, role=cls.board_role, is_primary=True)

        cls.fs_admin = Member.objects.create_user(
            email="fsadmin@p1.example.invalid", first_name="FS", last_name="Admin"
        )
        Membership.objects.create(member=cls.fs_admin, org_unit=cls.fs_team, role=cls.chief_eng_role, is_primary=True)

        cls.rov_admin = Member.objects.create_user(
            email="rovadmin@p1.example.invalid", first_name="ROV", last_name="Admin"
        )
        Membership.objects.create(member=cls.rov_admin, org_unit=cls.rov_team, role=cls.rov_admin_role, is_primary=True)

        cls.dept_head = Member.objects.create_user(
            email="head@p1.example.invalid", first_name="Elec", last_name="Head"
        )
        Membership.objects.create(member=cls.dept_head, org_unit=cls.fs_elec, role=cls.head_role, is_primary=True)

        cls.regular = Member.objects.create_user(
            email="regular@p1.example.invalid", first_name="Regular", last_name="Eng",
            phone="+213555000111",
        )
        Membership.objects.create(
            member=cls.regular, org_unit=cls.fs_elec, role=cls.member_role, member_level="main", is_primary=True
        )

    def test_sync_group_creates_7_predefined_groups_with_zero_missing_perms(self):
        groups, report = GroupSyncService.sync_group_permissions()
        self.assertEqual(set(groups.keys()), set(PREDEFINED_PERMISSION_GROUPS))
        for name, _created, count, missing in report:
            self.assertGreater(count, 0, f"Group '{name}' should have permissions")
            self.assertEqual(missing, [], f"Group '{name}' had missing permissions: {missing}")

    def test_dual_lane_sync_and_api_created_member_baseline_group(self):
        new_member = Member.objects.create_user(email="fresh@p1.example.invalid", first_name="Fresh", last_name="User")
        self.assertEqual(list(new_member.groups.values_list("name", flat=True)), ["Members"])
        self.assertFalse(new_member.is_staff)

        # Dept Head gets Department Heads + Executive Bureau seat (via grants_executive_bureau=True), NOT Admins.
        # Decision 3: ONLY System Administrators receive is_staff=True.
        self.dept_head.refresh_from_db()
        self.assertEqual(set(self.dept_head.groups.values_list("name", flat=True)), {"Department Heads"})
        self.assertFalse(self.dept_head.is_staff)
        self.assertTrue(
            Membership.objects.filter(
                member=self.dept_head, org_unit=self.bureau, role=self.bureau_role, end_date__isnull=True
            ).exists()
        )

        # Assigning ranking-admin adds Ranking Admins in Lane 2 without disturbing Department Heads in Lane 1.
        Membership.objects.create(
            member=self.dept_head, org_unit=self.root, role=self.ranking_role, is_primary=False
        )
        self.dept_head.refresh_from_db()
        self.assertEqual(
            set(self.dept_head.groups.values_list("name", flat=True)),
            {"Department Heads", "Ranking Admins"},
        )

        # ROV admin with grants_executive_bureau=False does NOT join Executive Bureau.
        self.assertFalse(
            Membership.objects.filter(
                member=self.rov_admin, org_unit=self.bureau, role=self.bureau_role, end_date__isnull=True
            ).exists()
        )

    def test_sec03_strict_club_vs_technical_team_admin_isolation(self):
        # Club admin is allowed everywhere
        self.assertTrue(is_club_admin(self.club_admin))
        self.assertTrue(is_technical_team_admin(self.club_admin, self.fs_elec))
        self.assertTrue(is_technical_team_admin(self.club_admin, self.rov_elec))

        # FS team admin is NOT a club admin and is isolated from ROV
        self.assertFalse(is_club_admin(self.fs_admin))
        self.assertTrue(is_technical_team_admin(self.fs_admin, self.fs_elec))
        self.assertFalse(is_technical_team_admin(self.fs_admin, self.rov_elec))

        # ROV team admin is NOT a club admin and is isolated from FS
        self.assertFalse(is_club_admin(self.rov_admin))
        self.assertTrue(is_technical_team_admin(self.rov_admin, self.rov_elec))
        self.assertFalse(is_technical_team_admin_for_org(self.rov_admin, self.fs_elec.id))

        # ROV admin denied on global admin APIs
        self.client.force_authenticate(self.rov_admin)
        self.assertEqual(self.client.get("/api/permission-groups/").status_code, 403)
        self.assertEqual(
            self.client.post("/api/roles/", {"name": "Sneaky", "role_type": "member", "scope": "club"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(f"/api/org-units/{self.fs_elec.id}/", {"short_name": "HACK"}, format="json").status_code,
            403,
        )

        # ROV admin CAN create and update a technical department inside rov-team
        created = self.client.post(
            "/api/org-units/",
            {
                "name": "ROV Mechanical",
                "short_name": "ROVM",
                "type": OrgUnitType.TECHNICAL_DEPARTMENT,
                "parent": self.rov_team.id,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content[:300])
        mech_id = created.json()["id"]
        patched = self.client.patch(f"/api/org-units/{mech_id}/", {"short_name": "MECH"}, format="json")
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["short_name"], "MECH")

    def test_org_unit_crud_cycle_detection_tree_and_pii_masking(self):
        self.client.force_authenticate(self.club_admin)

        # Reserved type refused
        r_bad = self.client.post("/api/org-units/", {"name": "Fake Root", "type": OrgUnitType.ROOT}, format="json")
        self.assertEqual(r_bad.status_code, 400)

        # Create technical team auto-parents to dept-projet
        r_team = self.client.post(
            "/api/org-units/",
            {"name": "Drone Team", "short_name": "DRN", "type": OrgUnitType.TECHNICAL_TEAM},
            format="json",
        )
        self.assertEqual(r_team.status_code, 201, r_team.content[:300])
        drone_id = r_team.json()["id"]
        self.assertEqual(r_team.json()["parent"], self.dept_projet.id)

        # Duplicate case-insensitive active name under same parent rejected
        r_dup = self.client.post(
            "/api/org-units/",
            {"name": "drone team", "type": OrgUnitType.TECHNICAL_TEAM},
            format="json",
        )
        self.assertEqual(r_dup.status_code, 400)

        # Cycle detection on PATCH
        self.assertEqual(
            self.client.patch(f"/api/org-units/{self.fs_team.id}/", {"parent": self.fs_elec.id}, format="json").status_code,
            400,
        )

        # Deactivation blocked when active projects exist
        Project.objects.create(
            name="Drone 2027", project_type=ProjectType.TECHNICAL, org_unit_id=drone_id, status=ProjectStatus.ACTIVE
        )
        self.assertEqual(
            self.client.patch(f"/api/org-units/{drone_id}/", {"is_active": False}, format="json").status_code,
            400,
        )

        # Tree endpoint & ?tree=true both return nested tree with member_count
        tree1 = self.client.get("/api/org-units/?tree=true").json()
        tree2 = self.client.get("/api/org-units/tree/").json()
        self.assertEqual(tree1[0]["code"], "enp-racing-team")
        self.assertEqual(len(tree1), len(tree2))
        self.assertGreaterEqual(tree1[0]["member_count"], 1)

        # SEC-08: /api/org-units/<pk>/members/ masks phone PII for non-admin outsider
        outsider = Member.objects.create_user(email="outsider@p1.example.invalid", first_name="Out", last_name="Sider")
        self.client.force_authenticate(outsider)
        members_resp = self.client.get(f"/api/org-units/{self.fs_elec.code}/members/")
        self.assertEqual(members_resp.status_code, 200)
        reg_row = next(r for r in members_resp.json() if r["id"] == self.regular.id)
        self.assertIsNone(reg_row["phone"])

    def test_roles_crud_permission_groups_and_ranking_confidentiality(self):
        self.client.force_authenticate(self.club_admin)

        pg = self.client.get("/api/permission-groups/")
        self.assertEqual(pg.status_code, 200)
        # Option B Stealth: non-superuser Club Admin sees only the 4 operational groups (3 ranking groups hidden).
        self.assertEqual(len(pg.json()), 4)
        self.assertEqual(self.client.post("/api/permission-groups/", {}, format="json").status_code, 405)
        su = Member.objects.create_superuser(email="pg-su@p1.example.invalid", first_name="Super", last_name="User")
        self.client.force_authenticate(su)
        self.assertEqual(len(self.client.get("/api/permission-groups/").json()), 7)
        self.client.force_authenticate(self.club_admin)

        # Reject non-predefined ad-hoc Django Group
        adhoc = Group.objects.create(name="Custom AdHoc")
        bad_grp = self.client.post(
            "/api/roles/",
            {"name": "Bad Role", "role_type": "member", "scope": "club", "permission_group_id": adhoc.id},
            format="json",
        )
        self.assertEqual(bad_grp.status_code, 400)

        # Create custom technical role -> grants_executive_bureau defaults False
        r_custom = self.client.post(
            "/api/roles/",
            {
                "name": "ROV Software Lead",
                "role_type": "head_of_department",
                "scope": "technical",
                "permission_group_id": self.groups["Department Heads"].id,
                "is_leadership": True,
            },
            format="json",
        )
        self.assertEqual(r_custom.status_code, 201, r_custom.content[:300])
        self.assertFalse(r_custom.json()["grants_executive_bureau"])
        custom_id = r_custom.json()["id"]

        # Safe-delete allowed on unreferenced custom role, blocked on seeded role
        self.assertEqual(self.client.delete(f"/api/roles/{self.board_role.id}/").status_code, 400)
        self.assertEqual(self.client.delete(f"/api/roles/{custom_id}/").status_code, 204)

        # Ordinary member cannot see ranking-admin on /api/roles/ or /api/roles/<id>/
        self.client.force_authenticate(self.regular)
        roles_list = self.client.get("/api/roles/").json()
        self.assertNotIn(self.ranking_role.id, [r["id"] for r in roles_list])
        self.assertEqual(self.client.get(f"/api/roles/{self.ranking_role.id}/").status_code, 404)

        # /api/auth/me/ structurally omits ranking capabilities for ordinary members
        me_data = self.client.get("/api/auth/me/").json()
        self.assertIn("capabilities", me_data)
        self.assertNotIn("ranking", me_data["capabilities"])
        self.assertFalse(me_data["capabilities"]["can_manage_roles"])

    def test_memberships_crud_sec11_and_charter_rules(self):
        self.client.force_authenticate(self.club_admin)

        # Adding a second membership with matching technical scope preserves existing primary membership
        # (club-scoped role inside a technical unit is properly rejected with 400).
        r_cross = self.client.post(
            "/api/memberships/",
            {
                "member_id": self.regular.id,
                "org_unit_id": self.rov_elec.id,
                "role_id": self.club_member_role.id,
                "member_level": "junior",
            },
            format="json",
        )
        self.assertEqual(r_cross.status_code, 400)

        r_add = self.client.post(
            "/api/memberships/",
            {
                "member_id": self.regular.id,
                "org_unit_id": self.rov_elec.id,
                "role_id": self.member_role.id,
                "member_level": "junior",
            },
            format="json",
        )
        self.assertEqual(r_add.status_code, 201, r_add.content[:300])
        m_id = r_add.json()["id"]
        self.assertFalse(r_add.json()["is_primary"])

        # Charter Art. 14: member in fs-electronics (under dept-projet) cannot join dept-business-projects
        r_art14 = self.client.post(
            "/api/memberships/",
            {
                "member_id": self.regular.id,
                "org_unit_id": self.dept_biz.id,
                "role_id": self.club_member_role.id,
                "member_level": "junior",
            },
            format="json",
        )
        self.assertEqual(r_art14.status_code, 400)
        self.assertIn("org_unit_id", r_art14.json())

        # Charter Art. 13: prep student outside dept-media without charter_exception rejected
        prep = Member.objects.create_user(
            email="prep@p1.example.invalid", first_name="Prep", last_name="Student",
            study_level=StudyLevel.PREP_1,
        )
        r_art13 = self.client.post(
            "/api/memberships/",
            {
                "member_id": prep.id,
                "org_unit_id": self.fs_elec.id,
                "role_id": self.member_role.id,
                "member_level": "junior",
            },
            format="json",
        )
        self.assertEqual(r_art13.status_code, 400)

        # SEC-11: PATCH /api/memberships/<id>/ cannot transfer membership to another member
        r_patch = self.client.patch(
            f"/api/memberships/{m_id}/",
            {"member_id": prep.id, "member_level": "main"},
            format="json",
        )
        self.assertEqual(r_patch.status_code, 200)
        self.assertEqual(r_patch.json()["member"]["id"], self.regular.id)
        self.assertEqual(r_patch.json()["member_level"], "main")

        # DELETE soft-ends membership (preserves history)
        self.assertEqual(self.client.delete(f"/api/memberships/{m_id}/").status_code, 204)
        ended = Membership.objects.get(pk=m_id)
        self.assertIsNotNone(ended.end_date)
        self.assertFalse(ended.is_primary)

    def test_members_filtering_and_me_capabilities_for_club_admin(self):
        self.client.force_authenticate(self.club_admin)
        r_filt = self.client.get(f"/api/members/?org_unit={self.fs_team.code}&level=main&search=Regular")
        self.assertEqual(r_filt.status_code, 200)
        rows = r_filt.json()["results"]
        self.assertEqual([row["id"] for row in rows], [self.regular.id])

        me_data = self.client.get("/api/auth/me/").json()
        self.assertTrue(me_data["capabilities"]["is_club_admin"])
        self.assertTrue(me_data["capabilities"]["can_manage_roles"])
        self.assertTrue(me_data["capabilities"]["can_manage_org_units"])


class Phase1CanonicalProjectBSeedTests(APITestCase):
    """Verify Project B (ENPRacingTeam101) canonical seed data, --verify, --prune safety, and mate-rov migration."""

    def test_seed_all_matches_project_b_canonical_data_and_verify_passes(self):
        out = StringIO()
        call_command("seed_all", stdout=out)

        # 17 canonical active org units (including fs-team-board under fs-team and rov-team under dept-projet)
        self.assertEqual(OrgUnit.objects.filter(is_active=True).count(), 17)
        self.assertFalse(Role.objects.filter(code="fs-team-board-member").exists())
        fs_team = OrgUnit.objects.get(code="fs-team")
        fs_board = OrgUnit.objects.get(code="fs-team-board")
        self.assertEqual(fs_board.name, "Team Board")
        self.assertEqual(fs_board.type, OrgUnitType.TECHNICAL_DEPARTMENT)
        self.assertEqual(fs_board.parent_id, fs_team.id)
        self.assertEqual(scope_of(fs_board), RoleScope.TECHNICAL)
        fs_board_pairs = set(
            Membership.objects.filter(
                org_unit=fs_board, end_date__isnull=True
            ).values_list("member__code", "role__code")
        )
        self.assertEqual(
            fs_board_pairs,
            {
                ("youcef-bengoumida", "team-lead"),
                ("aimen-hocine-hamour", "chief-engineer"),
                ("zahreddine-sebaa", "manufacturing-workshop-lead"),
                ("imane-lounis", "team-manager"),
            },
        )
        # No duplicate direct memberships on fs-team itself: all 4 leadership roles live on fs-team-board.
        self.assertEqual(Membership.objects.filter(org_unit=fs_team, end_date__isnull=True).count(), 0)
        # Primary memberships: Aimen, Zahreddine, Imane have their Team Board role as primary; Youcef has Project Manager.
        for code in ("aimen-hocine-hamour", "zahreddine-sebaa", "imane-lounis"):
            prim = Membership.objects.get(member__code=code, is_primary=True, end_date__isnull=True)
            self.assertEqual(prim.org_unit_id, fs_board.id)
        # FS Team Board membership grants FS technical-team admin scope without elevating to Club Admins.
        aimen = Member.objects.get(code="aimen-hocine-hamour")
        self.assertFalse(is_club_admin(aimen))
        self.assertTrue(is_technical_team_admin(aimen, fs_board))
        self.assertTrue(is_technical_team_admin(aimen, fs_team))
        rov = OrgUnit.objects.get(code="rov-team")
        self.assertFalse(is_technical_team_admin(aimen, rov))
        self.assertEqual(rov.name, "MATE ROV Team")
        self.assertEqual(rov.type, OrgUnitType.TECHNICAL_TEAM)
        self.assertEqual(rov.parent.code, "dept-projet")
        self.assertTrue(rov.is_system_seeded)

        biz = OrgUnit.objects.get(code="dept-business-projects")
        self.assertEqual(biz.name, "Business & Innovation Department")

        # Canonical Project B 70 real members & team-lead PM flag + 3 ranking roles + 7 groups
        self.assertEqual(Member.objects.filter(code__isnull=False).count(), 70)
        self.assertTrue(Role.objects.get(code="team-lead").can_be_project_manager)
        for rk_code in ("ranking-admin", "ranking-config-admin", "ranking-publish-admin"):
            rk = Role.objects.get(code=rk_code)
            self.assertFalse(rk.is_leadership)
            self.assertFalse(rk.grants_executive_bureau)
            self.assertEqual(rk.role_type, MemberRoleType.MEMBER)

        # Read-only --verify succeeds
        verify_out = StringIO()
        call_command("seed_all", "--verify", stdout=verify_out)
        self.assertIn("OK:", verify_out.getvalue())

        # Admin-created org unit & role survive seed_org_units --prune and seed_roles --prune
        custom_unit = OrgUnit.objects.create(
            code="rov-software", name="ROV Software", type=OrgUnitType.TECHNICAL_DEPARTMENT,
            parent=rov, is_system_seeded=False,
        )
        custom_role = Role.objects.create(
            code="rov-pilot", name="ROV Pilot", role_type=MemberRoleType.MEMBER,
            scope=RoleScope.TECHNICAL, is_system_seeded=False,
        )
        call_command("seed_org_units", "--prune", stdout=StringIO())
        call_command("seed_roles", "--prune", stdout=StringIO())
        self.assertTrue(OrgUnit.objects.filter(pk=custom_unit.pk, is_active=True).exists())
        self.assertTrue(Role.objects.filter(pk=custom_role.pk).exists())

    def test_project_department_structure_endpoint(self):
        call_command("seed_all", stdout=StringIO())
        dept_projet = OrgUnit.objects.get(code="dept-projet")

        # Unauthenticated rejected
        self.assertEqual(self.client.get(f"/api/org-units/{dept_projet.id}/structure/").status_code, 401)

        viewer = Member.objects.get(code="youcef-bengoumida")
        self.client.force_authenticate(user=viewer)

        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as queries:
            resp = self.client.get(f"/api/org-units/{dept_projet.id}/structure/")
        # A fixed number, however many projects: 4 of them read the official progress of all of them at once.
        self.assertLessEqual(len(queries), 14, f"Expected <=14 SQL queries, ran {len(queries)}")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertEqual(data["org_unit"]["code"], "dept-projet")
        self.assertEqual([h["first_name"] for h in data["department_heads"]], ["Youcef"])

        # Both Technical Programs appear under programs: fs-2027 (with EV & IC Parts) and rov-2027 (0 Parts)
        self.assertEqual([p["code"] for p in data["programs"]], ["fs-2027", "rov-2027"])
        self.assertNotIn("standalone_projects", data)
        fs_prog, rov_prog = data["programs"]
        self.assertEqual(rov_prog["hierarchy_role"], "program")
        self.assertEqual(rov_prog["parts"], [])
        self.assertEqual(rov_prog["departments"], [])
        self.assertEqual(fs_prog["code"], "fs-2027")
        self.assertEqual(fs_prog["project_manager"]["first_name"], "Youcef")
        self.assertEqual(fs_prog["project_manager"]["role_code"], "team-lead")
        self.assertEqual(
            [m["role_code"] for m in fs_prog["team_board"]],
            ["team-lead", "chief-engineer", "manufacturing-workshop-lead", "team-manager"],
        )

        self.assertEqual([p["code"] for p in fs_prog["parts"]], ["ev-2027", "ic-2027"])
        ev, ic = fs_prog["parts"]

        # EV includes Team Board, Powertrain (EV Powertrain) & Electronics (HV System / LV System trees)
        ev_depts = {d["code"]: d for d in ev["departments"]}
        self.assertEqual(set(ev_depts), {"fs-team-board", "fs-powertrain", "fs-electronics"})
        self.assertEqual(len(ev_depts["fs-team-board"]["heads"]), 4)
        self.assertEqual(ev_depts["fs-electronics"]["heads"][0]["first_name"], "Ibrahim")
        elec_subs = {s["code"]: s for s in ev_depts["fs-electronics"]["subsystems"]}
        self.assertEqual(set(elec_subs), {"ev-hv-system", "ev-lv-system"})
        self.assertEqual(len(elec_subs["ev-hv-system"]["children"]), 3)
        self.assertEqual(len(elec_subs["ev-lv-system"]["children"]), 3)
        # Main & Junior split inside HV Motors & Motor Data
        hv_motors = next(c for c in elec_subs["ev-hv-system"]["children"] if c["code"] == "ev-hv-motors-data")
        self.assertGreaterEqual(len(hv_motors["main_members"]), 1)
        self.assertGreaterEqual(len(hv_motors["junior_members"]), 1)

        # IC includes Team Board + all 5 FS engineering departments, each with its leadership & subsystems
        ic_depts = {d["code"]: d for d in ic["departments"]}
        self.assertEqual(
            set(ic_depts),
            {
                "fs-team-board",
                "fs-suspension-steering",
                "fs-chassis-ergonomics",
                "fs-powertrain",
                "fs-aerodynamics",
                "fs-electronics",
            },
        )
        for code, d in ic_depts.items():
            if code == "fs-team-board":
                self.assertEqual(len(d["heads"]), 4)
            else:
                self.assertEqual(len(d["heads"]), 1)
                self.assertGreaterEqual(len(d["subsystems"]), 2)

        # Unassigned junior member (Lamia Beddek) surfaces in Suspension & Steering
        self.assertIn("Lamia", [m["first_name"] for m in ic_depts["fs-suspension-steering"]["unassigned_junior_members"]])

    def test_parent_org_unit_contains_all_descendant_individuals_without_exception(self):
        call_command("seed_all", stdout=StringIO())
        viewer = Member.objects.get(code="youcef-bengoumida")
        self.client.force_authenticate(user=viewer)

        # 1. Root unit (ENP Racing Team) contains all 70 individuals across all org units
        root_members = self.client.get("/api/org-units/enp-racing-team/members/").json()
        self.assertEqual(len(root_members), 70)
        root_search = self.client.get("/api/members/?org_unit=enp-racing-team&page_size=200").json()
        self.assertEqual(root_search["count"], 70)
        root_name_search = self.client.get("/api/members/?search=ENP Racing Team&page_size=200").json()
        self.assertEqual(root_name_search["count"], 70)

        # 2. Formula Student Team contains all 38 individuals across Team Board + all 5 FS departments
        fs_members = self.client.get("/api/org-units/fs-team/members/").json()
        self.assertEqual(len(fs_members), 38)
        fs_by_dept_name = self.client.get("/api/members/?department=Formula Student&page_size=200").json()
        self.assertEqual(fs_by_dept_name["count"], 38)
        fs_memberships = self.client.get("/api/memberships/?org_unit=fs-team&is_active=true&page_size=200").json()
        self.assertEqual(len({m["member"]["id"] for m in fs_memberships["results"]}), 38)

        # 3. Dynamically add nested children under MATE ROV Team (zero hardcoding):
        #    rov-team -> rov-software -> rov-perception. Every parent automatically rolls them up!
        rov = OrgUnit.objects.get(code="rov-team")
        rov_sw = OrgUnit.objects.create(
            code="rov-software", name="ROV Software", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=rov
        )
        rov_perc = OrgUnit.objects.create(
            code="rov-perception", name="ROV Perception", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=rov_sw
        )
        club_member_role = Role.objects.get(code="club-member")
        m1 = Member.objects.create_user(email="rov1@example.invalid", first_name="Rov", last_name="One")
        m2 = Member.objects.create_user(email="rov2@example.invalid", first_name="Rov", last_name="Two")
        Membership.objects.create(member=m1, org_unit=rov_sw, role=club_member_role, is_primary=True)
        Membership.objects.create(member=m2, org_unit=rov_perc, role=club_member_role, is_primary=True)

        rov_members = self.client.get("/api/org-units/rov-team/members/").json()
        self.assertEqual({m["id"] for m in rov_members}, {m1.id, m2.id})
        rov_detail = self.client.get("/api/org-units/rov-team/").json()
        self.assertEqual(rov_detail["member_count"], 2)
        rov_mships = self.client.get("/api/memberships/?org_unit=rov-team&is_active=true&page_size=200").json()
        self.assertEqual({m["member"]["id"] for m in rov_mships["results"]}, {m1.id, m2.id})
        rov_direct_only = self.client.get(
            "/api/memberships/?org_unit=rov-team&is_active=true&direct_only=true&page_size=200"
        ).json()
        self.assertEqual(rov_direct_only["count"], 0)

        # Root (ENP Racing Team) automatically grew from 70 -> 72 without hardcoding!
        self.assertEqual(len(self.client.get("/api/org-units/enp-racing-team/members/").json()), 72)
        self.assertEqual(self.client.get("/api/org-units/enp-racing-team/").json()["member_count"], 72)

    def test_directory_filters_and_cascading_sub_unit_filtering(self):
        call_command("seed_all", stdout=StringIO())
        viewer = Member.objects.get(code="youcef-bengoumida")
        self.client.force_authenticate(user=viewer)

        resp = self.client.get("/api/org-units/directory-filters/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        # Root is ENP Racing Team (replaces "All units")
        self.assertEqual(data["root"]["code"], "enp-racing-team")
        self.assertEqual(data["root"]["member_count"], 70)

        # Primary club departments contain all 6 club departments (no governing bodies or FS departments)
        self.assertEqual(
            {d["code"] for d in data["club_departments"]},
            {
                "dept-business-projects",
                "dept-information-systems",
                "dept-media",
                "dept-operations",
                "dept-projet",
                "dept-training-industry",
            },
        )
        for dept in data["club_departments"]:
            self.assertFalse(dept["has_sub_unit_filter"])
            self.assertEqual(dept["sub_units"], [])

        # Project teams contain Formula Student Team and MATE ROV Team, both with cascading sub-unit filter enabled
        teams = {t["code"]: t for t in data["project_teams"]}
        self.assertEqual(set(teams.keys()), {"fs-team", "rov-team"})
        self.assertTrue(teams["fs-team"]["has_sub_unit_filter"])
        self.assertEqual(
            {s["code"] for s in teams["fs-team"]["sub_units"]},
            {
                "fs-aerodynamics",
                "fs-chassis-ergonomics",
                "fs-electronics",
                "fs-powertrain",
                "fs-suspension-steering",
                "fs-team-board",
            },
        )
        self.assertTrue(teams["rov-team"]["has_sub_unit_filter"])
        self.assertEqual(teams["rov-team"]["sub_units"], [])

        # Dynamically add child units under MATE ROV Team AND a brand-new technical team (zero hardcoding!)
        dept_projet = OrgUnit.objects.get(code="dept-projet")
        rov = OrgUnit.objects.get(code="rov-team")
        rov_sw = OrgUnit.objects.create(
            code="rov-software", name="ROV Software", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=rov
        )
        rov_perc = OrgUnit.objects.create(
            code="rov-perception", name="ROV Perception", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=rov_sw
        )
        drone = OrgUnit.objects.create(
            code="drone-team", name="Autonomous Drone Team", type=OrgUnitType.TECHNICAL_TEAM, parent=dept_projet
        )
        OrgUnit.objects.create(
            code="drone-avionics", name="Drone Avionics", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=drone
        )

        refreshed = self.client.get("/api/org-units/directory-filters/").json()
        refreshed_teams = {t["code"]: t for t in refreshed["project_teams"]}
        self.assertEqual(set(refreshed_teams.keys()), {"fs-team", "rov-team", "drone-team"})
        self.assertEqual([s["code"] for s in refreshed_teams["rov-team"]["sub_units"]], ["rov-software"])
        self.assertEqual([s["code"] for s in refreshed_teams["drone-team"]["sub_units"]], ["drone-avionics"])

        # Add alumni + nested ROV members and test GET /api/members/ with org_unit & sub_unit
        alumni = Member.objects.create_user(
            email="alumni@example.invalid", first_name="Old", last_name="Alumni", status=MemberStatus.ALUMNI
        )
        club_member_role = Role.objects.get(code="club-member")
        m_sw = Member.objects.create_user(email="rovsw@example.invalid", first_name="Rov", last_name="Soft")
        m_perc = Member.objects.create_user(email="rovperc@example.invalid", first_name="Rov", last_name="Perc")
        Membership.objects.create(member=m_sw, org_unit=rov_sw, role=club_member_role, is_primary=True)
        Membership.objects.create(member=m_perc, org_unit=rov_perc, role=club_member_role, is_primary=True)

        # Root org_unit acts as "All units" (includes alumni when status=alumni)
        root_alumni = self.client.get("/api/members/?org_unit=enp-racing-team&status=alumni&page_size=200").json()
        self.assertEqual([m["id"] for m in root_alumni["results"]], [alumni.id])

        # Cascading org_unit + sub_unit filtering on Formula Student Team & MATE ROV Team
        fs_aero = self.client.get("/api/members/?org_unit=fs-team&sub_unit=fs-aerodynamics&page_size=200").json()
        self.assertEqual(fs_aero["count"], 4)
        fs_board = self.client.get("/api/members/?org_unit=fs-team&sub_unit=fs-team-board&page_size=200").json()
        self.assertEqual(fs_board["count"], 4)
        rov_sub = self.client.get("/api/members/?org_unit=rov-team&sub_unit=rov-software&page_size=200").json()
        self.assertEqual({m["id"] for m in rov_sub["results"]}, {m_sw.id, m_perc.id})
        # Cross-team mismatch yields 0 members
        mismatch = self.client.get("/api/members/?org_unit=rov-team&sub_unit=fs-aerodynamics&page_size=200").json()
        self.assertEqual(mismatch["count"], 0)

        # Dynamic role_types & member levels metadata (zero hardcoding)
        role_types = {rt["role_type"]: rt for rt in data["role_types"]}
        self.assertEqual([rt["role_type"] for rt in data["role_types"]], ["member", "head_of_department", "admin"])
        self.assertTrue(role_types["member"]["has_level_filter"])
        self.assertEqual([lv["member_level"] for lv in role_types["member"]["levels"]], ["main", "junior"])
        self.assertFalse(role_types["head_of_department"]["has_level_filter"])
        self.assertEqual(role_types["head_of_department"]["levels"], [])
        self.assertFalse(role_types["admin"]["has_level_filter"])
        self.assertEqual(role_types["admin"]["levels"], [])

        # Single-membership intersection: FS admins are ONLY the 4 Team Board members, NOT FS dept heads
        # who also hold Executive Bureau admin memberships outside Formula Student Team.
        fs_admins = self.client.get("/api/members/?org_unit=fs-team&role_type=admin&page_size=200").json()
        self.assertEqual(fs_admins["count"], 4)
        fs_admins_ou = self.client.get("/api/org-units/fs-team/members/?role_type=admin").json()
        self.assertEqual(len(fs_admins_ou), 4)
        fs_heads = self.client.get("/api/members/?org_unit=fs-team&role_type=head_of_department&page_size=200").json()
        self.assertEqual(fs_heads["count"], 5)
        aero_admins = self.client.get(
            "/api/members/?org_unit=fs-team&sub_unit=fs-aerodynamics&role_type=admin&page_size=200"
        ).json()
        self.assertEqual(aero_admins["count"], 0)

        # Role type = member + Main vs Junior sub-filter
        fs_members_all = self.client.get("/api/members/?org_unit=fs-team&role_type=member&page_size=200").json()
        fs_members_main = self.client.get(
            "/api/members/?org_unit=fs-team&role_type=member&level=main&page_size=200"
        ).json()
        fs_members_junior = self.client.get(
            "/api/members/?org_unit=fs-team&role_type=member&level=junior&page_size=200"
        ).json()
        main_ids = {m["id"] for m in fs_members_main["results"]}
        junior_ids = {m["id"] for m in fs_members_junior["results"]}
        self.assertGreater(len(main_ids), 0)
        self.assertGreater(len(junior_ids), 0)
        self.assertTrue(main_ids.isdisjoint(junior_ids))
        self.assertEqual(fs_members_all["count"], len(main_ids | junior_ids))

        # Invalid enum values return 0 cleanly
        self.assertEqual(self.client.get("/api/members/?role_type=invalid").json()["count"], 0)
        self.assertEqual(self.client.get("/api/members/?role_type=member&level=invalid").json()["count"], 0)

    def test_seed_org_units_migrates_legacy_mate_rov_in_place(self):
        root = OrgUnit.objects.create(code="enp-racing-team", name="ENP Racing Team", type=OrgUnitType.ROOT)
        dept = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT, parent=root
        )
        legacy = OrgUnit.objects.create(code="mate-rov", name="MATE ROV", type=OrgUnitType.CLUB_POLE, parent=dept)

        call_command("seed_org_units", stdout=StringIO())
        legacy.refresh_from_db()
        self.assertEqual(legacy.code, "rov-team")
        self.assertEqual(legacy.name, "MATE ROV Team")
        self.assertEqual(legacy.type, OrgUnitType.TECHNICAL_TEAM)
        self.assertTrue(legacy.is_system_seeded)


class TechnicalOrgAndRoleScopeUnificationTests(APITestCase):
    """Regression suite for permanent removal of fs_team / fs_department / RoleScope.FS_TEAM."""

    def test_db_check_constraints_reject_legacy_org_types_and_role_scopes(self):
        from django.db import IntegrityError, transaction

        for bad_type in ("fs_team", "fs_department"):
            with self.assertRaises(IntegrityError):
                with transaction.atomic():
                    OrgUnit.objects.create(code=f"bad-{bad_type}", name=f"Bad {bad_type}", type=bad_type)

        for bad_scope in ("fs_team", "technical_project"):
            with self.assertRaises(IntegrityError):
                with transaction.atomic():
                    Role.objects.create(
                        code=f"bad-{bad_scope}",
                        name=f"Bad {bad_scope}",
                        role_type=MemberRoleType.MEMBER,
                        scope=bad_scope,
                    )

    def test_strict_role_scope_and_fs_rov_parity_in_access_ranking_health_and_me(self):
        from apps.members.access import allowed_scopes_for
        from apps.ranking.scoring import DEPARTMENT_TYPES as RANKING_DEPTS
        from apps.reporting.health import DEPARTMENT_TYPES as HEALTH_DEPTS

        dept_proj = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT
        )
        fs_team = OrgUnit.objects.create(
            code="fs-team", name="Formula Student Team", type=OrgUnitType.TECHNICAL_TEAM, parent=dept_proj
        )
        fs_elec = OrgUnit.objects.create(
            code="fs-elec", name="FS Electronics", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=fs_team
        )
        rov_team = OrgUnit.objects.create(
            code="rov-team", name="MATE ROV Team", type=OrgUnitType.TECHNICAL_TEAM, parent=dept_proj
        )
        rov_elec = OrgUnit.objects.create(
            code="rov-elec", name="ROV Electronics", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=rov_team
        )

        # Identical scope rules for FS and ROV (strict 1-to-1)
        for tech_unit in (fs_team, fs_elec, rov_team, rov_elec):
            self.assertEqual(scope_of(tech_unit), RoleScope.TECHNICAL)
            self.assertEqual(allowed_scopes_for(tech_unit), {RoleScope.TECHNICAL})
        self.assertEqual(scope_of(dept_proj), RoleScope.CLUB)
        self.assertEqual(allowed_scopes_for(dept_proj), {RoleScope.CLUB})

        # Ranking & Health include TECHNICAL_DEPARTMENT (covering both FS & MATE ROV)
        self.assertIn(OrgUnitType.TECHNICAL_DEPARTMENT, RANKING_DEPTS)
        self.assertIn(OrgUnitType.TECHNICAL_DEPARTMENT, HEALTH_DEPTS)

        # /api/auth/me/ capabilities omit dead legacy FS aliases
        admin_role = Role.objects.create(
            code="team-lead-u", name="Team Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        fs_admin = Member.objects.create_user(
            email="fs.unify.admin@example.invalid", first_name="FS", last_name="Admin"
        )
        Membership.objects.create(member=fs_admin, org_unit=fs_team, role=admin_role, is_primary=True)

        self.client.force_authenticate(fs_admin)
        caps = self.client.get("/api/auth/me/").json()["capabilities"]
        self.assertIn(fs_team.id, caps["technical_team_admin_org_ids"])
        self.assertTrue(caps["can_manage_subsystems"])
        for removed_key in ("is_fs_team_admin", "is_fs_department_head", "headed_fs_department_ids"):
            self.assertNotIn(removed_key, caps)

    def test_migration_0022_draft_normalization_helper(self):
        from importlib import import_module

        mig = import_module("apps.members.migrations.0022_unify_technical_org_types_and_role_scope")
        legacy_payload = {
            "org_structure": {"mode": "new", "new_org_unit": {"name": "FS", "type": "fs_team"}},
            "child_departments": {"new_departments": [{"name": "Aero", "type": "fs_department"}]},
            "roles": {
                "new_roles": [
                    {"name": "R1", "scope": "fs_team"},
                    {"name": "R2", "scope": "technical_project"},
                    {"name": "R3", "scope": "club"},
                ]
            },
        }
        updated, changed = mig._normalize_draft_payload(legacy_payload)
        self.assertTrue(changed)
        self.assertEqual(updated["org_structure"]["new_org_unit"]["type"], "technical_team")
        self.assertEqual(updated["child_departments"]["new_departments"][0]["type"], "technical_department")
        self.assertEqual(
            [r["scope"] for r in updated["roles"]["new_roles"]],
            ["technical", "technical", "club"],
        )
