"""The project creation workflow: a Program with its own unit, then Parts that share its departments."""

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.members.models import MemberRoleType, Membership, OrgUnit, OrgUnitType, Role, RoleScope
from apps.projects.models import Project, ProjectMember, ProjectStatus
from apps.projects.work_fixtures import build_team, person
from apps.subsystems.models import MemberSubsystem, Subsystem
from apps.task_management.models import Season

DRAFTS = "/api/projects/wizard/drafts/"


class ProjectCreationWorkflowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        cls.project_department = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT
        )
        OrgUnit.objects.filter(pk=cls.t.fs_team.pk).update(parent=cls.project_department)
        cls.season = Season.objects.create(code="s2027", year=2027, label="2026-2027", is_active=True)
        cls.next_season = Season.objects.create(code="s2028", year=2028, label="2027-2028")
        cls.head_role = Role.objects.get(code="t-lead")
        cls.member_role = Role.objects.get(code="t-engineer")
        cls.board_role = Role.objects.create(
            code="t-team-lead", name="Team Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL,
            is_leadership=True, can_be_project_manager=True,
        )
        cls.team_lead = person("teamlead")

    def setUp(self):
        cache.clear()  # the API request limits count across tests
        self.client.force_authenticate(self.t.admin)

    # --- Helpers ---

    def draft(self, steps, workflow="technical"):
        """A draft with these steps saved, and the errors each step answered."""
        draft = self.client.post(DRAFTS, {"workflow_type": workflow}, format="json").json()
        problems = {}
        for step, data in steps.items():
            response = self.client.patch(
                f"{DRAFTS}{draft['id']}/steps/{step}/", {"version": draft["version"], "data": data}, format="json"
            )
            self.assertEqual(response.status_code, 200, response.content)
            draft = response.json()["draft"]
            problems[step] = response.json()["step_errors"]
        return draft, problems

    def commit(self, draft, status=ProjectStatus.ACTIVE):
        return self.client.post(
            f"{DRAFTS}{draft['id']}/commit/",
            {"target_status": status, "send_invitation_emails": False},
            format="json",
        )

    def create(self, steps, status=ProjectStatus.ACTIVE, workflow="technical"):
        draft, _problems = self.draft(steps, workflow)
        response = self.commit(draft, status)
        self.assertEqual(response.status_code, 201, response.content)
        return Project.objects.get(pk=response.json()["project"]["id"])

    def program(self):
        """The Formula Student 2027 Program, with only its basics and its Team Lead."""
        return self.create({
            "basics": {"name": "Formula Student 2027", "hierarchy_role": "program", "season_id": self.season.id},
            "org_structure": {
                "mode": "new",
                "new_org_unit": {"temp_id": "tmp-org-fs", "name": "Formula Student 2027", "type": "technical_team"},
            },
            "members_assignments": {"project_manager_ref": self.team_lead.id},
        })

    def electrical(self, program):
        unit = OrgUnit.objects.create(
            code="t-electrical", name="Electrical", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=program.org_unit
        )
        Membership.objects.create(member=self.t.lead, org_unit=unit, role=self.head_role, is_primary=False)
        Membership.objects.create(member=self.t.engineer, org_unit=unit, role=self.member_role, is_primary=False)
        Membership.objects.create(member=self.t.teammate, org_unit=unit, role=self.member_role, is_primary=False)
        return unit

    def part(self, name, program, unit, *, subsystems=None, people=None, **basics):
        return {
            "basics": {"name": name, "hierarchy_role": "part", "parent_project_id": program.id, **basics},
            "child_departments": {"existing_org_unit_ids": [unit.id], "new_departments": []},
            "subsystems": subsystems or {},
            "members_assignments": people or {},
        }

    # --- Programs ---

    def test_a_program_creates_its_unit_and_needs_only_its_team_lead(self):
        program = self.program()
        self.assertEqual(program.status, ProjectStatus.ACTIVE)
        self.assertEqual(program.org_unit.parent, self.project_department)
        self.assertEqual(program.org_unit.type, OrgUnitType.TECHNICAL_TEAM)
        self.assertEqual([unit.name for unit in program.departments.all()], ["Team Board"])

    def test_a_program_without_team_lead_or_on_an_existing_unit_is_refused(self):
        draft, problems = self.draft({
            "basics": {"name": "FS", "hierarchy_role": "program", "season_id": self.season.id},
            "org_structure": {"mode": "existing", "existing_org_unit_id": self.t.fs_team.id},
        })
        self.assertEqual([p["field"] for p in problems["org_structure"]], ["mode"])
        answer = self.commit(draft, ProjectStatus.PLANNED)
        self.assertEqual(answer.status_code, 400)
        self.assertIn("project_manager_ref", {e["field"] for e in answer.json()["errors"]})

    # --- Parts ---

    def test_ev_and_ic_share_a_department_but_each_has_its_own_wiring(self):
        program = self.program()
        unit = self.electrical(program)
        ev = self.create(self.part(
            "EV 2027", program, unit,
            subsystems={"new_subsystems": [
                {"temp_id": "tmp-sub-w", "name": "Wiring", "description": "Harness", "org_unit_ref": unit.id}
            ]},
            people={
                "project_manager_ref": self.t.manager.id,
                "org_memberships": [
                    {"member_ref": self.t.engineer.id, "org_unit_ref": unit.id, "role_ref": self.member_role.id}
                ],
                "subsystem_assignments": [{"member_ref": self.t.engineer.id, "subsystem_ref": "tmp-sub-w"}],
            },
        ))
        ev_wiring = Subsystem.objects.get(project=ev)
        memberships = list(Membership.objects.filter(org_unit=unit).values_list("member_id", "role_id"))

        ic = self.create(self.part(
            "IC 2027", program, unit,
            subsystems={"selected_existing_subsystems": [
                {"source_subsystem_id": ev_wiring.id, "org_unit_ref": unit.id}
            ]},
            people={"project_manager_ref": self.t.manager.id},
        ))
        ic_wiring = Subsystem.objects.get(project=ic)
        self.assertNotEqual(ev_wiring.pk, ic_wiring.pk)
        self.assertEqual((ic_wiring.name, ic_wiring.description, ic_wiring.org_unit), ("Wiring", "Harness", unit))
        # Nobody and nothing of the EV's work comes along.
        self.assertFalse(MemberSubsystem.objects.filter(subsystem=ic_wiring).exists())
        self.assertEqual(MemberSubsystem.objects.get(subsystem=ev_wiring).member, self.t.engineer)
        # The department is linked, not copied, and its people keep their roles.
        self.assertEqual(OrgUnit.objects.filter(name="Electrical").count(), 1)
        self.assertEqual(list(ic.departments.all()), [unit])
        self.assertCountEqual(
            Membership.objects.filter(org_unit=unit).values_list("member_id", "role_id"), memberships
        )
        # Its head comes with it, in both cars.
        for part in (ev, ic):
            self.assertEqual((part.season, part.org_unit), (self.season, program.org_unit))
            row = ProjectMember.objects.get(project=part, member=self.t.lead)
            self.assertEqual((row.role_ref, row.org_unit), (self.head_role, unit))

        # Changing or deleting one never touches the other.
        self.client.patch(f"/api/subsystems/{ic_wiring.id}/", {"name": "Wiring loom"}, format="json")
        self.assertEqual(self.client.delete(f"/api/subsystems/{ic_wiring.id}/").status_code, 204)
        ev_wiring.refresh_from_db()
        self.assertEqual(ev_wiring.name, "Wiring")

    def test_a_part_cannot_have_two_subsystems_with_one_name_in_a_department(self):
        program = self.program()
        unit = self.electrical(program)
        wiring = Subsystem.objects.create(name="Wiring", project=program, org_unit=unit)
        _draft, problems = self.draft(self.part("EV", program, unit, subsystems={
            "selected_existing_subsystems": [{"source_subsystem_id": wiring.id, "org_unit_ref": unit.id}],
            "new_subsystems": [{"temp_id": "tmp-sub-w", "name": " wiring", "org_unit_ref": unit.id}],
        }))
        self.assertEqual([p["field"] for p in problems["subsystems"]], ["name"])

        same = {"name": "WIRING", "project_id": program.id, "org_unit_id": unit.id}
        self.assertEqual(self.client.post("/api/subsystems/", same, format="json").status_code, 400)

    def test_a_part_has_the_season_of_its_program(self):
        program = self.program()
        unit = self.electrical(program)
        _draft, problems = self.draft(self.part("EV", program, unit, season_id=self.next_season.id))
        self.assertEqual([p["field"] for p in problems["basics"]], ["season_id"])

        data = {"name": "EV", "parent_project_id": program.id, "org_unit_id": program.org_unit_id, "status": "planned"}
        refused = self.client.post("/api/projects/", {**data, "season_id": self.next_season.id}, format="json")
        self.assertEqual(refused.status_code, 400)
        made = self.client.post("/api/projects/", data, format="json")
        self.assertEqual(made.status_code, 201, made.content)
        self.assertEqual(Project.objects.get(pk=made.json()["id"]).season, self.season)

    def test_heads_admins_and_roles_of_a_department_cannot_be_changed_from_a_part(self):
        program = self.program()
        unit = self.electrical(program)

        def problems_for(member, role):
            row = {"member_ref": member.id, "org_unit_ref": unit.id, "role_ref": role.id}
            return self.draft(self.part("EV", program, unit, people={"org_memberships": [row]}))[1]["members_assignments"]

        self.assertEqual(len(problems_for(self.t.outsider, self.head_role)), 2)  # a second head
        self.assertEqual(len(problems_for(self.t.outsider, self.board_role)), 1)
        self.assertTrue(problems_for(self.t.engineer, self.head_role))
        self.assertTrue(problems_for(self.t.lead, self.member_role))
        self.assertEqual(problems_for(self.t.engineer, self.member_role), [])
        self.assertEqual(problems_for(self.t.outsider, self.member_role), [])  # a new member joins

    def test_a_new_department_needs_its_head_and_a_member_and_serves_the_next_part(self):
        program = self.program()
        steps = {
            "basics": {"name": "EV", "hierarchy_role": "part", "parent_project_id": program.id},
            "child_departments": {"new_departments": [{"temp_id": "tmp-org-bat", "name": "Battery"}]},
            "roles": {"new_roles": [
                {"temp_id": "tmp-role-h", "name": "Battery Head", "role_type": "head_of_department",
                 "org_unit_ref": "tmp-org-bat"},
                {"temp_id": "tmp-role-m", "name": "Battery Member", "role_type": "member",
                 "org_unit_ref": "tmp-org-bat"},
            ]},
        }
        draft, _problems = self.draft(steps)
        answer = self.commit(draft, ProjectStatus.PLANNED)
        self.assertEqual(answer.status_code, 400)
        self.assertEqual(
            {e["field"] for e in answer.json()["errors"]}, {"department_head", "department_member"}
        )

        steps["members_assignments"] = {"org_memberships": [
            {"member_ref": self.t.outsider.id, "org_unit_ref": "tmp-org-bat", "role_ref": "tmp-role-h"},
            {"member_ref": self.t.teammate.id, "org_unit_ref": "tmp-org-bat", "role_ref": "tmp-role-m"},
        ]}
        self.create(steps, ProjectStatus.PLANNED)
        battery = OrgUnit.objects.get(name="Battery")
        self.assertEqual((battery.parent, battery.head_member), (program.org_unit, self.t.outsider))

        ic = self.create(self.part("IC", program, battery), ProjectStatus.PLANNED)
        self.assertTrue(ProjectMember.objects.filter(project=ic, member=self.t.outsider, org_unit=battery).exists())

    def test_a_department_has_one_head_role(self):
        program = self.program()
        unit = self.electrical(program)

        def problems(*roles):
            steps = self.part("EV", program, unit)
            steps["child_departments"]["new_departments"] = [{"temp_id": "tmp-org-bat", "name": "Battery"}]
            steps["roles"] = {"new_roles": [
                {"temp_id": f"tmp-role-{i}", "name": f"Role {i}", "role_type": role_type, "org_unit_ref": ref}
                for i, (role_type, ref) in enumerate(roles)
            ]}
            return [p["field"] for p in self.draft(steps)[1]["roles"]]

        head, member = "head_of_department", "member"
        self.assertEqual(problems((head, "tmp-org-bat"), (member, "tmp-org-bat"), (member, "tmp-org-bat")), [])
        self.assertEqual(problems((head, "tmp-org-bat"), (head, "tmp-org-bat")), ["role_type"])
        self.assertEqual(problems((head, unit.id)), ["role_type"])  # held by its head already

    def test_a_department_gives_its_own_roles_only_and_a_team_board_has_no_head(self):
        self.client.credentials(HTTP_ACCEPT_LANGUAGE="en")
        program = self.program()
        board = program.departments.get()
        unit = self.electrical(program)
        elsewhere = Role.objects.create(
            code="t-aero", name="Aerodynamics Engineer", role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL
        )
        made_for_it = Role.objects.create(
            name="Wiring Engineer", role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL,
            project=program, org_unit=unit,
        )

        def problems(department, role=None, new_role=None):
            steps = self.part("EV", program, department)
            del steps["members_assignments"]  # the roles are saved first
            if new_role:
                steps["roles"] = {"new_roles": [{"temp_id": "tmp-role-n", "name": "New", **new_role}]}
            steps["members_assignments"] = {"org_memberships": [{
                "member_ref": self.t.outsider.id, "org_unit_ref": department.id,
                "role_ref": "tmp-role-n" if new_role else role.id,
            }]}
            found = self.draft(steps)[1]
            return [p["message"] for step in ("roles", "members_assignments") for p in found.get(step, [])]

        no_head = "“Team Board” is led by its Team Lead: it has no head of department."
        self.assertEqual(problems(board, self.head_role), [no_head])
        self.assertIn(no_head, problems(board, new_role={"role_type": "head_of_department", "org_unit_ref": board.id}))
        self.assertEqual(problems(board, new_role={"role_type": "member", "org_unit_ref": board.id}), [])
        self.assertEqual(
            problems(unit, elsewhere), ["The role “Aerodynamics Engineer” does not belong to “Electrical”."]
        )
        self.assertEqual(problems(unit, made_for_it), [])
        self.assertEqual(problems(unit, self.member_role), [])  # held in it already

    def test_a_role_is_never_given_to_a_subsystem(self):
        program = self.program()
        unit = self.electrical(program)
        steps = self.part("EV", program, unit, subsystems={
            "new_subsystems": [{"temp_id": "tmp-sub-w", "name": "Wiring", "org_unit_ref": unit.id}]
        })
        steps["roles"] = {"new_roles": [
            {"temp_id": "tmp-role-w", "name": "Wirer", "org_unit_ref": unit.id, "subsystem_ref": "tmp-sub-w"}
        ]}
        self.assertEqual([p["field"] for p in self.draft(steps)[1]["roles"]], ["subsystem_ref"])

    def test_only_an_active_part_needs_its_manager(self):
        program = self.program()
        steps = self.part("EV", program, self.electrical(program))
        draft, _problems = self.draft(steps)
        active = self.client.post(f"{DRAFTS}{draft['id']}/validate/", {"target_status": "active"}, format="json")
        self.assertEqual([e["field"] for e in active.json()["errors"]], ["project_manager_ref"])
        self.assertEqual(self.commit(draft, ProjectStatus.PLANNED).status_code, 201)

        data = {"name": "IC", "parent_project_id": program.id, "org_unit_id": program.org_unit_id, "status": "active"}
        self.assertEqual(self.client.post("/api/projects/", data, format="json").status_code, 400)

    # --- Who may create what ---

    def test_a_team_admin_creates_parts_of_their_own_team_only(self):
        program = self.program()
        unit = self.electrical(program)
        self.client.force_authenticate(self.team_lead)
        rights = self.client.get("/api/projects/wizard/bootstrap/").json()["rights"]
        self.assertTrue(rights["can_create_parts"])
        self.assertFalse(rights["can_create_programs"] or rights["can_create_club_projects"])

        self.create(self.part("EV", program, unit, people={"project_manager_ref": self.t.manager.id}))
        elsewhere = self.draft(self.part("Other", self.t.ev, self.t.electronics))[0]
        self.assertEqual(self.commit(elsewhere, ProjectStatus.PLANNED).status_code, 400)
        refused = self.draft({"basics": {"name": "FS", "hierarchy_role": "program"}})[1]["basics"]
        self.assertEqual([p["field"] for p in refused], ["hierarchy_role"])

    def test_a_unit_leader_creates_a_planned_club_project_without_other_people_s_addresses(self):
        self.client.force_authenticate(self.t.manager)  # heads the Projects Office
        bootstrap = self.client.get("/api/projects/wizard/bootstrap/").json()
        self.assertEqual(bootstrap["technical_programs"], [])
        self.assertEqual({m["email"] for rows in bootstrap["department_members"].values() for m in rows}, {""})

        steps = {
            "basics": {"name": "Open day"},
            "org_structure": {"mode": "existing", "existing_org_unit_id": self.t.office.id},
        }
        project = self.create(steps, ProjectStatus.PLANNED, "club")
        self.assertEqual((project.org_unit, project.project_manager), (self.t.office, None))

        steps["members_assignments"] = {"project_manager_ref": self.t.manager.id}
        self.assertEqual(
            [p["field"] for p in self.draft(steps, "club")[1]["members_assignments"]], ["project_manager_ref"]
        )

    def test_the_messages_are_in_the_language_of_the_reader(self):
        draft = self.client.post(DRAFTS, {"workflow_type": "technical"}, format="json").json()
        url = f"{DRAFTS}{draft['id']}/validate/"
        messages = {
            language: self.client.post(url, HTTP_ACCEPT_LANGUAGE=language).json()["errors"][0]["message"]
            for language in ("en", "fr", "ar")
        }
        self.assertEqual(messages["en"], "Give the project a name.")
        self.assertEqual(len(set(messages.values())), 3)
