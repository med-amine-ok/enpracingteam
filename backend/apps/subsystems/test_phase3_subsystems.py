"""Comprehensive Phase 3 tests: full Subsystems engine, custom lifecycles, cloning,
member assignments/transitions, team-subtree RBAC isolation (SEC-03), PII safety (SEC-08),
and canonical seed_subsystems verification."""

from io import StringIO

from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.communication.models import Notification, NotificationKind
from apps.members.models import Member, Membership, OrgUnit, OrgUnitType, Role
from apps.members.services import GroupSyncService
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.subsystems.models import (
    LifecycleStep,
    MemberLevel,
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
    SubsystemStatusHistory,
    SubsystemStatusSource,
    SubsystemStepProgress,
)
from apps.task_management.tests.fixtures import official_deliverable


class Phase3SubsystemsTestCase(APITestCase):
    """End-to-end verification of Phase 3 models, services, RBAC, APIs, and canonical seeds."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_all", stdout=StringIO())

        cls.admin = Member.objects.create_user(
            email="p3-admin@enp.test",
            password="pass",
            first_name="Sys",
            last_name="Admin",
            is_superuser=True,
            is_staff=True,
        )

        # Canonical projects & org units
        cls.fs_prog = Project.objects.get(code="fs-2027")
        cls.ic_proj = Project.objects.get(code="ic-2027")
        cls.ev_proj = Project.objects.get(code="ev-2027")
        cls.rov_proj = Project.objects.get(code="rov-2027")

        cls.fs_team = OrgUnit.objects.get(code="fs-team")
        cls.fs_elec = OrgUnit.objects.get(code="fs-electronics")
        cls.fs_power = OrgUnit.objects.get(code="fs-powertrain")
        cls.rov_team = OrgUnit.objects.get(code="rov-team")
        cls.dept_media = OrgUnit.objects.get(code="dept-media")

        # Create an ROV technical department under rov-team to test strict FS <-> ROV isolation
        cls.rov_mech = OrgUnit.objects.create(
            code="rov-mechanics-test",
            name="ROV Mechanics",
            type=OrgUnitType.TECHNICAL_DEPARTMENT,
            parent=cls.rov_team,
            is_active=True,
        )

        # Create a club project (must reject subsystems; Club projects have hierarchy_role=None)
        cls.club_proj = Project.objects.create(
            code="club-media-test",
            name="Club Media Campaign",
            project_type=ProjectType.CLUB,
            hierarchy_role=None,
            org_unit=cls.dept_media,
            status=ProjectStatus.ACTIVE,
        )

        # Users with distinct RBAC scopes
        cls.fs_admin = Member.objects.create_user(
            email="p3-fs-admin@enp.test", password="pass", first_name="FS", last_name="Lead"
        )
        cls.rov_admin = Member.objects.create_user(
            email="p3-rov-admin@enp.test", password="pass", first_name="ROV", last_name="Lead"
        )
        cls.elec_head = Member.objects.create_user(
            email="p3-elec-head@enp.test", password="pass", first_name="Elec", last_name="Head"
        )
        cls.elec_eng = Member.objects.create_user(
            email="p3-elec-eng@enp.test", password="pass", first_name="Elec", last_name="Engineer"
        )
        cls.power_eng = Member.objects.create_user(
            email="p3-power-eng@enp.test", password="pass", first_name="Power", last_name="Engineer"
        )

        fs_lead_role = Role.objects.get(code="team-lead")
        rov_lead_role = Role.objects.get(code="team-lead")
        fs_head_role = Role.objects.get(code="electronics-lead-engineer")
        fs_member_role = Role.objects.get(code="fs-member")

        Membership.objects.create(member=cls.fs_admin, org_unit=cls.fs_team, role=fs_lead_role, is_primary=True)
        Membership.objects.create(member=cls.rov_admin, org_unit=cls.rov_team, role=rov_lead_role, is_primary=True)
        Membership.objects.create(member=cls.elec_head, org_unit=cls.fs_elec, role=fs_head_role, is_primary=True)
        Membership.objects.create(
            member=cls.elec_eng,
            org_unit=cls.fs_elec,
            role=fs_member_role,
            member_level=MemberLevel.MAIN,
            is_primary=True,
        )
        Membership.objects.create(
            member=cls.power_eng,
            org_unit=cls.fs_power,
            role=fs_member_role,
            member_level=MemberLevel.MAIN,
            is_primary=True,
        )
        GroupSyncService.sync_members(
            [cls.fs_admin.id, cls.rov_admin.id, cls.elec_head.id, cls.elec_eng.id, cls.power_eng.id]
        )

    def as_user(self, member):
        self.client.force_authenticate(member)

    # ------------------------------------------------------------------
    # 1. Canonical seed_subsystems & seed_all --verify
    # ------------------------------------------------------------------

    def test_canonical_seed_subsystems_idempotent_and_verified(self):
        self.assertEqual(Subsystem.objects.filter(project=self.ic_proj).count(), 15)
        self.assertEqual(Subsystem.objects.filter(project=self.ev_proj).count(), 9)
        self.assertEqual(Subsystem.objects.count(), 24)

        hv = Subsystem.objects.get(code="ev-hv-system")
        lv = Subsystem.objects.get(code="ev-lv-system")
        self.assertEqual(hv.children.count(), 3)
        self.assertEqual(lv.children.count(), 3)

        # IC subsystems have 7 steps, EV subsystems have 4 steps
        self.assertEqual(
            SubsystemStepProgress.objects.filter(subsystem__code="ic-steering-system").count(), 7
        )
        self.assertEqual(
            SubsystemStepProgress.objects.filter(subsystem__code="ev-hv-wiring-harness").count(), 4
        )
        self.assertEqual(SubsystemStatusHistory.objects.filter(source=SubsystemStatusSource.SEED).count(), 24)
        self.assertEqual(MemberSubsystem.objects.filter(end_date__isnull=True).count(), 30)

        # Confirmed canonical assignment: Hani Sofiane Chikhar MAIN on ev-hv-wiring-harness
        self.assertTrue(
            MemberSubsystem.objects.filter(
                subsystem__code="ev-hv-wiring-harness",
                member__code="chikhar-hani-sofiane",
                member_level=MemberLevel.MAIN,
                end_date__isnull=True,
            ).exists()
        )

        # Re-running seed_subsystems preserves live status modifications and passes --verify
        wiring = Subsystem.objects.get(code="ev-hv-wiring-harness")
        wiring.status = SubsystemStatus.BLOCKED
        wiring.save(update_fields=["status"])

        call_command("seed_subsystems", stdout=StringIO())
        call_command("seed_all", "--verify", stdout=StringIO())

        wiring.refresh_from_db()
        self.assertEqual(wiring.status, SubsystemStatus.BLOCKED)
        self.assertEqual(Subsystem.objects.count(), 24)

    # ------------------------------------------------------------------
    # 2. Strict Team-Subtree RBAC Isolation (SEC-03) & CRUD Invariants
    # ------------------------------------------------------------------

    def test_rbac_team_isolation_and_domain_invariants(self):
        # ROV admin cannot create a subsystem inside FS electronics
        self.as_user(self.rov_admin)
        resp = self.client.post(
            "/api/subsystems/",
            {
                "name": "Unauthorized FS Box",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

        # ROV admin CAN create a subsystem inside rov-2027 / rov-mechanics
        resp = self.client.post(
            "/api/subsystems/",
            {
                "name": "Thruster Pod",
                "code": "rov-thruster-pod",
                "project_id": self.rov_proj.id,
                "org_unit_id": self.rov_mech.id,
                "description": "6-DOF thruster assembly",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        rov_sub_id = resp.json()["id"]
        self.assertEqual(resp.json()["total_steps"], 7)

        # FS admin CANNOT edit or delete ROV subsystem (strict isolation)
        self.as_user(self.fs_admin)
        self.assertEqual(
            self.client.patch(f"/api/subsystems/{rov_sub_id}/", {"name": "Hacked"}, format="json").status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/subsystems/{rov_sub_id}/").status_code, 403)

        # Reject club project and non-technical org_unit; ALLOW Technical Program (Executable Program model)
        self.as_user(self.admin)
        self.assertEqual(
            self.client.post(
                "/api/subsystems/",
                {"name": "Bad Club Sub", "project_id": self.club_proj.id, "org_unit_id": self.fs_elec.id},
                format="json",
            ).status_code,
            400,
        )
        prog_sub_resp = self.client.post(
            "/api/subsystems/",
            {"name": "Direct Program Sub", "project_id": self.fs_prog.id, "org_unit_id": self.fs_elec.id},
            format="json",
        )
        self.assertEqual(prog_sub_resp.status_code, 201)
        self.assertEqual(
            self.client.delete(f"/api/subsystems/{prog_sub_resp.json()['id']}/").status_code,
            204,
        )
        self.assertEqual(
            self.client.post(
                "/api/subsystems/",
                {"name": "Bad Dept Sub", "project_id": self.ev_proj.id, "org_unit_id": self.dept_media.id},
                format="json",
            ).status_code,
            400,
        )

    def test_hierarchy_depth_cycle_and_safe_delete(self):
        self.as_user(self.elec_head)
        # Depth 1 (root) -> Depth 2 (child) -> Depth 3 (grandchild) -> Depth 4 (rejected!)
        r1 = self.client.post(
            "/api/subsystems/",
            {"name": "Root L1", "project_id": self.ev_proj.id, "org_unit_id": self.fs_elec.id},
            format="json",
        )
        self.assertEqual(r1.status_code, 201)
        l1 = r1.json()["id"]

        r2 = self.client.post(
            "/api/subsystems/",
            {
                "name": "Child L2",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
                "parent_subsystem_id": l1,
            },
            format="json",
        )
        self.assertEqual(r2.status_code, 201)
        l2 = r2.json()["id"]

        r3 = self.client.post(
            "/api/subsystems/",
            {
                "name": "Grandchild L3",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
                "parent_subsystem_id": l2,
            },
            format="json",
        )
        self.assertEqual(r3.status_code, 201)
        l3 = r3.json()["id"]

        r4 = self.client.post(
            "/api/subsystems/",
            {
                "name": "Too Deep L4",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
                "parent_subsystem_id": l3,
            },
            format="json",
        )
        self.assertEqual(r4.status_code, 400)

        # Cycle check: cannot set L1's parent to L3
        cycle_resp = self.client.patch(
            f"/api/subsystems/{l1}/", {"parent_subsystem_id": l3}, format="json"
        )
        self.assertEqual(cycle_resp.status_code, 400)

        # Safe delete blocks deleting parent L2 while L3 exists
        del_blocked = self.client.delete(f"/api/subsystems/{l2}/")
        self.assertEqual(del_blocked.status_code, 400)
        self.assertIn("child subsystem", str(del_blocked.json()))

        # Safe delete blocks deleting L3 if a deliverable references it
        item = official_deliverable(self.ev_proj, Subsystem.objects.get(pk=l3).org_unit, "Blocking work", subsystem_id=l3)
        del_blocked = self.client.delete(f"/api/subsystems/{l3}/")
        self.assertEqual(del_blocked.status_code, 400)
        self.assertIn("deliverable", str(del_blocked.json()))

        item.delete()
        self.assertEqual(self.client.delete(f"/api/subsystems/{l3}/").status_code, 204)

    # ------------------------------------------------------------------
    # 3. Manual Status Change, Auto-Activation & Immutable History
    # ------------------------------------------------------------------

    def test_status_change_auto_activation_and_history(self):
        self.as_user(self.elec_head)
        parent_resp = self.client.post(
            "/api/subsystems/",
            {
                "name": "Planned Parent",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
                "status": "planned",
            },
            format="json",
        )
        parent_id = parent_resp.json()["id"]
        child_resp = self.client.post(
            "/api/subsystems/",
            {
                "name": "Planned Child",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
                "parent_subsystem_id": parent_id,
                "status": "planned",
            },
            format="json",
        )
        child_id = child_resp.json()["id"]
        first_step_id = child_resp.json()["step_progress"][0]["lifecycle_step_id"]

        # Completing step 1 auto-activates BOTH Planned Child and Planned Parent
        toggle = self.client.post(
            f"/api/subsystems/{child_id}/steps/{first_step_id}/toggle/",
            {"is_complete": True, "notes": "Research done"},
            format="json",
        )
        self.assertEqual(toggle.status_code, 200)
        self.assertEqual(toggle.json()["subsystem_status"], "active")
        self.assertEqual(Subsystem.objects.get(pk=parent_id).status, SubsystemStatus.ACTIVE)

        # Manual status transition to blocked records reason + history
        st_resp = self.client.post(
            f"/api/subsystems/{child_id}/status/",
            {"status": "blocked", "reason": "Waiting for HV relay quote"},
            format="json",
        )
        self.assertEqual(st_resp.status_code, 200)
        self.assertEqual(st_resp.json()["history_entry"]["from_status"], "active")
        self.assertEqual(st_resp.json()["history_entry"]["to_status"], "blocked")
        self.assertEqual(st_resp.json()["history_entry"]["reason"], "Waiting for HV relay quote")

        # Completing step 2 while BLOCKED must NOT silently overwrite 'blocked' to 'active'
        second_step_id = child_resp.json()["step_progress"][1]["lifecycle_step_id"]
        toggle2 = self.client.post(
            f"/api/subsystems/{child_id}/steps/{second_step_id}/toggle/",
            {"is_complete": True},
            format="json",
        )
        self.assertEqual(toggle2.status_code, 200)
        self.assertEqual(toggle2.json()["subsystem_status"], "blocked")

        # History endpoint lists all 3 events (init planned, auto active, manual blocked)
        hist = self.client.get(f"/api/subsystems/{child_id}/status-history/").json()
        self.assertEqual(len(hist), 3)
        self.assertEqual(hist[0]["to_status"], "blocked")
        self.assertEqual(hist[1]["source"], SubsystemStatusSource.LIFECYCLE_STEP)

    # ------------------------------------------------------------------
    # 4. Custom Lifecycles, Strict Sequential Toggle & Notifications
    # ------------------------------------------------------------------

    def test_custom_lifecycle_reordering_sequential_toggle_and_notifications(self):
        self.as_user(self.elec_head)
        sub_resp = self.client.post(
            "/api/subsystems/",
            {
                "name": "BMS Custom Flow",
                "project_id": self.ev_proj.id,
                "org_unit_id": self.fs_elec.id,
            },
            format="json",
        )
        sub_id = sub_resp.json()["id"]

        # Assign elec_eng so we can verify engineer permissions + VALIDATION_SIGNED notification
        assign_resp = self.client.post(
            f"/api/subsystems/{sub_id}/members/",
            {"member_id": self.elec_eng.id, "member_level": "main"},
            format="json",
        )
        self.assertEqual(assign_resp.status_code, 201)

        # Create a project-private custom step on ev-2027
        custom_resp = self.client.post(
            f"/api/subsystems/{sub_id}/steps/custom/",
            {"name": "HV Isolation Bench Test", "is_validation_step": True},
            format="json",
        )
        self.assertEqual(custom_resp.status_code, 201)
        custom_step_id = custom_resp.json()["step"]["id"]
        self.assertEqual(custom_resp.json()["step"]["project_id"], self.ev_proj.id)

        # Project-private custom step must NOT appear in global /api/lifecycle-steps/
        global_ids = [s["id"] for s in self.client.get("/api/lifecycle-steps/").json()]
        self.assertNotIn(custom_step_id, global_ids)

        # Reconfigure subsystem to 2 steps: global step 1 -> custom validation step
        step1 = LifecycleStep.objects.get(project__isnull=True, step_order=1)
        put_resp = self.client.put(
            f"/api/subsystems/{sub_id}/steps/",
            {
                "steps": [
                    {"lifecycle_step_id": step1.id, "step_order": 1},
                    {"lifecycle_step_id": custom_step_id, "step_order": 2},
                ]
            },
            format="json",
        )
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(len(put_resp.json()["step_progress"]), 2)

        # Cannot attach ev-2027's custom step to an ic-2027 subsystem
        ic_sub = Subsystem.objects.get(code="ic-elec-wiring-harness")
        cross_resp = self.client.put(
            f"/api/subsystems/{ic_sub.id}/steps/",
            {"steps": [{"lifecycle_step_id": custom_step_id, "step_order": 1}]},
            format="json",
        )
        self.assertEqual(cross_resp.status_code, 400)

        # Strict sequential enforcement: cannot toggle step 2 before step 1
        self.as_user(self.elec_head)
        skip_resp = self.client.post(
            f"/api/subsystems/{sub_id}/steps/{custom_step_id}/toggle/",
            {"is_complete": True},
            format="json",
        )
        self.assertEqual(skip_resp.status_code, 400)

        # Engineer completes step 1 -> triggers VALIDATION_REQUESTED to elec_head
        self.as_user(self.elec_eng)
        t1 = self.client.post(
            f"/api/subsystems/{sub_id}/steps/{step1.id}/toggle/",
            {"is_complete": True},
            format="json",
        )
        self.assertEqual(t1.status_code, 200)
        self.assertTrue(
            Notification.objects.filter(
                member=self.elec_head,
                kind=NotificationKind.VALIDATION_REQUESTED,
                related_entity_type="subsystem",
                related_entity_id=sub_id,
            ).exists()
        )

        # Engineer cannot validate step 2 (validation step -> 403)
        self.assertEqual(
            self.client.post(
                f"/api/subsystems/{sub_id}/steps/{custom_step_id}/toggle/",
                {"is_complete": True},
                format="json",
            ).status_code,
            403,
        )

        # Elec head validates step 2 -> triggers VALIDATION_SIGNED to elec_eng
        self.as_user(self.elec_head)
        t2 = self.client.post(
            f"/api/subsystems/{sub_id}/steps/{custom_step_id}/toggle/",
            {"is_complete": True},
            format="json",
        )
        self.assertEqual(t2.status_code, 200)
        self.assertEqual(t2.json()["validated_by_id"], self.elec_head.id)
        self.assertTrue(
            Notification.objects.filter(
                member=self.elec_eng,
                kind=NotificationKind.VALIDATION_SIGNED,
                related_entity_type="subsystem",
                related_entity_id=sub_id,
            ).exists()
        )

        # Strict reverse rollback: cannot untick step 1 while step 2 is completed
        self.assertEqual(
            self.client.post(
                f"/api/subsystems/{sub_id}/steps/{step1.id}/toggle/",
                {"is_complete": False},
                format="json",
            ).status_code,
            400,
        )

    # ------------------------------------------------------------------
    # 5. Blueprint Cloning
    # ------------------------------------------------------------------

    def test_blueprint_cloning_preserves_hierarchy_and_isolation(self):
        target_ev = Project.objects.create(
            code="ev-2028-test",
            name="EV 2028",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=self.fs_prog,
            org_unit=self.fs_team,
            status=ProjectStatus.PLANNED,
        )
        hv = Subsystem.objects.get(code="ev-hv-system")
        hv_children = list(hv.children.values_list("id", flat=True))
        source_ids = [hv.id] + hv_children

        # ROV admin cannot clone into FS target project (403)
        self.as_user(self.rov_admin)
        self.assertEqual(
            self.client.post(
                "/api/subsystems/clone-blueprint/",
                {
                    "source_project_id": self.ev_proj.id,
                    "target_project_id": target_ev.id,
                    "source_subsystem_ids": source_ids,
                },
                format="json",
            ).status_code,
            403,
        )

        # FS team admin clones HV tree with members
        self.as_user(self.fs_admin)
        clone_resp = self.client.post(
            "/api/subsystems/clone-blueprint/",
            {
                "source_project_id": self.ev_proj.id,
                "target_project_id": target_ev.id,
                "source_subsystem_ids": source_ids,
                "include_members": True,
                "code_prefix": "2028",
            },
            format="json",
        )
        self.assertEqual(clone_resp.status_code, 201)
        payload = clone_resp.json()
        self.assertEqual(payload["cloned_count"], 4)
        cloned_root = next(s for s in payload["subsystems"] if s["name"] == "HV System")
        self.assertEqual(cloned_root["status"], "planned")
        self.assertEqual(cloned_root["children_count"], 3)
        # Cloned EV subsystems inherited the 4-step EV lifecycle cleanly
        self.assertEqual(cloned_root["total_steps"], 12)  # rollup of 3 children * 4 steps

    # ------------------------------------------------------------------
    # 6. Member Assignments, Atomic Transition, History & PII Safety (SEC-08)
    # ------------------------------------------------------------------

    def test_member_assignment_transition_history_and_pii_safety(self):
        sub_a = Subsystem.objects.get(code="ic-elec-wiring-harness")
        sub_b = Subsystem.objects.get(code="ic-elec-embedded-systems")

        self.as_user(self.elec_head)
        # Department mismatch rejected (power_eng is in fs-powertrain, not fs-electronics)
        bad_assign = self.client.post(
            f"/api/subsystems/{sub_a.id}/members/",
            {"member_id": self.power_eng.id, "member_level": "main"},
            format="json",
        )
        self.assertEqual(bad_assign.status_code, 400)

        # Valid assignment creates assignment, syncs home Membership.subsystem, and stays PII-safe
        ok_assign = self.client.post(
            f"/api/subsystems/{sub_a.id}/members/",
            {"member_id": self.elec_eng.id, "member_level": "junior", "note": "Initial harness work"},
            format="json",
        )
        self.assertEqual(ok_assign.status_code, 201)
        ms_data = ok_assign.json()
        self.assertNotIn("member_email", ms_data)
        self.assertEqual(
            Membership.objects.get(member=self.elec_eng, org_unit=self.fs_elec, end_date__isnull=True).subsystem_id,
            sub_a.id,
        )

        # Duplicate active assignment rejected
        self.assertEqual(
            self.client.post(
                f"/api/subsystems/{sub_a.id}/members/",
                {"member_id": self.elec_eng.id, "member_level": "main"},
                format="json",
            ).status_code,
            400,
        )

        # Atomic transition from sub_a -> sub_b
        trans_resp = self.client.post(
            f"/api/subsystems/assignments/{ms_data['id']}/transition/",
            {"to_subsystem_id": sub_b.id, "member_level": "main", "note": "Moved to ECU"},
            format="json",
        )
        self.assertEqual(trans_resp.status_code, 200)
        ended = trans_resp.json()["ended_assignment"]
        opened = trans_resp.json()["new_assignment"]
        self.assertFalse(ended["is_active"])
        self.assertTrue(opened["is_active"])
        self.assertEqual(opened["subsystem_id"], sub_b.id)
        self.assertEqual(opened["member_level"], "main")

        # Member history returns both active and ended records, PII-safe (no email)
        self.as_user(self.elec_eng)
        hist_resp = self.client.get(f"/api/subsystems/members/{self.elec_eng.id}/history/")
        self.assertEqual(hist_resp.status_code, 200)
        hdata = hist_resp.json()
        self.assertNotIn("member_email", hdata)
        self.assertEqual(hdata["active_count"], 1)
        self.assertEqual(len(hdata["history"]), 2)

        # My-subsystems returns sub_b for elec_eng
        mine_resp = self.client.get("/api/subsystems/my-subsystems/")
        self.assertEqual(mine_resp.status_code, 200)
        self.assertEqual([s["id"] for s in mine_resp.json()], [sub_b.id])

    # ------------------------------------------------------------------
    # 7. Project Subsystems Rollup & Tree Endpoint
    # ------------------------------------------------------------------

    def test_project_subsystems_program_rollup_and_tree(self):
        self.as_user(self.elec_eng)
        # Program fs-2027 automatically rolls up ic-2027 (15) + ev-2027 (9) = 24 subsystems
        flat_resp = self.client.get(f"/api/projects/{self.fs_prog.id}/subsystems/")
        self.assertEqual(flat_resp.status_code, 200)
        self.assertEqual(len(flat_resp.json()["subsystems"]), 24)

        tree_resp = self.client.get(f"/api/projects/{self.ev_proj.id}/subsystems/?view=tree")
        self.assertEqual(tree_resp.status_code, 200)
        roots = tree_resp.json()["subsystems"]
        # 3 roots on EV: EV Powertrain, HV System (3 children), LV System (3 children)
        self.assertEqual(len(roots), 3)
        hv_node = next(n for n in roots if n["code"] == "ev-hv-system")
        self.assertEqual(len(hv_node["children"]), 3)
