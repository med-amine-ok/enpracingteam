"""Phase 2 tests: Project hierarchy, safe delete, scoped ProjectMember CRUD & SEC-03 isolation,
Dual-Path Project Creation Wizard (Club & Technical, optimistic lock, idempotency, atomic rollback),
and canonical Project B seed_projects + seed_all --verify + seed_demo coexistence."""
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.management import call_command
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
    ProjectCategory,
    ProjectKind,
    ProjectMember,
    ProjectMemberScope,
    ProjectStatus,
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
            category=ProjectCategory.FORMULA_STUDENT,
            project_kind=ProjectKind.TECHNICAL_PROGRAM,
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
                "category": ProjectCategory.EV,
                "project_kind": ProjectKind.TECHNICAL_PART,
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
        self.assertEqual(data["project_kind"], ProjectKind.TECHNICAL_PART)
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

        # Filters work cleanly
        children = self.client.get(f"/api/projects/?parent_project={self.fs_program.id}").json()["results"]
        self.assertEqual([p["id"] for p in children], [data["id"]])

        programs = self.client.get("/api/projects/?project_kind=technical_program").json()["results"]
        self.assertEqual([p["id"] for p in programs], [self.fs_program.id])

        top_level = self.client.get("/api/projects/?parent_project=none").json()["results"]
        self.assertNotIn(data["id"], [p["id"] for p in top_level])

        searched = self.client.get("/api/projects/?search=TEV27").json()["results"]
        self.assertEqual([p["id"] for p in searched], [data["id"]])

    def test_hierarchy_rejects_invalid_parent_and_org_mismatch(self):
        self.as_member(self.t.admin)
        # Non-technical_program parent rejected
        bad_parent = self.client.post(
            "/api/projects/",
            {
                "name": "Bad Part",
                "category": ProjectCategory.EV,
                "parent_project_id": self.t.ev.id,
                "org_unit_id": self.t.fs_team.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(bad_parent.status_code, 400)
        self.assertIn("parent_project_id", bad_parent.json())

        # Mismatched org_unit vs parent_project rejected
        bad_org = self.client.post(
            "/api/projects/",
            {
                "name": "Wrong Org Part",
                "category": ProjectCategory.EV,
                "parent_project_id": self.fs_program.id,
                "org_unit_id": self.rov_team.id,
                "status": ProjectStatus.PLANNED,
            },
            format="json",
        )
        self.assertEqual(bad_org.status_code, 400)
        self.assertIn("org_unit_id", bad_org.json())

    def test_safe_delete_permissions_and_blocking_relations(self):
        empty = Project.objects.create(
            name="Empty Project",
            category=ProjectCategory.CLUB,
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
            category=ProjectCategory.COMPLEMENTARY,
            project_kind=ProjectKind.TECHNICAL_STANDALONE,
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
                "data": {"name": "ENP Open Day", "category": "club_project", "key": "OPD27"},
            },
            format="json",
        )
        self.assertEqual(step1.status_code, 200)
        self.assertEqual(step1.json()["draft"]["version"], 2)

        stale = self.client.patch(
            f"/api/projects/wizard/drafts/{draft_id}/steps/basics/",
            {"version": 1, "data": {"name": "Stale", "category": "club_project"}},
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
                    "category": "club_project",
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
                            "temp_id": "tmp-role-1",
                            "name": "Summit Coordinator",
                            "permission_group_id": self.members_group.id,
                            "is_project_specific": True,
                        }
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
                    "category": "complementary_competition",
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
                            "temp_id": "tmp-role-eng",
                            "name": "Avionics Engineer",
                            "scope": RoleScope.TECHNICAL_PROJECT,
                            "permission_group_id": self.members_group.id,
                        }
                    ]
                },
            ),
            ("roster", {"existing_member_ids": [self.t.manager.id, self.t.engineer.id]}),
            (
                "assignments",
                {
                    "project_manager_ref": self.t.manager.id,
                    "org_memberships": [
                        {
                            "member_ref": self.t.engineer.id,
                            "org_unit_ref": "tmp-org-av",
                            "role_ref": "tmp-role-eng",
                        }
                    ],
                    "subsystem_assignments": [
                        {
                            "member_ref": self.t.engineer.id,
                            "subsystem_ref": "tmp-sub-1",
                            "member_level": "main",
                        }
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
        self.assertEqual(len(summary["subsystem_assignment_ids"]), 1)

        proj = Project.objects.get(code="drone-2027")
        self.assertEqual(proj.project_kind, ProjectKind.TECHNICAL_STANDALONE)
        self.assertEqual(proj.org_unit.type, OrgUnitType.TECHNICAL_TEAM)
        self.assertEqual(Subsystem.objects.filter(project=proj).count(), 3)
        self.assertEqual(MemberSubsystem.objects.filter(subsystem__project=proj).count(), 1)
        draft_obj = ProjectWizardDraft.objects.get(pk=did)
        self.assertEqual(draft_obj.status, WizardDraftStatus.COMMITTED)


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
        self.assertEqual(fs.project_kind, ProjectKind.TECHNICAL_PROGRAM)
        self.assertEqual((ic.parent_project_id, ev.parent_project_id), (fs.id, fs.id))
        self.assertEqual(rov.project_kind, ProjectKind.TECHNICAL_STANDALONE)
        self.assertEqual(rov.org_unit.code, "rov-team")
        self.assertEqual(ProjectDepartment.objects.filter(project=ic).count(), 5)
        self.assertEqual(ProjectDepartment.objects.filter(project=ev).count(), 1)
        self.assertEqual((fs.key, ic.key, ev.key, rov.key), ("FS27", "IC27", "EV27", "ROV27"))

        # seed_demo runs cleanly alongside canonical projects without uniq_project_key collision
        call_command("seed_demo", stdout=StringIO())
        demo_ev = Project.objects.get(code="demo-ev-2027")
        self.assertEqual(demo_ev.key, "DEV27")
        call_command("seed_demo", "--clear", stdout=StringIO())
        self.assertEqual(Project.objects.filter(code__in=("fs-2027", "ic-2027", "ev-2027", "rov-2027")).count(), 4)
