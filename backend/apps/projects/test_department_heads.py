"""Department heads in the FS team's projects (testers' feedback, 2026-12): they create tasks and subtasks for their
department, lead those, create projects for their unit, and edit their department's regular members."""

from rest_framework.test import APITestCase

from apps.members.models import MemberRoleType, Membership, OrgUnit, OrgUnitType, Role, RoleScope
from apps.projects.models import ProjectType
from apps.tasks.models import Task

from .work_fixtures import build_team, person


class DepartmentHeadTests(APITestCase):
    def setUp(self):
        self.team = build_team()
        self.client.force_authenticate(self.team.lead)  # heads Electronics, under the FS team

    def create_task(self, **extra):
        return self.client.post("/api/tasks/", {"project_id": self.team.ic.pk, "title": "Harness", **extra},
                                format="json")

    def test_head_creates_a_task_in_the_fs_team_project_for_their_department(self):
        answer = self.create_task()
        self.assertEqual(answer.status_code, 201, answer.content)
        self.assertEqual(answer.json()["department"]["id"], self.team.electronics.pk)
        project = self.client.get(f"/api/projects/{self.team.ic.pk}/").json()
        self.assertTrue(project["permissions"]["create_task"])
        self.assertEqual([unit["id"] for unit in project["task_departments"]], [self.team.electronics.pk])

    def test_head_creates_a_subtask_and_sets_the_points_of_their_department_task(self):
        task_id = self.create_task().json()["id"]
        sub = self.client.post("/api/tasks/", {"project_id": self.team.ic.pk, "parent_id": task_id, "title": "Pinout"},
                               format="json")
        self.assertEqual(sub.status_code, 201, sub.content)
        self.assertEqual(sub.json()["department"]["id"], self.team.electronics.pk)
        points = self.client.patch(f"/api/tasks/{task_id}/", {"points": 3}, format="json")
        self.assertEqual(points.status_code, 200, points.content)

    def test_head_cannot_give_a_task_to_another_department(self):
        answer = self.create_task(department_id=self.team.aero.pk)
        self.assertEqual(answer.status_code, 400)
        self.assertIn("department_id", answer.json())

    def test_head_does_not_lead_another_departments_task(self):
        task = Task.objects.create(project=self.team.ic, title="Wing", department=self.team.aero,
                                   created_by=self.team.admin)
        answer = self.client.patch(f"/api/tasks/{task.pk}/", {"title": "Mine"}, format="json")
        self.assertEqual(answer.status_code, 403)

    def test_regular_member_still_cannot_create_tasks_outside_their_work(self):
        self.client.force_authenticate(self.team.outsider)
        self.assertEqual(self.create_task().status_code, 403)

    def test_a_listed_department_takes_part_in_another_units_project(self):
        self.client.force_authenticate(self.team.admin)
        office_project = self.client.post("/api/projects/", {
            "name": "Open day", "project_type": ProjectType.CLUB, "status": "planned",
            "org_unit_id": self.team.office.pk, "department_ids": [self.team.electronics.pk],
        }, format="json")
        self.assertEqual(office_project.status_code, 201, office_project.content)
        self.client.force_authenticate(self.team.lead)
        answer = self.client.post("/api/tasks/", {"project_id": office_project.json()["id"], "title": "Stand"},
                                  format="json")
        self.assertEqual(answer.status_code, 201, answer.content)

    def test_head_creates_a_project_for_their_unit_only_without_naming_its_manager(self):
        # Group 3 RBAC: Technical Department Heads cannot create projects (Programs/Parts belong to Team Board).
        tech_creating = self.client.get("/api/projects/creating/").json()
        self.assertFalse(tech_creating["can_create"])
        self.assertFalse(tech_creating["can_name_manager"])
        self.assertEqual(
            self.client.post("/api/projects/", {"name": "Telemetry", "status": "planned",
                                                "org_unit_id": self.team.electronics.pk}, format="json").status_code,
            403,
        )

        # Group 2 RBAC: Club Department Heads CAN create Club projects for their own Club department only,
        # without naming a manager.
        club_head = person("clubhead")
        club_head_role = Role.objects.create(
            code="t-club-head", name="Club Dept Head", role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
            scope=RoleScope.CLUB, is_leadership=True,
        )
        other_club = OrgUnit.objects.create(code="t-media", name="Media", type=OrgUnitType.CLUB_DEPARTMENT)
        Membership.objects.create(member=club_head, org_unit=self.team.office, role=club_head_role)
        self.client.force_authenticate(club_head)
        creating = self.client.get("/api/projects/creating/").json()
        self.assertTrue(creating["can_create"])
        self.assertFalse(creating["can_name_manager"])
        self.assertIn(self.team.office.pk, creating["unit_ids"])
        self.assertNotIn(other_club.pk, creating["unit_ids"])
        base = {"name": "Open Day", "project_type": ProjectType.CLUB, "status": "planned"}
        mine = self.client.post("/api/projects/", {**base, "org_unit_id": self.team.office.pk}, format="json")
        self.assertEqual(mine.status_code, 201, mine.content)
        self.assertEqual(mine.json()["project_type"], ProjectType.CLUB)
        self.assertTrue(mine.json()["permissions"]["edit"])
        other = self.client.post("/api/projects/", {**base, "name": "X", "org_unit_id": other_club.pk}, format="json")
        self.assertEqual(other.status_code, 400)
        manager = self.client.post("/api/projects/", {**base, "name": "Y", "org_unit_id": self.team.office.pk,
                                                      "project_manager_id": club_head.pk}, format="json")
        self.assertEqual(manager.status_code, 400)

    def test_regular_member_cannot_create_projects(self):
        self.client.force_authenticate(self.team.engineer)
        self.assertFalse(self.client.get("/api/projects/creating/").json()["can_create"])


