"""Phase 2 tests: Project hierarchy, safe delete, scoped ProjectMember CRUD & SEC-03 isolation,
Dual-Path Project Creation Wizard (Club & Technical, optimistic lock, idempotency, atomic rollback),
and canonical Project B seed_projects + seed_all --verify + seed_demo coexistence."""
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.db import IntegrityError
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.members.models import (
    Member,
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
)
from apps.projects.models import (
    Project,
    ProjectHierarchyRole,
    ProjectMember,
    ProjectMemberScope,
    ProjectStatus,
    ProjectType,
    ProjectWizardDraft,
    WizardDraftStatus,
)
from apps.projects.services import ProjectWizardService
from apps.projects.work_fixtures import build_team, person
from apps.subsystems.models import LifecycleStep, MemberSubsystem, Subsystem
from apps.task_management.models import ProjectDepartment, Season
from apps.tasks.models import Task


class Phase2ProjectHierarchyAndDeleteTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        cls.dept_projet = OrgUnit.objects.create(
            code="dept-projet",
            name="Project Department",
            type=OrgUnitType.CLUB_DEPARTMENT,
        )
        cls.t.fs_team.parent = cls.dept_projet
        cls.t.fs_team.save(update_fields=["parent"])
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team",
            name="MATE ROV Team",
            type=OrgUnitType.TECHNICAL_TEAM,
            parent=cls.dept_projet,
        )
        cls.season = Season.objects.create(
            code="s2026-2027", year=2027, label="2026-2027", is_active=True
        )
        cls.fs_program = Project.objects.create(
            code="t-fs-2027",
            key="TFS27",
            name="FS Program 2027",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.t.manager,
            season=cls.season,
        )

    def as_member(self, member):
        self.client.force_authenticate(member)

    def test_hierarchy_create_filters_and_department_sync(self):
        self.as_member(self.t.admin)
        resp = self.client.post(
            "/api/projects/",
            {
                "name": "EV Car 2027",
                "code": "t-ev-2027",
                "key": "TEV27",
                "project_type": ProjectType.TECHNICAL,
                "hierarchy_role": ProjectHierarchyRole.PART,
                "parent_project_id": self.fs_program.id,
                "org_unit_id": self.t.fs_team.id,
                "department_ids": [self.t.electronics.id],
                "season_id": self.season.id,
                "status": ProjectStatus.ACTIVE,
                "project_manager_id": self.t.manager.id,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        data = resp.json()
        self.assertEqual(data["project_type"], ProjectType.TECHNICAL)
        self.assertEqual(data["hierarchy_role"], ProjectHierarchyRole.PART)
        self.assertEqual(data["parent_project"]["id"], self.fs_program.id)
        self.assertEqual(data["participating_departments"], [self.t.electronics.id])
        self.assertTrue(
            ProjectDepartment.objects.filter(
                project_id=data["id"], org_unit_id=self.t.electronics.id
            ).exists()
        )
        # Active PM row was auto-synced
        self.assertTrue(
            ProjectMember.objects.filter(
                project_id=data["id"],
                member=self.t.manager,
                is_project_manager=True,
                is_active=True,
            ).exists()
        )

        # Canonical filters work cleanly
        children = self.client.get(f"/api/projects/?parent_project={self.fs_program.id}").json()["results"]
        self.assertEqual([p["id"] for p in children], [data["id"]])

        programs = self.client.get("/api/projects/?hierarchy_role=program").json()["results"]
        self.assertIn(self.fs_program.id, [p["id"] for p in programs])
        self.assertNotIn(data["id"], [p["id"] for p in programs])

        parts = self.client.get("/api/projects/?project_type=technical&hierarchy_role=part").json()["results"]
        self.assertEqual([p["id"] for p in parts], [data["id"]])

        # Legacy ?project_kind= query parameter remains backward compatible
        legacy_programs = self.client.get("/api/projects/?project_kind=technical_program").json()["results"]
        self.assertIn(self.fs_program.id, [p["id"] for p in legacy_programs])

        top_level = self.client.get("/api/projects/?parent_project=none").json()["results"]
        self.assertNotIn(data["id"], [p["id"] for p in top_level])

        searched = self.client.get("/api/projects/?search=TEV27").json()["results"]
        self.assertEqual([p["id"] for p in searched], [data["id"]])

        # Club projects strictly require hierarchy_role=None (reject program/part/standalone)
        bad_club_prog = self.client.post(
            "/api/projects/",
            {
                "name": "Club Outreach Program 2027",
                "hierarchy_role": ProjectHierarchyRole.PROGRAM,
                "org_unit_id": self.t.office.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(bad_club_prog.status_code, 400)
        self.assertIn("hierarchy_role", bad_club_prog.json())

        good_club_resp = self.client.post(
            "/api/projects/",
            {
                "name": "Club Outreach Event 2027",
                "org_unit_id": self.t.office.id,
                "related_technical_project_id": self.fs_program.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(good_club_resp.status_code, 201, good_club_resp.content)
        self.assertEqual(good_club_resp.json()["project_type"], ProjectType.CLUB)
        self.assertIsNone(good_club_resp.json()["hierarchy_role"])
        self.assertEqual(good_club_resp.json()["related_technical_project"]["id"], self.fs_program.id)

        # Cannot downgrade a Technical Program while child Parts still exist
        downgrade = self.client.patch(
            f"/api/projects/{self.fs_program.id}/",
            {"hierarchy_role": ProjectHierarchyRole.PART, "parent_project_id": self.t.ev.id},
            format="json",
        )
        self.assertEqual(downgrade.status_code, 400)
        self.assertIn("hierarchy_role", downgrade.json())

        # Backward-compatible write shim: legacy category='club_project' creates a Club project with hierarchy_role=None
        legacy_club = self.client.post(
            "/api/projects/",
            {
                "name": "Legacy Club Payload",
                "category": "club_project",
                "org_unit_id": self.t.office.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(legacy_club.status_code, 201, legacy_club.content)
        self.assertEqual(legacy_club.json()["project_type"], ProjectType.CLUB)
        self.assertIsNone(legacy_club.json()["hierarchy_role"])

    def test_hierarchy_rejects_invalid_parent_org_mismatch_and_type_mismatch(self):
        self.as_member(self.t.admin)
        existing_part = Project.objects.create(
            name="Existing Part",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=self.fs_program,
            org_unit=self.t.fs_team,
            status=ProjectStatus.PLANNED,
        )
        existing_club = Project.objects.create(
            name="Existing Club",
            project_type=ProjectType.CLUB,
            hierarchy_role=None,
            org_unit=self.t.office,
            status=ProjectStatus.PLANNED,
        )
        # Non-program parent (Part and Club) rejected
        for invalid_parent in (existing_part, existing_club):
            bad_parent = self.client.post(
                "/api/projects/",
                {
                    "name": "Bad Part",
                    "project_type": ProjectType.TECHNICAL,
                    "hierarchy_role": ProjectHierarchyRole.PART,
                    "parent_project_id": invalid_parent.id,
                    "org_unit_id": self.t.fs_team.id,
                    "status": ProjectStatus.PLANNED,
                },
                format="json",
            )
            self.assertEqual(bad_parent.status_code, 400)
            self.assertIn("parent_project_id", bad_parent.json())

        # Obsolete 'standalone' value rejected
        bad_standalone = self.client.post(
            "/api/projects/",
            {
                "name": "Obsolete Standalone",
                "project_type": ProjectType.TECHNICAL,
                "hierarchy_role": "standalone",
                "org_unit_id": self.t.fs_team.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(bad_standalone.status_code, 400)
        self.assertIn("hierarchy_role", bad_standalone.json())

        # Orphan Part without parent_project_id rejected
        orphan_part = self.client.post(
            "/api/projects/",
            {
                "name": "Orphan Part",
                "project_type": ProjectType.TECHNICAL,
                "hierarchy_role": ProjectHierarchyRole.PART,
                "org_unit_id": self.t.fs_team.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(orphan_part.status_code, 400)
        self.assertIn("parent_project_id", orphan_part.json())

        # Mismatched org_unit vs parent_project rejected
        bad_org = self.client.post(
            "/api/projects/",
            {
                "name": "Wrong Org Part",
                "project_type": ProjectType.TECHNICAL,
                "hierarchy_role": ProjectHierarchyRole.PART,
                "parent_project_id": self.fs_program.id,
                "org_unit_id": self.rov_team.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(bad_org.status_code, 400)
        self.assertIn("org_unit_id", bad_org.json())

        # Mismatched project_type vs org_unit rejected (club on fs-team; technical on club_department)
        club_on_tech = self.client.post(
            "/api/projects/",
            {
                "name": "Wrong Type Tech",
                "project_type": ProjectType.CLUB,
                "org_unit_id": self.t.fs_team.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(club_on_tech.status_code, 400)
        self.assertIn("project_type", club_on_tech.json())

        tech_on_club = self.client.post(
            "/api/projects/",
            {
                "name": "Wrong Type Club",
                "project_type": ProjectType.TECHNICAL,
                "org_unit_id": self.t.office.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(tech_on_club.status_code, 400)
        self.assertIn("project_type", tech_on_club.json())

        # DB-level CheckConstraint prevents orphan Part even via direct ORM insert
        with self.assertRaises(IntegrityError):
            Project.objects.create(
                name="DB Orphan Part",
                project_type=ProjectType.TECHNICAL,
                hierarchy_role=ProjectHierarchyRole.PART,
                parent_project=None,
                org_unit=self.t.fs_team,
                status=ProjectStatus.PLANNED,
            )

    def test_safe_delete_permissions_and_blocking_relations(self):
        empty = Project.objects.create(
            name="Empty Project",
            project_type=ProjectType.CLUB,
            hierarchy_role=None,
            org_unit=self.t.office,
            status=ProjectStatus.PLANNED,
            project_manager=self.t.manager,
        )
        # Manager and regular member cannot delete
        for who in (self.t.manager, self.t.outsider, self.t.lead):
            self.as_member(who)
            self.assertEqual(self.client.delete(f"/api/projects/{empty.id}/").status_code, 403)

        # Club admin blocked when linked tasks or sub_projects exist
        self.as_member(self.t.admin)
        Task.objects.create(project=empty, title="Linked task")
        blocked = self.client.delete(f"/api/projects/{empty.id}/")
        self.assertEqual(blocked.status_code, 400)
        self.assertEqual(blocked.json()["blocking_relations"]["tasks"], 1)

        # Once unlinked, delete succeeds cleanly
        empty.tasks.all().delete()
        ok = self.client.delete(f"/api/projects/{empty.id}/")
        self.assertEqual(ok.status_code, 204)
        self.assertFalse(Project.objects.filter(pk=empty.id).exists())


class Phase2ScopedProjectMemberTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        cls.dept_projet = OrgUnit.objects.create(
            code="dept-projet",
            name="Project Department",
            type=OrgUnitType.CLUB_DEPARTMENT,
        )
        cls.t.fs_team.parent = cls.dept_projet
        cls.t.fs_team.save(update_fields=["parent"])
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team",
            name="MATE ROV Team",
            type=OrgUnitType.TECHNICAL_TEAM,
            parent=cls.dept_projet,
        )
        cls.rov_dept = OrgUnit.objects.create(
            code="rov-controls",
            name="ROV Controls",
            type=OrgUnitType.TECHNICAL_DEPARTMENT,
            parent=cls.rov_team,
        )
        cls.pm_role = Role.objects.get(code="t-manager")
        cls.member_role = Role.objects.get(code="t-engineer")
        cls.rov_admin_role = Role.objects.create(
            code="t-rov-admin",
            name="ROV Admin",
            role_type=MemberRoleType.ADMIN,
            scope=RoleScope.TECHNICAL_PROJECT,
            is_leadership=True,
            can_be_project_manager=True,
        )
        cls.rov_admin = person("rovadmin")
        Membership.objects.create(
            member=cls.rov_admin, org_unit=cls.rov_team, role=cls.rov_admin_role
        )
        cls.rov_project = Project.objects.create(
            code="t-rov-2027",
            name="MATE ROV Test",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.rov_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.rov_admin,
        )
        ProjectMember.objects.create(
            project=cls.rov_project,
            member=cls.rov_admin,
            role_ref=cls.rov_admin_role,
            role=cls.rov_admin_role.name,
            is_project_manager=True,
            is_active=True,
        )

    def as_member(self, member):
        self.client.force_authenticate(member)

    def test_scoped_member_crud_atomic_pm_swap_and_pii_safety(self):
        self.as_member(self.t.admin)
        # Add scoped department member
        add_resp = self.client.post(
            f"/api/projects/{self.t.ev.id}/members/",
            {
                "member_id": self.t.engineer.id,
                "role_ref_id": self.member_role.id,
                "scope_type": ProjectMemberScope.DEPARTMENT,
                "org_unit_id": self.t.electronics.id,
            },
            format="json",
        )
        self.assertEqual(add_resp.status_code, 201, add_resp.content)
        row = add_resp.json()
        self.assertEqual(row["scope_type"], ProjectMemberScope.DEPARTMENT)
        self.assertEqual(row["org_unit"]["id"], self.t.electronics.id)
        # SEC-08: member & assigned_by never leak email/phone
        self.assertNotIn("email", row["member"])
        self.assertNotIn("phone", row["member"])
        self.assertNotIn("email", row["assigned_by"])

        # Cross-subtree org_unit rejected on technical project
        cross = self.client.post(
            f"/api/projects/{self.t.ev.id}/members/",
            {
                "member_id": self.t.outsider.id,
                "scope_type": ProjectMemberScope.DEPARTMENT,
                "org_unit_id": self.rov_dept.id,
            },
            format="json",
        )
        self.assertEqual(cross.status_code, 400)
        self.assertIn("org_unit_id", cross.json())

        # Atomic PM swap on rov_project
        no_replace = self.client.post(
            f"/api/projects/{self.rov_project.id}/members/",
            {
                "member_id": self.t.manager.id,
                "role_ref_id": self.pm_role.id,
                "is_project_manager": True,
            },
            format="json",
        )
        self.assertEqual(no_replace.status_code, 400)

        swap = self.client.post(
            f"/api/projects/{self.rov_project.id}/members/",
            {
                "member_id": self.t.manager.id,
                "role_ref_id": self.pm_role.id,
                "is_project_manager": True,
                "replace_project_manager": True,
            },
            format="json",
        )
        self.assertEqual(swap.status_code, 201, swap.content)
        self.rov_project.refresh_from_db()
        self.assertEqual(self.rov_project.project_manager_id, self.t.manager.id)
        self.assertEqual(
            ProjectMember.objects.filter(
                project=self.rov_project, is_project_manager=True, is_active=True
            ).count(),
            1,
        )

        # Cannot remove sole active PM of an active project
        pm_id = swap.json()["id"]
        rm_pm = self.client.delete(f"/api/projects/{self.rov_project.id}/members/{pm_id}/")
        self.assertEqual(rm_pm.status_code, 400)

        # Soft-ending a regular member preserves historical row
        rm_reg = self.client.delete(f"/api/projects/{self.t.ev.id}/members/{row['id']}/")
        self.assertEqual(rm_reg.status_code, 204)
        pm_obj = ProjectMember.objects.get(pk=row["id"])
        self.assertFalse(pm_obj.is_active)
        self.assertIsNotNone(pm_obj.end_date)

    def test_sec03_technical_team_admin_isolation_on_project_members(self):
        # ROV team admin CAN manage ROV project team & PM...
        self.as_member(self.rov_admin)
        ok_rov = self.client.post(
            f"/api/projects/{self.rov_project.id}/members/",
            {
                "member_id": self.t.outsider.id,
                "role": "ROV Controls Engineer",
                "scope_type": ProjectMemberScope.DEPARTMENT,
                "org_unit_id": self.rov_dept.id,
            },
            format="json",
        )
        self.assertEqual(ok_rov.status_code, 201, ok_rov.content)

        # ...but gets 403 on Formula Student project!
        denied_fs = self.client.post(
            f"/api/projects/{self.t.ev.id}/members/",
            {"member_id": self.t.outsider.id, "role": "Intruder"},
            format="json",
        )
        self.assertEqual(denied_fs.status_code, 403)

        # Project Manager can add regular members on their project, but CANNOT swap PM!
        self.as_member(self.t.manager)
        ok_add = self.client.post(
            f"/api/projects/{self.t.ev.id}/members/",
            {"member_id": self.t.outsider.id, "role": "Helper"},
            format="json",
        )
        self.assertEqual(ok_add.status_code, 201)
        denied_swap = self.client.post(
            f"/api/projects/{self.t.ev.id}/members/",
            {
                "member_id": self.t.lead.id,
                "role_ref_id": self.pm_role.id,
                "is_project_manager": True,
                "replace_project_manager": True,
            },
            format="json",
        )
        self.assertEqual(denied_swap.status_code, 403)


class Phase2ProjectWizardTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        cls.dept_projet = OrgUnit.objects.create(
            code="dept-projet",
            name="Project Department",
            type=OrgUnitType.CLUB_DEPARTMENT,
        )
        cls.t.fs_team.parent = cls.dept_projet
        cls.t.fs_team.save(update_fields=["parent"])
        cls.season = Season.objects.create(
            code="s2026-2027", year=2027, label="2026-2027", is_active=True
        )
        cls.step1, _ = LifecycleStep.objects.get_or_create(
            step_order=1, defaults={"name": "Étude & recherche"}
        )
        cls.step2, _ = LifecycleStep.objects.get_or_create(
            step_order=2, defaults={"name": "Conception CAD"}
        )
        cls.members_group, _ = Group.objects.get_or_create(name="Members")
        cls.heads_group, _ = Group.objects.get_or_create(name="Department Heads")
        cls.pm_group, _ = Group.objects.get_or_create(name="Project Managers")
        cls.board = OrgUnit.objects.create(
            code="board", name="Board of Directors", type=OrgUnitType.GOVERNING_BODY
        )
        cls.board_role = Role.objects.create(
            code="t-board-wizard",
            name="Board Member",
            role_type=MemberRoleType.ADMIN,
            scope=RoleScope.CLUB,
            is_leadership=True,
            grants_executive_bureau=True,
        )
        cls.other_admin = person("admin2")
        Membership.objects.create(
            member=cls.other_admin,
            org_unit=cls.board,
            role=cls.board_role,
        )
        cls.superuser = Member.objects.create_superuser(
            email="super.wizard@example.invalid",
            password="unused-password-123!",
            first_name="Super",
            last_name="Admin",
        )

    def as_member(self, member):
        self.client.force_authenticate(member)

    def test_wizard_permissions_optimistic_lock_and_email_check(self):
        # Non-club-admins blocked from bootstrap and drafts
        for who in (self.t.outsider, self.t.lead, self.t.manager):
            self.as_member(who)
            self.assertEqual(self.client.get("/api/projects/wizard/bootstrap/").status_code, 403)
            self.assertEqual(self.client.post("/api/projects/wizard/drafts/", {}, format="json").status_code, 403)

        self.as_member(self.t.admin)
        boot = self.client.get("/api/projects/wizard/bootstrap/")
        self.assertEqual(boot.status_code, 200, boot.content)
        self.assertEqual(boot.json()["defaults"]["project_department_id"], self.dept_projet.id)
        self.assertEqual(len(boot.json()["permission_groups"]), 7)

        draft_resp = self.client.post(
            "/api/projects/wizard/drafts/", {"workflow_type": "club"}, format="json"
        )
        self.assertEqual(draft_resp.status_code, 201)
        draft_id = draft_resp.json()["id"]

        # Another club admin cannot access someone else's draft; superuser CAN
        self.as_member(self.other_admin)
        self.assertEqual(self.client.get(f"/api/projects/wizard/drafts/{draft_id}/").status_code, 403)
        self.as_member(self.superuser)
        self.assertEqual(self.client.get(f"/api/projects/wizard/drafts/{draft_id}/").status_code, 200)

        # Optimistic locking: save v1 -> v2, then stale v1 -> 409 Conflict
        self.as_member(self.t.admin)
        step1 = self.client.patch(
            f"/api/projects/wizard/drafts/{draft_id}/steps/basics/",
            {
                "version": 1,
                "data": {"name": "ENP Open Day", "project_type": "club", "hierarchy_role": None, "key": "OPD27"},
            },
            format="json",
        )
        self.assertEqual(step1.status_code, 200)
        self.assertEqual(step1.json()["draft"]["version"], 2)

        stale = self.client.patch(
            f"/api/projects/wizard/drafts/{draft_id}/steps/basics/",
            {"version": 1, "data": {"name": "Stale", "project_type": "club"}},
            format="json",
        )
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["current_version"], 2)

        # Check emails
        emails = self.client.post(
            f"/api/projects/wizard/drafts/{draft_id}/check-emails/",
            {"emails": [self.t.engineer.email, "fresh.invite@example.invalid", "not-an-email"]},
            format="json",
        )
        self.assertEqual(emails.status_code, 200)
        self.assertEqual(len(emails.json()["existing"]), 1)
        self.assertEqual(emails.json()["available"], ["fresh.invite@example.invalid"])
        self.assertEqual(emails.json()["invalid"], ["not-an-email"])

    def test_club_workflow_commit_idempotency_and_rollback(self):
        self.as_member(self.t.admin)
        draft = self.client.post(
            "/api/projects/wizard/drafts/", {"workflow_type": "club"}, format="json"
        ).json()
        did = draft["id"]
        v = draft["version"]

        steps = [
            (
                "basics",
                {
                    "name": "ENP Innovation Summit",
                    "code": "enp-summit-2027",
                    "key": "SUM27",
                    "project_type": "club",
                    "hierarchy_role": None,
                    "season_id": self.season.id,
                    "description": "Annual club summit",
                },
            ),
            (
                "org_structure",
                {
                    "mode": "new",
                    "new_org_unit": {
                        "temp_id": "tmp-org-1",
                        "name": "Summit Organizing Pole",
                        "short_name": "SUMMIT",
                        "type": OrgUnitType.CLUB_POLE,
                    },
                },
            ),
            (
                "roles",
                {
                    "new_roles": [
                        {
                            "temp_id": "tmp-role-head",
                            "name": "Summit Lead",
                            "permission_group_id": self.heads_group.id,
                            "org_unit_ref": "tmp-org-1",
                            "is_project_specific": True,
                        },
                        {
                            "temp_id": "tmp-role-1",
                            "name": "Summit Coordinator",
                            "permission_group_id": self.members_group.id,
                            "org_unit_ref": "tmp-org-1",
                            "is_project_specific": True,
                        },
                    ]
                },
            ),
            (
                "roster",
                {
                    "existing_member_ids": [self.t.manager.id, self.t.engineer.id],
                    "new_members": [
                        {
                            "temp_id": "tmp-mem-1",
                            "email": "guest.summit@example.invalid",
                            "first_name": "Nadia",
                            "last_name": "Guest",
                        }
                    ],
                },
            ),
            (
                "assignments",
                {
                    "project_manager_ref": self.t.manager.id,
                    "org_memberships": [
                        {
                            "member_ref": self.t.manager.id,
                            "org_unit_ref": "tmp-org-1",
                            "role_ref": "tmp-role-head",
                        },
                        {
                            "member_ref": self.t.engineer.id,
                            "org_unit_ref": "tmp-org-1",
                            "role_ref": "tmp-role-1",
                            "is_primary": True,  # must preserve engineer's existing primary!
                        },
                        {
                            "member_ref": "tmp-mem-1",
                            "org_unit_ref": "tmp-org-1",
                            "role_ref": "tmp-role-1",
                            "is_primary": True,
                        },
                    ],
                    "project_members": [
                        {
                            "member_ref": "tmp-mem-1",
                            "role_ref": "tmp-role-1",
                            "scope_type": ProjectMemberScope.PROJECT,
                        }
                    ],
                },
            ),
        ]
        for step_key, data in steps:
            r = self.client.patch(
                f"/api/projects/wizard/drafts/{did}/steps/{step_key}/",
                {"version": v, "data": data},
                format="json",
            )
            self.assertEqual(r.status_code, 200, (step_key, r.content))
            v = r.json()["draft"]["version"]

        # Dry-run validate passes with primary preservation warning
        val = self.client.post(f"/api/projects/wizard/drafts/{did}/validate/")
        self.assertEqual(val.status_code, 200)
        self.assertTrue(val.json()["is_valid"], val.json()["errors"])
        self.assertTrue(any(w["field"] == "is_primary" for w in val.json()["warnings"]))

        # Atomic rollback test before real commit: hook raises -> 0 created rows & 0 welcome emails
        with patch("apps.communication.emails.send_welcome_email") as mock_email:
            with self.assertRaises(RuntimeError):
                ProjectWizardService.commit(
                    actor=self.t.admin,
                    draft_id=did,
                    _after_step_hook=lambda _p: (_ for _ in ()).throw(RuntimeError("boom")),
                )
            self.assertFalse(Project.objects.filter(code="enp-summit-2027").exists())
            self.assertFalse(Member.objects.filter(email="guest.summit@example.invalid").exists())
            mock_email.enqueue.assert_not_called()

        # Real commit + idempotency replay + conflicting key
        with patch("apps.communication.emails.send_welcome_email") as mock_email:
            with self.captureOnCommitCallbacks(execute=True):
                commit1 = self.client.post(
                    f"/api/projects/wizard/drafts/{did}/commit/",
                    {"target_status": "active", "send_invitation_emails": True},
                    format="json",
                    HTTP_IDEMPOTENCY_KEY="idem-summit-001",
                )
            self.assertEqual(commit1.status_code, 201, commit1.content)
            self.assertFalse(commit1.json()["idempotent_replay"])
            project_id = commit1.json()["project"]["id"]
            self.assertEqual(commit1.json()["project"]["key"], "SUM27")
            self.assertEqual(mock_email.enqueue.call_count, 1)

        # Engineer kept their original primary membership in Electronics
        self.assertEqual(
            Membership.objects.filter(
                member=self.t.engineer, is_primary=True, end_date__isnull=True
            ).count(),
            1,
        )
        self.assertTrue(
            Membership.objects.filter(
                member=self.t.engineer,
                org_unit=self.t.electronics,
                is_primary=True,
                end_date__isnull=True,
            ).exists()
        )
        # ProjectDepartment AND legacy Project.departments M2M both synced
        proj = Project.objects.get(pk=project_id)
        self.assertEqual(proj.department_participations.count(), 1)
        self.assertEqual(proj.departments.count(), 1)

        # Idempotent replay returns 200 OK
        commit2 = self.client.post(
            f"/api/projects/wizard/drafts/{did}/commit/",
            {"target_status": "active"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="idem-summit-001",
        )
        self.assertEqual(commit2.status_code, 200)
        self.assertTrue(commit2.json()["idempotent_replay"])
        self.assertEqual(commit2.json()["project"]["id"], project_id)

        # Conflicting Idempotency-Key returns 409
        conflict = self.client.post(
            f"/api/projects/wizard/drafts/{did}/commit/",
            {"target_status": "active"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="different-key",
        )
        self.assertEqual(conflict.status_code, 409)

    def test_technical_workflow_commit_with_team_departments_and_subsystems(self):
        self.as_member(self.t.admin)
        draft = self.client.post(
            "/api/projects/wizard/drafts/", {"workflow_type": "technical"}, format="json"
        ).json()
        did = draft["id"]
        v = draft["version"]

        tech_steps = [
            (
                "basics",
                {
                    "name": "ENP Solar Drone 2027",
                    "code": "drone-2027",
                    "key": "DRN27",
                    "project_type": "technical",
                    "hierarchy_role": "program",
                    "season_id": self.season.id,
                },
            ),
            (
                "org_structure",
                {
                    "mode": "new",
                    "new_org_unit": {
                        "temp_id": "tmp-org-team",
                        "name": "Solar Drone Team",
                        "short_name": "DRONE",
                        "type": OrgUnitType.TECHNICAL_TEAM,
                    },
                },
            ),
            (
                "child_departments",
                {
                    "new_departments": [
                        {
                            "temp_id": "tmp-org-av",
                            "name": "Avionics",
                            "short_name": "AV",
                            "type": OrgUnitType.TECHNICAL_DEPARTMENT,
                        }
                    ]
                },
            ),
            (
                "subsystems",
                {
                    "clones": [
                        {
                            "source_project_id": self.t.ev.id,
                            "org_unit_mapping": {str(self.t.electronics.id): "tmp-org-av"},
                            "code_prefix": "drn",
                        }
                    ],
                    "new_subsystems": [
                        {
                            "temp_id": "tmp-sub-1",
                            "name": "Flight Controller",
                            "org_unit_ref": "tmp-org-av",
                        },
                        {
                            "temp_id": "tmp-sub-2",
                            "name": "IMU Module",
                            "org_unit_ref": "tmp-org-av",
                            "parent_subsystem_ref": "tmp-sub-1",
                        },
                    ],
                },
            ),
            (
                "roles",
                {
                    "new_roles": [
                        {
                            "temp_id": "tmp-role-head",
                            "name": "Avionics Lead",
                            "scope": RoleScope.TECHNICAL_PROJECT,
                            "permission_group_id": self.heads_group.id,
                            "org_unit_ref": "tmp-org-av",
                        },
                        {
                            "temp_id": "tmp-role-eng",
                            "name": "Avionics Engineer",
                            "scope": RoleScope.TECHNICAL_PROJECT,
                            "permission_group_id": self.members_group.id,
                            "org_unit_ref": "tmp-org-av",
                            "subsystem_ref": "tmp-sub-2",
                        },
                    ]
                },
            ),
            (
                "members_assignments",
                {
                    "existing_member_ids": [self.t.manager.id, self.t.lead.id, self.t.engineer.id],
                    "project_manager_ref": self.t.manager.id,
                    "org_memberships": [
                        {
                            "member_ref": self.t.lead.id,
                            "org_unit_ref": "tmp-org-av",
                            "role_ref": "tmp-role-head",
                        },
                        {
                            "member_ref": self.t.engineer.id,
                            "org_unit_ref": "tmp-org-av",
                            "role_ref": "tmp-role-eng",
                        },
                    ],
                    "project_members": [
                        {
                            "member_ref": self.t.engineer.id,
                            "role_ref": "tmp-role-eng",
                            "scope_type": ProjectMemberScope.SUBSYSTEM,
                            "org_unit_ref": "tmp-org-av",
                            "subsystem_ref": "tmp-sub-2",
                        },
                        {
                            "member_ref": self.t.engineer.id,
                            "role_ref": "tmp-role-eng",
                            "scope_type": ProjectMemberScope.SUBSYSTEM,
                            "org_unit_ref": "tmp-org-av",
                            "subsystem_ref": f"tmp-clone-sub-{self.t.battery.id}",
                        },
                    ],
                    "subsystem_assignments": [
                        {
                            "member_ref": self.t.engineer.id,
                            "subsystem_ref": "tmp-sub-2",
                            "member_level": "main",
                        },
                        {
                            "member_ref": self.t.engineer.id,
                            "subsystem_ref": f"tmp-clone-sub-{self.t.battery.id}",
                            "member_level": "junior",
                        },
                    ],
                },
            ),
        ]
        for step_key, data in tech_steps:
            r = self.client.patch(
                f"/api/projects/wizard/drafts/{did}/steps/{step_key}/",
                {"version": v, "data": data},
                format="json",
            )
            self.assertEqual(r.status_code, 200, (step_key, r.content))
            v = r.json()["draft"]["version"]

        commit = self.client.post(
            f"/api/projects/wizard/drafts/{did}/commit/",
            {"target_status": "active", "send_invitation_emails": False},
            format="json",
        )
        self.assertEqual(commit.status_code, 201, commit.content)
        summary = commit.json()["summary"]
        self.assertEqual(len(summary["cloned_subsystem_ids"]), 1)
        self.assertEqual(len(summary["created_subsystem_ids"]), 2)
        self.assertEqual(len(summary["subsystem_assignment_ids"]), 2)

        proj = Project.objects.get(code="drone-2027")
        self.assertEqual(proj.project_type, ProjectType.TECHNICAL)
        self.assertEqual(proj.hierarchy_role, ProjectHierarchyRole.PROGRAM)
        self.assertEqual(proj.org_unit.type, OrgUnitType.TECHNICAL_TEAM)
        self.assertEqual(Subsystem.objects.filter(project=proj).count(), 3)
        self.assertEqual(MemberSubsystem.objects.filter(subsystem__project=proj).count(), 2)
        # Subsystem-scoped Role (C4 -> C5 ordering) persisted cleanly!
        av_role = Role.objects.get(project=proj, name="Avionics Engineer")
        self.assertEqual(av_role.org_unit.name, "Avionics")
        self.assertEqual(av_role.subsystem.name, "IMU Module")
        # Multi-subsystem ProjectMember rows with SAME role_ref succeeded without unique clash!
        self.assertEqual(
            ProjectMember.objects.filter(project=proj, member=self.t.engineer, role_ref=av_role, is_active=True).count(),
            2,
        )
        # Head of new department was auto-synced to OrgUnit.head_member!
        self.assertEqual(av_role.org_unit.head_member_id, self.t.lead.id)
        draft_obj = ProjectWizardDraft.objects.get(pk=did)
        self.assertEqual(draft_obj.status, WizardDraftStatus.COMMITTED)

    def test_wizard_locked_types_related_tech_stale_pruning_and_verifications(self):
        self.as_member(self.t.admin)

        # Create a Technical Program (FS Program) + Club Department (Media) + Business Dept (Art. 14 test)
        fs_prog = Project.objects.create(
            code="fs-prog-wiz",
            name="FS 2028 Program",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=self.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=self.t.manager,
        )
        media_dept = OrgUnit.objects.create(
            code="dept-media", name="Media Department", type=OrgUnitType.CLUB_DEPARTMENT
        )
        biz_dept = OrgUnit.objects.create(
            code="dept-business-projects", name="Business Department", type=OrgUnitType.CLUB_DEPARTMENT
        )
        biz_role = Role.objects.create(
            code="t-biz-member",
            name="Biz Member",
            role_type=MemberRoleType.MEMBER,
            scope=RoleScope.CLUB,
            permission_group=self.members_group,
        )
        biz_member = person("bizguy")
        Membership.objects.create(member=biz_member, org_unit=biz_dept, role=biz_role, is_primary=True)

        # 1. Club draft is locked to project_type='club', rejects switching to 'technical' and hierarchy='part',
        #    accepts related_technical_project (Program, Part, or Standalone) AND new club_pole under Media!
        cdraft = self.client.post("/api/projects/wizard/drafts/", {"workflow_type": "club"}, format="json").json()
        cid, cv = cdraft["id"], cdraft["version"]
        bad_switch = self.client.patch(
            f"/api/projects/wizard/drafts/{cid}/steps/basics/",
            {"version": cv, "data": {"name": "Bad Switch", "project_type": "technical"}},
            format="json",
        )
        self.assertEqual(bad_switch.status_code, 200)
        self.assertEqual(bad_switch.json()["draft"]["workflow_type"], "club")  # never switched!
        self.assertTrue(any(e["field"] == "project_type" for e in bad_switch.json()["step_errors"]))
        cv = bad_switch.json()["draft"]["version"]

        good_club = self.client.patch(
            f"/api/projects/wizard/drafts/{cid}/steps/basics/",
            {
                "version": cv,
                "data": {
                    "name": "FS Media Coverage",
                    "project_type": "club",
                    "related_technical_project_id": fs_prog.id,
                },
            },
            format="json",
        )
        self.assertEqual(good_club.json()["step_errors"], [])
        cv = good_club.json()["draft"]["version"]

        # Club mode='new' can create a pole under Media Department (not forced under dept-projet!)
        club_org = self.client.patch(
            f"/api/projects/wizard/drafts/{cid}/steps/org_structure/",
            {
                "version": cv,
                "data": {
                    "mode": "new",
                    "new_org_unit": {
                        "temp_id": "tmp-org-media-pole",
                        "name": "Trackside Video Pole",
                        "type": OrgUnitType.CLUB_POLE,
                        "parent_id": media_dept.id,
                    },
                },
            },
            format="json",
        )
        self.assertEqual(club_org.json()["step_errors"], [], club_org.json())
        cv = club_org.json()["draft"]["version"]

        # Missing head & member in the new club pole -> blocked at /validate/ and /commit/!
        val_missing = self.client.post(f"/api/projects/wizard/drafts/{cid}/validate/").json()
        self.assertFalse(val_missing["is_valid"])
        err_fields = {e["field"] for e in val_missing["errors"]}
        self.assertIn("department_head", err_fields)
        self.assertIn("department_member", err_fields)
        self.assertIn("project_manager_ref", err_fields)
        self.assertEqual(val_missing["preview_tree"]["project"]["related_technical_project"]["id"], fs_prog.id)

        # 2. Technical draft: locked to 'technical'; Part requires Program (rejects a Part project as parent);
        #    switching Step 2 from existing FS Team -> mode='new' automatically prunes stale existing_org_unit_ids!
        fs_existing_part = Project.objects.create(
            code="fs-part-nonparent",
            name="FS Part Existing",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=fs_prog,
            org_unit=self.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=self.t.manager,
        )
        tdraft = self.client.post("/api/projects/wizard/drafts/", {"workflow_type": "technical"}, format="json").json()
        tid, tv = tdraft["id"], tdraft["version"]

        # Reject a Part as parent of another Part
        bad_parent = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/basics/",
            {
                "version": tv,
                "data": {
                    "name": "Bad Part",
                    "project_type": "technical",
                    "hierarchy_role": "part",
                    "parent_project_id": fs_existing_part.id,  # Part, NOT Program!
                },
            },
            format="json",
        )
        self.assertTrue(any(e["field"] == "parent_project_id" for e in bad_parent.json()["step_errors"]))
        tv = bad_parent.json()["draft"]["version"]

        # Set Program -> pick existing FS Team + Electronics -> then switch to mode='new'!
        s1 = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/basics/",
            {"version": tv, "data": {"name": "New Rover", "project_type": "technical", "hierarchy_role": "program"}},
            format="json",
        )
        tv = s1.json()["draft"]["version"]
        s2 = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/org_structure/",
            {"version": tv, "data": {"mode": "existing", "existing_org_unit_id": self.t.fs_team.id}},
            format="json",
        )
        tv = s2.json()["draft"]["version"]
        s3 = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/child_departments/",
            {"version": tv, "data": {"existing_org_unit_ids": [self.t.electronics.id], "new_departments": []}},
            format="json",
        )
        self.assertEqual(s3.json()["step_errors"], [])
        tv = s3.json()["draft"]["version"]

        # Switch Step 2 to mode='new' -> existing_org_unit_id cleared & stale Electronics dept pruned!
        s2_new = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/org_structure/",
            {
                "version": tv,
                "data": {
                    "mode": "new",
                    "existing_org_unit_id": self.t.fs_team.id,  # even if stale value sent!
                    "new_org_unit": {
                        "temp_id": "tmp-org-rover",
                        "name": "Rover Team",
                        "type": OrgUnitType.TECHNICAL_TEAM,
                    },
                },
            },
            format="json",
        )
        self.assertEqual(s2_new.json()["step_errors"], [], s2_new.json())
        self.assertIsNone(s2_new.json()["draft"]["payload"]["org_structure"]["existing_org_unit_id"])
        self.assertEqual(s2_new.json()["draft"]["payload"]["child_departments"]["existing_org_unit_ids"], [])
        tv = s2_new.json()["draft"]["version"]

        # Add new department + new subsystem with 0 members + Business member -> catches BOTH empty subsystem & Charter Art. 14!
        s3_new = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/child_departments/",
            {"version": tv, "data": {"existing_org_unit_ids": [], "new_departments": [{"temp_id": "tmp-org-d1", "name": "Robotics"}]}},
            format="json",
        )
        tv = s3_new.json()["draft"]["version"]
        s4_new = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/subsystems/",
            {
                "version": tv,
                "data": {
                    "new_subsystems": [
                        {
                            "temp_id": "tmp-sub-arm",
                            "name": "Robotic Arm",
                            "org_unit_ref": "tmp-org-d1",
                            "lifecycle_steps": {
                                "mode": "custom",
                                "custom_steps": [{"temp_id": "tmp-lc-1", "name": "Bench Arm Test", "is_validation_step": True}],
                                "selected_steps": [
                                    {"lifecycle_step_id": self.step1.id, "step_order": 1},
                                    {"temp_id": "tmp-lc-1", "step_order": 2},
                                ],
                            },
                        }
                    ]
                },
            },
            format="json",
        )
        self.assertEqual(s4_new.json()["step_errors"], [], s4_new.json())
        tv = s4_new.json()["draft"]["version"]
        s5_new = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/roles/",
            {
                "version": tv,
                "data": {
                    "new_roles": [
                        {"temp_id": "tmp-role-m", "name": "Robotics Eng", "permission_group_id": self.members_group.id, "org_unit_ref": "tmp-org-d1"}
                    ]
                },
            },
            format="json",
        )
        tv = s5_new.json()["draft"]["version"]
        s6_new = self.client.patch(
            f"/api/projects/wizard/drafts/{tid}/steps/members_assignments/",
            {
                "version": tv,
                "data": {
                    "existing_member_ids": [biz_member.id],
                    "project_manager_ref": self.t.manager.id,
                    "org_memberships": [
                        {"member_ref": biz_member.id, "org_unit_ref": "tmp-org-d1", "role_ref": "tmp-role-m"}
                    ],
                    "subsystem_assignments": [],
                },
            },
            format="json",
        )
        self.assertEqual(s6_new.status_code, 200)
        val_tech = self.client.post(f"/api/projects/wizard/drafts/{tid}/validate/").json()
        self.assertFalse(val_tech["is_valid"])
        err_msgs = " ".join(e["message"] for e in val_tech["errors"])
        self.assertIn("Charter Art. 14", err_msgs)
        self.assertIn("Head of Department", err_msgs)
        self.assertIn("Robotic Arm", err_msgs)
        # Preview tree reflects the new team, new department, custom 2-step lifecycle, and missing-member flags!
        tree_dept = val_tech["preview_tree"]["departments"][0]
        self.assertTrue(tree_dept["is_new"])
        self.assertFalse(tree_dept["has_head"])
        self.assertEqual(len(tree_dept["subsystems"][0]["lifecycle_steps"]), 2)
        self.assertFalse(tree_dept["subsystems"][0]["has_member"])

    def test_technical_part_existing_subsystems_selection_and_club_related_api(self):
        self.as_member(self.t.admin)
        fs_prog = Project.objects.create(
            code="fs-2029-prog",
            name="Formula Student 2029",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=self.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=self.t.manager,
        )
        # Ensure source subsystem self.t.battery has 2 lifecycle steps (1 completed!) so we verify
        # cloning inherits the exact 2 steps reset to incomplete without touching source!
        from apps.subsystems.models import SubsystemStepProgress

        SubsystemStepProgress.objects.get_or_create(
            subsystem=self.t.battery, lifecycle_step=self.step1, defaults={"step_order": 1, "is_complete": True}
        )
        SubsystemStepProgress.objects.get_or_create(
            subsystem=self.t.battery, lifecycle_step=self.step2, defaults={"step_order": 2, "is_complete": False}
        )

        # Direct API: Club project linked to Technical Program via related_technical_project_id
        club_unit = OrgUnit.objects.create(
            code="dept-ops-rel", name="Ops Rel", type=OrgUnitType.CLUB_DEPARTMENT
        )
        ok_club = self.client.post(
            "/api/projects/",
            {
                "name": "FS 2029 Sponsors",
                "project_type": "club",
                "org_unit_id": club_unit.id,
                "related_technical_project_id": fs_prog.id,
                "status": "planned",
            },
            format="json",
        )
        self.assertEqual(ok_club.status_code, 201, ok_club.content)
        self.assertEqual(ok_club.json()["related_technical_project"]["id"], fs_prog.id)

        # Direct API rejects related_technical_project_id on a Technical project!
        bad_tech_rel = self.client.post(
            "/api/projects/",
            {
                "name": "Bad Tech Rel",
                "project_type": "technical",
                "org_unit_id": self.t.fs_team.id,
                "related_technical_project_id": fs_prog.id,
                "status": "planned",
            },
            format="json",
        )
        self.assertEqual(bad_tech_rel.status_code, 400)

        # Wizard: Technical Part inherits fs_team automatically, picks existing self.t.battery
        # via selected_existing_subsystems, adds a new subsystem with custom lifecycle, assigns head + member!
        draft = self.client.post("/api/projects/wizard/drafts/", {"workflow_type": "technical"}, format="json").json()
        did, v = draft["id"], draft["version"]

        r1 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/basics/",
            {
                "version": v,
                "data": {
                    "name": "Formula Student EV 2029",
                    "code": "ev-2029",
                    "project_type": "technical",
                    "hierarchy_role": "part",
                    "parent_project_id": fs_prog.id,
                },
            },
            format="json",
        )
        self.assertEqual(r1.status_code, 200, r1.content)
        # Step 2 org_structure was auto-locked to fs_prog.org_unit!
        self.assertEqual(r1.json()["draft"]["payload"]["org_structure"]["mode"], "existing")
        self.assertEqual(r1.json()["draft"]["payload"]["org_structure"]["existing_org_unit_id"], self.t.fs_team.id)
        v = r1.json()["draft"]["version"]

        r3 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/child_departments/",
            {"version": v, "data": {"existing_org_unit_ids": [self.t.electronics.id], "new_departments": []}},
            format="json",
        )
        v = r3.json()["draft"]["version"]

        r4 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/subsystems/",
            {
                "version": v,
                "data": {
                    "selected_existing_subsystems": [
                        {
                            "clone_ref": f"tmp-clone-sub-{self.t.battery.id}",
                            "source_subsystem_id": self.t.battery.id,
                            "org_unit_ref": self.t.electronics.id,
                        }
                    ],
                    "new_subsystems": [
                        {
                            "temp_id": "tmp-sub-inv",
                            "name": "Inverter Control",
                            "org_unit_ref": self.t.electronics.id,
                            "lifecycle_steps": {
                                "mode": "custom",
                                "custom_steps": [{"temp_id": "tmp-lc-1", "name": "HV Bench Signoff", "is_validation_step": True}],
                                "selected_steps": [
                                    {"lifecycle_step_id": self.step1.id, "step_order": 1},
                                    {"temp_id": "tmp-lc-1", "step_order": 2},
                                ],
                            },
                        }
                    ],
                },
            },
            format="json",
        )
        self.assertEqual(r4.json()["step_errors"], [], r4.json())
        v = r4.json()["draft"]["version"]

        lead_role = Role.objects.get(code="t-lead")
        eng_role = Role.objects.get(code="t-engineer")

        r5 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/roles/",
            {
                "version": v,
                "data": {
                    "selected_roles": [
                        {"role_id": lead_role.id, "org_unit_ref": self.t.electronics.id, "subsystem_ref": None},
                        {"role_id": eng_role.id, "org_unit_ref": self.t.electronics.id, "subsystem_ref": None},
                    ],
                    "new_roles": [],
                },
            },
            format="json",
        )
        v = r5.json()["draft"]["version"]

        r6 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/members_assignments/",
            {
                "version": v,
                "data": {
                    "existing_member_ids": [self.t.lead.id, self.t.engineer.id],
                    "new_members": [
                        {"temp_id": "tmp-mem-new", "first_name": "Sami", "last_name": "Fresh", "email": "sami.fresh@example.invalid"}
                    ],
                    "project_manager_ref": self.t.manager.id,
                    "org_memberships": [
                        {"member_ref": self.t.lead.id, "org_unit_ref": self.t.electronics.id, "role_ref": lead_role.id},
                        {"member_ref": self.t.engineer.id, "org_unit_ref": self.t.electronics.id, "role_ref": eng_role.id},
                        {"member_ref": "tmp-mem-new", "org_unit_ref": self.t.electronics.id, "role_ref": eng_role.id},
                    ],
                    "subsystem_assignments": [
                        {"member_ref": self.t.engineer.id, "subsystem_ref": f"tmp-clone-sub-{self.t.battery.id}", "member_level": "main"},
                        {"member_ref": "tmp-mem-new", "subsystem_ref": "tmp-sub-inv", "member_level": "junior"},
                    ],
                },
            },
            format="json",
        )
        self.assertEqual(r6.json()["step_errors"], [], r6.json())

        commit = self.client.post(
            f"/api/projects/wizard/drafts/{did}/commit/",
            {"target_status": "active", "send_invitation_emails": False},
            format="json",
        )
        self.assertEqual(commit.status_code, 201, commit.content)
        ev29 = Project.objects.get(code="ev-2029")
        self.assertEqual(ev29.parent_project_id, fs_prog.id)
        cloned_bat = Subsystem.objects.get(project=ev29, name=self.t.battery.name)
        # Cloned blueprint inherited 2 steps reset to incomplete, while source battery step1 stayed complete!
        self.assertEqual(SubsystemStepProgress.objects.filter(subsystem=cloned_bat).count(), 2)
        self.assertFalse(SubsystemStepProgress.objects.filter(subsystem=cloned_bat, is_complete=True).exists())
        self.assertTrue(SubsystemStepProgress.objects.get(subsystem=self.t.battery, lifecycle_step=self.step1).is_complete)
        # New subsystem received custom 2-step lifecycle
        new_inv = Subsystem.objects.get(project=ev29, name="Inverter Control")
        self.assertEqual(
            list(SubsystemStepProgress.objects.filter(subsystem=new_inv).order_by("step_order").values_list("lifecycle_step__name", flat=True)),
            [self.step1.name, "HV Bench Signoff"],
        )

    def test_bootstrap_department_members_and_multi_admin_board_department_validation_and_commit(self):
        self.as_member(self.t.admin)
        # Create a Team Board technical department with 4 distinct ADMIN roles (zero hardcoding!)
        board_dept = OrgUnit.objects.create(
            code="fs-team-board-wiz",
            name="Team Board",
            type=OrgUnitType.FS_DEPARTMENT,
            parent=self.t.fs_team,
        )
        r_tl = Role.objects.create(
            code="wiz-team-lead",
            name="Team Lead",
            scope=RoleScope.FS_TEAM,
            role_type=MemberRoleType.ADMIN,
            is_leadership=True,
            can_be_project_manager=True,
        )
        r_ce = Role.objects.create(
            code="wiz-chief-eng",
            name="Chief Engineer",
            scope=RoleScope.FS_TEAM,
            role_type=MemberRoleType.ADMIN,
            is_leadership=True,
        )
        r_mwl = Role.objects.create(
            code="wiz-workshop-lead",
            name="Manufacturing & Workshop Lead",
            scope=RoleScope.FS_TEAM,
            role_type=MemberRoleType.ADMIN,
            is_leadership=True,
        )
        m_tl = person("wiz_tl")
        m_ce = person("wiz_ce")
        m_mwl = person("wiz_mwl")
        Membership.objects.create(member=m_tl, org_unit=board_dept, role=r_tl, is_primary=True)
        Membership.objects.create(member=m_ce, org_unit=board_dept, role=r_ce, is_primary=True)
        Membership.objects.create(member=m_mwl, org_unit=board_dept, role=r_mwl, is_primary=True)

        # /bootstrap/ dynamically returns department_members & department_roles for board_dept
        boot = self.client.get("/api/projects/wizard/bootstrap/").json()
        bm = boot["department_members"].get(str(board_dept.id)) or []
        self.assertEqual(
            {(x["member_id"], x["role_id"]) for x in bm},
            {(m_tl.id, r_tl.id), (m_ce.id, r_ce.id), (m_mwl.id, r_mwl.id)},
        )
        self.assertEqual(set(boot["department_roles"][str(board_dept.id)]), {r_tl.id, r_ce.id, r_mwl.id})

        draft = self.client.post("/api/projects/wizard/drafts/", {"workflow_type": "technical"}, format="json").json()
        did, v = draft["id"], draft["version"]

        r1 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/basics/",
            {"version": v, "data": {"name": "FS Board Car", "code": "fs-board-car", "project_type": "technical", "hierarchy_role": "program"}},
            format="json",
        )
        v = r1.json()["draft"]["version"]
        r2 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/org_structure/",
            {"version": v, "data": {"mode": "existing", "existing_org_unit_id": self.t.fs_team.id}},
            format="json",
        )
        v = r2.json()["draft"]["version"]
        r3 = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/child_departments/",
            {"version": v, "data": {"existing_org_unit_ids": [board_dept.id], "new_departments": []}},
            format="json",
        )
        v = r3.json()["draft"]["version"]

        # Only 1 ADMIN assigned -> still fails has_member (cannot have a 1-person board department!)
        r6_one = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/members_assignments/",
            {
                "version": v,
                "data": {
                    "existing_member_ids": [m_tl.id],
                    "project_manager_ref": m_tl.id,
                    "org_memberships": [{"member_ref": m_tl.id, "org_unit_ref": board_dept.id, "role_ref": r_tl.id}],
                },
            },
            format="json",
        )
        v = r6_one.json()["draft"]["version"]
        val_one = self.client.post(f"/api/projects/wizard/drafts/{did}/validate/").json()
        self.assertFalse(val_one["is_valid"])
        self.assertIn("must have at least one Member", " ".join(e["message"] for e in val_one["errors"]))

        # Loading all 3 distinct ADMIN board members -> passes validation AND splits Team Lead into heads + others into members!
        r6_all = self.client.patch(
            f"/api/projects/wizard/drafts/{did}/steps/members_assignments/",
            {
                "version": v,
                "data": {
                    "existing_member_ids": [m_tl.id, m_ce.id, m_mwl.id],
                    "project_manager_ref": m_tl.id,
                    "org_memberships": [
                        {"member_ref": m_tl.id, "org_unit_ref": board_dept.id, "role_ref": r_tl.id},
                        {"member_ref": m_ce.id, "org_unit_ref": board_dept.id, "role_ref": r_ce.id},
                        {"member_ref": m_mwl.id, "org_unit_ref": board_dept.id, "role_ref": r_mwl.id},
                    ],
                    "project_members": [
                        {"member_ref": m_tl.id, "org_unit_ref": board_dept.id, "role_ref": r_tl.id, "scope_type": "department"},
                        {"member_ref": m_ce.id, "org_unit_ref": board_dept.id, "role_ref": r_ce.id, "scope_type": "department"},
                        {"member_ref": m_mwl.id, "org_unit_ref": board_dept.id, "role_ref": r_mwl.id, "scope_type": "department"},
                    ],
                },
            },
            format="json",
        )
        self.assertEqual(r6_all.status_code, 200)
        val_all = self.client.post(f"/api/projects/wizard/drafts/{did}/validate/").json()
        self.assertTrue(val_all["is_valid"], val_all["errors"])
        dept_node = val_all["preview_tree"]["departments"][0]
        self.assertTrue(dept_node["has_head"])
        self.assertTrue(dept_node["has_member"])
        self.assertEqual([h["role_name"] for h in dept_node["heads"]], ["Team Lead"])
        self.assertEqual({m["role_name"] for m in dept_node["members"]}, {"Chief Engineer", "Manufacturing & Workshop Lead"})

        commit = self.client.post(
            f"/api/projects/wizard/drafts/{did}/commit/",
            {"target_status": "active", "send_invitation_emails": False},
            format="json",
        )
        self.assertEqual(commit.status_code, 201, commit.content)
        proj = Project.objects.get(code="fs-board-car")
        self.assertTrue(ProjectDepartment.objects.filter(project=proj, org_unit=board_dept).exists())
        self.assertEqual(ProjectMember.objects.filter(project=proj, org_unit=board_dept, is_active=True).count(), 3)

    def test_only_member_roles_can_be_assigned_to_subsystems_across_wizard_and_services(self):
        self.as_member(self.t.admin)
        lead_role = Role.objects.get(code="t-lead")

        # 1. Direct API / MemberSubsystemService rejects assigning a department head to a subsystem
        resp_sub = self.client.post(
            f"/api/subsystems/{self.t.battery.id}/members/",
            {"member_id": self.t.lead.id, "member_level": "main"},
            format="json",
        )
        self.assertEqual(resp_sub.status_code, 400)

        # 2. Direct API / ProjectMemberService rejects scoping a head_of_department role to a subsystem
        resp_pm = self.client.post(
            f"/api/projects/{self.t.ev.id}/members/",
            {
                "member_id": self.t.lead.id,
                "role_ref_id": lead_role.id,
                "scope_type": ProjectMemberScope.SUBSYSTEM,
                "org_unit_id": self.t.electronics.id,
                "subsystem_id": self.t.battery.id,
            },
            format="json",
        )
        self.assertEqual(resp_pm.status_code, 400)

        # 3. Direct RoleService rejects scoping a head_of_department role to a subsystem
        resp_role = self.client.post(
            "/api/roles/",
            {
                "name": "Bad Head Sub Role",
                "scope": RoleScope.FS_TEAM,
                "role_type": MemberRoleType.HEAD_OF_DEPARTMENT,
                "permission_group_id": self.heads_group.id,
                "org_unit_id": self.t.electronics.id,
                "subsystem_id": self.t.battery.id,
            },
            format="json",
        )
        self.assertEqual(resp_role.status_code, 400)

        # 4. Wizard rejects scoping a head role to a subsystem AND assigning a department head to a subsystem
        draft = self.client.post("/api/projects/wizard/drafts/", {"workflow_type": "technical"}, format="json").json()
        did, v = draft["id"], draft["version"]
        for step_key, data in (
            ("basics", {"name": "FS Guard", "project_type": "technical", "hierarchy_role": "program"}),
            ("org_structure", {"mode": "existing", "existing_org_unit_id": self.t.fs_team.id}),
            ("child_departments", {"existing_org_unit_ids": [self.t.electronics.id], "new_departments": []}),
            (
                "subsystems",
                {
                    "new_subsystems": [
                        {"temp_id": "tmp-sub-g", "name": "HV BMS", "org_unit_ref": self.t.electronics.id}
                    ]
                },
            ),
            (
                "roles",
                {
                    "selected_roles": [
                        {"role_id": lead_role.id, "org_unit_ref": self.t.electronics.id, "subsystem_ref": "tmp-sub-g"}
                    ],
                    "new_roles": [
                        {
                            "temp_id": "tmp-role-bad",
                            "name": "Bad Head Role",
                            "permission_group_id": self.heads_group.id,
                            "org_unit_ref": self.t.electronics.id,
                            "subsystem_ref": "tmp-sub-g",
                        }
                    ],
                },
            ),
            (
                "members_assignments",
                {
                    "existing_member_ids": [self.t.lead.id],
                    "project_manager_ref": self.t.manager.id,
                    "org_memberships": [
                        {"member_ref": self.t.lead.id, "org_unit_ref": self.t.electronics.id, "role_ref": lead_role.id}
                    ],
                    "project_members": [
                        {
                            "member_ref": self.t.lead.id,
                            "role_ref": lead_role.id,
                            "scope_type": ProjectMemberScope.SUBSYSTEM,
                            "org_unit_ref": self.t.electronics.id,
                            "subsystem_ref": "tmp-sub-g",
                        }
                    ],
                    "subsystem_assignments": [
                        {"member_ref": self.t.lead.id, "subsystem_ref": "tmp-sub-g", "member_level": "main"}
                    ],
                },
            ),
        ):
            r = self.client.patch(
                f"/api/projects/wizard/drafts/{did}/steps/{step_key}/",
                {"version": v, "data": data},
                format="json",
            )
            v = r.json()["draft"]["version"]

        val = self.client.post(f"/api/projects/wizard/drafts/{did}/validate/").json()
        self.assertFalse(val["is_valid"])
        sub_errs = [e for e in val["errors"] if e["field"] == "subsystem_ref"]
        # Rejected in selected_roles, new_roles, project_members, AND subsystem_assignments!
        self.assertGreaterEqual(len(sub_errs), 4, val["errors"])


@override_settings(DEBUG=True)
class CanonicalSeedProjectsAndDemoCoexistenceTests(APITestCase):
    def test_seed_all_idempotent_verify_and_seed_demo_coexistence(self):
        out = StringIO()
        call_command("seed_all", stdout=out)
        call_command("seed_all", stdout=StringIO())
        call_command("seed_all", "--verify", stdout=StringIO())

        fs = Project.objects.get(code="fs-2027")
        ic = Project.objects.get(code="ic-2027")
        ev = Project.objects.get(code="ev-2027")
        rov = Project.objects.get(code="rov-2027")
        self.assertEqual((fs.project_type, fs.hierarchy_role), (ProjectType.TECHNICAL, ProjectHierarchyRole.PROGRAM))
        self.assertEqual((ic.parent_project_id, ev.parent_project_id), (fs.id, fs.id))
        self.assertEqual((ic.hierarchy_role, ev.hierarchy_role), (ProjectHierarchyRole.PART, ProjectHierarchyRole.PART))
        self.assertEqual((rov.project_type, rov.hierarchy_role), (ProjectType.TECHNICAL, ProjectHierarchyRole.PROGRAM))
        self.assertEqual(rov.org_unit.code, "rov-team")
        self.assertEqual(ProjectDepartment.objects.filter(project=ic).count(), 6)
        self.assertEqual(ProjectDepartment.objects.filter(project=ev).count(), 2)
        team_board = OrgUnit.objects.get(code="fs-team-board")
        self.assertEqual(team_board.type, OrgUnitType.FS_DEPARTMENT)
        self.assertTrue(ProjectDepartment.objects.filter(project=ic, org_unit=team_board).exists())
        self.assertTrue(ProjectDepartment.objects.filter(project=ev, org_unit=team_board).exists())
        self.assertTrue(ic.departments.filter(pk=team_board.pk).exists())
        self.assertTrue(ev.departments.filter(pk=team_board.pk).exists())
        self.assertEqual((fs.key, ic.key, ev.key, rov.key), ("FS27", "IC27", "EV27", "ROV27"))

        # seed_demo runs cleanly alongside canonical projects without uniq_project_key collision
        call_command("seed_demo", stdout=StringIO())
        demo_ev = Project.objects.get(code="demo-ev-2027")
        self.assertEqual(demo_ev.key, "DEV27")
        call_command("seed_demo", "--clear", stdout=StringIO())
        self.assertEqual(Project.objects.filter(code__in=("fs-2027", "ic-2027", "ev-2027", "rov-2027")).count(), 4)


class ProjectClassificationProgramPartContainmentTests(APITestCase):
    """
    Comprehensive regression tests for:
      - 2-type classification (club with hierarchy_role=None; technical with program|part)
      - Executable Program + Clean Rollup (anti-double-counting in season_progress)
      - Full Program containment rollups (KPIs, team, subsystems, tasks, roles, BOM, WorkOrders)
      - Part inheritance & reuse (parent Program roles, custom lifecycle steps, team, PM oversight)
      - Season-scoped Program uniqueness on technical_team units
      - DB CheckConstraint & Migration 0011 data integrity
    """

    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        cls.dept_projet = OrgUnit.objects.create(
            code="dept-projet",
            name="Project Department",
            type=OrgUnitType.CLUB_DEPARTMENT,
        )
        cls.t.fs_team.parent = cls.dept_projet
        cls.t.fs_team.save(update_fields=["parent"])
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team",
            name="MATE ROV Team",
            type=OrgUnitType.TECHNICAL_TEAM,
            parent=cls.dept_projet,
        )
        cls.rov_mech = OrgUnit.objects.create(
            code="rov-mech",
            name="ROV Mechanics",
            type=OrgUnitType.TECHNICAL_DEPARTMENT,
            parent=cls.rov_team,
        )
        cls.season_27 = Season.objects.create(code="s27-cont", year=2027, label="2026-2027", is_active=True)
        cls.season_28 = Season.objects.create(code="s28-cont", year=2028, label="2027-2028", is_active=False)

        cls.prog_pm = person("progpm")
        cls.part_pm = person("partpm")
        cls.multi_eng = person("multieng")
        eng_role = Role.objects.get(code="t-engineer")
        Membership.objects.create(
            member=cls.multi_eng, org_unit=cls.t.electronics, role=eng_role, member_level="main", is_primary=True
        )
        Membership.objects.create(
            member=cls.multi_eng, org_unit=cls.t.aero, role=eng_role, member_level="main", is_primary=False
        )

        cls.fs_prog = Project.objects.create(
            code="fs-cont-27",
            key="FSC27",
            name="FS Containment Program",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.prog_pm,
            season=cls.season_27,
        )
        cls.ic_part = Project.objects.create(
            code="ic-cont-27",
            key="ICC27",
            name="FS IC Part",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=cls.fs_prog,
            org_unit=cls.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.part_pm,
            season=cls.season_27,
        )
        cls.ev_part = Project.objects.create(
            code="ev-cont-27",
            key="EVC27",
            name="FS EV Part",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=cls.fs_prog,
            org_unit=cls.t.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.t.manager,
            season=cls.season_27,
        )
        cls.rov_prog = Project.objects.create(
            code="rov-cont-27",
            key="ROVC27",
            name="MATE ROV Program",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.rov_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.t.manager,
            season=cls.season_27,
        )
        ProjectDepartment.objects.create(project=cls.ic_part, org_unit=cls.t.aero)
        ProjectDepartment.objects.create(project=cls.ev_part, org_unit=cls.t.electronics)
        ProjectDepartment.objects.create(project=cls.rov_prog, org_unit=cls.rov_mech)
        cls.ic_part.departments.set([cls.t.aero])
        cls.ev_part.departments.set([cls.t.electronics])
        cls.rov_prog.departments.set([cls.rov_mech])

    def as_member(self, member):
        self.client.force_authenticate(member)

    def test_db_check_constraint_enforces_conditional_hierarchy_rules(self):
        from django.db import transaction

        # Club project cannot have a non-null hierarchy_role
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Project.objects.create(
                    name="Bad DB Club Program",
                    project_type=ProjectType.CLUB,
                    hierarchy_role=ProjectHierarchyRole.PROGRAM,
                    org_unit=self.t.office,
                    status=ProjectStatus.PLANNED,
                )
        # Technical project cannot have hierarchy_role=None at DB level
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Project.objects.filter(pk=self.rov_prog.pk).update(hierarchy_role=None)
        # Technical Program cannot have a parent_project
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Project.objects.create(
                    name="Bad DB Program With Parent",
                    project_type=ProjectType.TECHNICAL,
                    hierarchy_role=ProjectHierarchyRole.PROGRAM,
                    parent_project=self.fs_prog,
                    org_unit=self.t.fs_team,
                    status=ProjectStatus.PLANNED,
                )

    def test_executable_program_and_season_progress_without_double_counting(self):
        from apps.task_management.models import Deliverable, WorkOrder
        from apps.task_management.services import progress as tm_progress

        self.as_member(self.t.admin)
        # Self-contained Technical Program (rov_prog, 0 Parts) CAN create subsystems directly
        sub_resp = self.client.post(
            "/api/subsystems/",
            {"name": "ROV Thrusters", "project_id": self.rov_prog.id, "org_unit_id": self.rov_mech.id},
            format="json",
        )
        self.assertEqual(sub_resp.status_code, 201, sub_resp.content)

        # Create 1 WorkOrder + 1 Deliverable on IC (100%), EV (20%), and ROV (80%)
        for proj, dept, pct in (
            (self.ic_part, self.t.aero, 100),
            (self.ev_part, self.t.electronics, 20),
            (self.rov_prog, self.rov_mech, 80),
        ):
            wo = WorkOrder.objects.create(
                season=self.season_27,
                project=proj,
                department=dept,
                title=f"WO {proj.code}",
                budget_tier=3,
                coordinator=self.t.admin,
            )
            Deliverable.objects.create(work_order=wo, title=f"Del {proj.code}", weight=100, progress=pct)

        # fs_prog rolls up IC (100) and EV (20) -> 60%
        fs_val, _ = tm_progress.project_progress(self.fs_prog)
        self.assertEqual(float(fs_val), 60.0)

        # season_progress includes IC (100), EV (20), and ROV (80) ONLY — NEVER double-counts fs_prog!
        season_val, by_proj = tm_progress.season_progress(self.season_27)
        self.assertEqual(set(by_proj.keys()), {self.ic_part.id, self.ev_part.id, self.rov_prog.id})
        self.assertEqual(float(season_val), 66.7)

        # Season overview endpoint & Program WorkOrders rollup match
        overview = self.client.get(f"/api/work/seasons/{self.season_27.id}/overview/").json()
        self.assertEqual({p["id"] for p in overview["projects"]}, {self.ic_part.id, self.ev_part.id, self.rov_prog.id})
        fs_work = self.client.get(f"/api/work/projects/{self.fs_prog.id}/").json()
        self.assertEqual(len(fs_work["work_orders"]), 2)
        self.assertEqual(fs_work["progress"], 60.0)

    def test_program_containment_rollups_part_reuse_and_pm_rbac_isolation(self):
        from apps.bom.models import BomTemplate
        from apps.bom.services.bom_service import BomService
        from apps.subsystems.models import LifecycleStep
        from apps.tasks.models import TaskStatus

        self.as_member(self.t.admin)
        sub_ic = Subsystem.objects.create(name="IC Aero Wing", project=self.ic_part, org_unit=self.t.aero)
        sub_ev = Subsystem.objects.create(name="EV HV Inverter", project=self.ev_part, org_unit=self.t.electronics)
        Task.objects.create(project=self.ic_part, subsystem=sub_ic, title="IC Task Done", status=TaskStatus.VALIDATED)
        Task.objects.create(project=self.ev_part, subsystem=sub_ev, title="EV Task Open", status=TaskStatus.IN_PROGRESS)

        # Parent Program custom LifecycleStep & Role are directly reusable by child Parts!
        prog_step = LifecycleStep.objects.create(
            project=self.fs_prog, step_order=90, name="Program Design Gate", is_validation_step=True
        )
        prog_role = Role.objects.create(
            name="FS Program Specialist",
            scope=RoleScope.FS_TEAM,
            role_type=MemberRoleType.MEMBER,
            project=self.fs_prog,
        )
        step_put = self.client.put(
            f"/api/subsystems/{sub_ic.id}/steps/",
            {"steps": [{"lifecycle_step_id": prog_step.id, "step_order": 1}]},
            format="json",
        )
        self.assertEqual(step_put.status_code, 200, step_put.content)
        self.assertEqual([r["lifecycle_step_id"] for r in step_put.json()["step_progress"]], [prog_step.id])

        # Part sees parent Program's role on GET /api/roles/?project=<part>
        part_roles = self.client.get(f"/api/roles/?project={self.ic_part.id}").json()
        self.assertIn(prog_role.id, [r["id"] for r in part_roles])

        # Assign multi_eng to BOTH ic_part (aero/sub_ic) and ev_part (electronics/sub_ev) using parent Program role!
        pm_ic = self.client.post(
            f"/api/projects/{self.ic_part.id}/members/",
            {
                "member_id": self.multi_eng.id,
                "role_ref_id": prog_role.id,
                "scope_type": ProjectMemberScope.SUBSYSTEM,
                "org_unit_id": self.t.aero.id,
                "subsystem_id": sub_ic.id,
            },
            format="json",
        )
        self.assertEqual(pm_ic.status_code, 201, pm_ic.content)
        pm_ev = self.client.post(
            f"/api/projects/{self.ev_part.id}/members/",
            {
                "member_id": self.multi_eng.id,
                "role_ref_id": prog_role.id,
                "scope_type": ProjectMemberScope.SUBSYSTEM,
                "org_unit_id": self.t.electronics.id,
                "subsystem_id": sub_ev.id,
            },
            format="json",
        )
        self.assertEqual(pm_ev.status_code, 201, pm_ev.content)

        # BOM on child Part rolls up when querying parent Program
        tpl = BomTemplate.objects.create(code="cont-tpl", name="Containment BOM Template")
        BomService.create_bom(project=self.ic_part, template=tpl, title="IC Cont BOM", created_by=self.t.admin)

        # Program detail KPIs, effective_departments, and rolled-up team preserve exact Part & multi-dept identity
        prog_detail = self.client.get(f"/api/projects/{self.fs_prog.id}/").json()
        self.assertEqual(prog_detail["tasks_total"], 2)
        self.assertEqual(prog_detail["tasks_done"], 1)
        self.assertEqual(prog_detail["subsystems_count"], 2)
        # multi_eng assigned across 2 Parts counts as 1 unique member!
        self.assertEqual(prog_detail["member_count"], 1)
        self.assertEqual({d["id"] for d in prog_detail["effective_departments"]}, {self.t.aero.id, self.t.electronics.id})
        self.assertEqual(len(prog_detail["team"]), 2)
        self.assertTrue(all(row["is_from_part"] for row in prog_detail["team"]))
        self.assertEqual({row["source_project"]["id"] for row in prog_detail["team"]}, {self.ic_part.id, self.ev_part.id})

        # Direct-only opt-out & protection against deleting Part rows via Program endpoint
        direct_members = self.client.get(f"/api/projects/{self.fs_prog.id}/members/?direct_only=true").json()
        self.assertEqual(direct_members, [])
        self.assertEqual(
            self.client.delete(f"/api/projects/{self.fs_prog.id}/members/{pm_ic.json()['id']}/").status_code,
            404,
        )

        # Cross-module ?project=<prog> rollups & ?direct_only=true
        self.assertEqual(len(self.client.get(f"/api/subsystems/?project={self.fs_prog.id}").json()["results"]), 2)
        self.assertEqual(len(self.client.get(f"/api/subsystems/?project={self.fs_prog.id}&direct_only=true").json()["results"]), 0)
        self.assertEqual(len(self.client.get(f"/api/subsystems/tree/?project={self.fs_prog.id}").json()), 2)
        self.assertEqual(len(self.client.get(f"/api/tasks/?project={self.fs_prog.id}").json()["results"]), 2)
        self.assertEqual(len(self.client.get(f"/api/tasks/?project={self.fs_prog.id}&direct_only=true").json()["results"]), 0)
        self.assertEqual(len(self.client.get(f"/api/bom/?project={self.fs_prog.id}").json()), 1)
        self.assertEqual(len(self.client.get(f"/api/bom/?project={self.fs_prog.id}&direct_only=true").json()), 0)

        # ?mine=1 includes parent Program for a member assigned only to child Parts
        self.as_member(self.multi_eng)
        mine_ids = {p["id"] for p in self.client.get("/api/projects/?mine=1").json()["results"]}
        self.assertTrue({self.fs_prog.id, self.ic_part.id, self.ev_part.id}.issubset(mine_ids))

        # RBAC: parent Program PM can manage child Part, while Part PM CANNOT manage Program or sibling Part!
        self.as_member(self.prog_pm)
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.ic_part.id}/", {"description": "Oversight edit"}, format="json").status_code,
            200,
        )
        self.as_member(self.part_pm)
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.fs_prog.id}/", {"description": "Denied"}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(f"/api/projects/{self.ev_part.id}/", {"description": "Denied"}, format="json").status_code,
            403,
        )

    def test_season_scoped_program_uniqueness_on_technical_team(self):
        from rest_framework.exceptions import ValidationError as DRFValidationError

        from apps.projects.services import ProjectService

        # Same technical_team + same season -> rejected by ProjectService
        with self.assertRaises(DRFValidationError) as ctx:
            ProjectService.create(
                self.t.admin,
                {
                    "name": "Duplicate ROV 2027 Program",
                    "project_type": ProjectType.TECHNICAL,
                    "hierarchy_role": ProjectHierarchyRole.PROGRAM,
                    "org_unit": self.rov_team,
                    "season": self.season_27,
                    "status": ProjectStatus.PLANNED,
                },
            )
        self.assertIn("org_unit_id", ctx.exception.detail)

        # Different season on same technical_team -> allowed!
        rov_28 = ProjectService.create(
            self.t.admin,
            {
                "name": "MATE ROV 2028 Program",
                "project_type": ProjectType.TECHNICAL,
                "hierarchy_role": ProjectHierarchyRole.PROGRAM,
                "org_unit": self.rov_team,
                "season": self.season_28,
                "status": ProjectStatus.PLANNED,
            },
        )
        self.assertEqual(rov_28.hierarchy_role, ProjectHierarchyRole.PROGRAM)

        # Child Part under existing active Program on technical_team -> allowed!
        rov_part = ProjectService.create(
            self.t.admin,
            {
                "name": "MATE ROV Mini Part",
                "project_type": ProjectType.TECHNICAL,
                "hierarchy_role": ProjectHierarchyRole.PART,
                "parent_project": self.rov_prog,
                "org_unit": self.rov_team,
                "season": self.season_27,
                "status": ProjectStatus.PLANNED,
            },
        )
        self.assertEqual(rov_part.parent_project_id, self.rov_prog.id)

    def test_migration_0011_draft_normalization_helper(self):
        from importlib import import_module

        from django.apps import apps as django_apps

        mig = import_module("apps.projects.migrations.0011_remove_standalone_hierarchy_role")
        club_d = ProjectWizardDraft.objects.create(
            created_by=self.t.admin,
            workflow_type="club",
            payload={"basics": {"name": "Old Club", "hierarchy_role": "standalone", "parent_project_id": 99}},
        )
        tech_d = ProjectWizardDraft.objects.create(
            created_by=self.t.admin,
            workflow_type="technical",
            payload={"basics": {"name": "Old Tech", "hierarchy_role": "standalone"}},
        )
        mig.forwards_migrate_hierarchy(django_apps, None)
        club_d.refresh_from_db()
        tech_d.refresh_from_db()
        self.assertIsNone(club_d.payload["basics"]["hierarchy_role"])
        self.assertIsNone(club_d.payload["basics"]["parent_project_id"])
        self.assertEqual(tech_d.payload["basics"]["hierarchy_role"], "program")