class HeadEditsMembersTests(APITestCase):
    def setUp(self):
        self.team = build_team()
        self.client.force_authenticate(self.team.lead)

    def test_head_edits_a_regular_member_of_their_department(self):
        url = f"/api/members/{self.team.engineer.pk}/manage/"
        self.assertEqual(self.client.get(url).status_code, 200)
        answer = self.client.patch(url, {"phone": "0555 00 00 00"}, format="json")
        self.assertEqual(answer.status_code, 200, answer.content)
        self.team.engineer.refresh_from_db()
        self.assertEqual(self.team.engineer.phone, "0555 00 00 00")

    def test_head_does_not_change_the_email(self):
        answer = self.client.patch(f"/api/members/{self.team.engineer.pk}/manage/", {"email": "new@example.invalid"},
                                   format="json")
        self.assertEqual(answer.status_code, 400)

    def test_head_does_not_edit_members_of_another_department_or_leaders(self):
        self.assertEqual(self.client.get(f"/api/members/{self.team.teammate.pk}/manage/").status_code, 403)
        other_lead = person("otherlead")
        Membership.objects.create(member=other_lead, org_unit=self.team.electronics,
                                  role=Role.objects.get(code="t-lead"))
        self.assertEqual(self.client.get(f"/api/members/{other_lead.pk}/manage/").status_code, 403)

    def test_head_ends_a_regular_membership_in_their_department_only(self):
        lab = OrgUnit.objects.create(code="t-lab", name="Lab", type=OrgUnitType.CLUB_DEPARTMENT)
        club_role = Role.objects.create(code="t-club", name="Member", role_type=MemberRoleType.MEMBER,
                                        scope=RoleScope.CLUB)
        elsewhere = Membership.objects.create(member=self.team.engineer, org_unit=lab, role=club_role,
                                              member_level="main", is_primary=False)
        base = f"/api/members/{self.team.engineer.pk}/manage/memberships/"
        self.assertEqual(self.client.post(f"{base}{elsewhere.pk}/end/").status_code, 403)
        own = self.team.engineer.memberships.get(org_unit=self.team.electronics)
        self.assertEqual(self.client.post(f"{base}{own.pk}/end/").status_code, 200)

    def test_regular_member_edits_nobody(self):
        self.client.force_authenticate(self.team.engineer)
        self.assertEqual(self.client.get(f"/api/members/{self.team.teammate.pk}/manage/").status_code, 403)
