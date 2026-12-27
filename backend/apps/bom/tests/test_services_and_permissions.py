from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase

from apps.bom.models import (
    BomRateCatalogItem,
    BomStatus,
    BomTemplate,
    BomUnit,
    CostItemType,
    MakeOrBuy,
)
from apps.bom.permissions import (
    is_bom_approver,
    is_bom_contributor_or_manager,
    is_bom_dept_editor_or_manager,
    is_bom_manager,
)
from apps.bom.services.bom_service import BomService
from apps.bom.services.exceptions import BomValidationError
from apps.bom.services.workflow_service import BomWorkflowService
from apps.members.models import Member, MemberRoleType, Membership, OrgUnit, OrgUnitType, Role, RoleScope
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.subsystems.models import MemberLevel, MemberSubsystem, Subsystem
from apps.task_management.models import ProjectDepartment


class BomServiceAndPermissionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bom_templates")
        cls.fs_tpl = BomTemplate.objects.get(code="fs_cost_bom_v1")
        cls.generic_tpl = BomTemplate.objects.get(code="generic_bom_v1")

        # Org hierarchy: Root -> Board + Project Dept -> fs-team (-> fs-powertrain, fs-suspension) & rov-team (-> rov-mech)
        cls.root = OrgUnit.objects.create(code="enp-root", name="Enp Racing Team", type=OrgUnitType.ROOT)
        cls.board = OrgUnit.objects.create(
            code="board", name="Board of Directors", type=OrgUnitType.GOVERNING_BODY, parent=cls.root
        )
        cls.dept_proj = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT, parent=cls.root
        )
        cls.fs_team = OrgUnit.objects.create(
            code="fs-team", name="Formula Student Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        cls.fs_powertrain = OrgUnit.objects.create(
            code="fs-powertrain", name="Powertrain", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.fs_team
        )
        cls.fs_suspension = OrgUnit.objects.create(
            code="fs-suspension", name="Suspension", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.fs_team
        )
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team", name="ROV Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        cls.rov_mech = OrgUnit.objects.create(
            code="rov-mech", name="ROV Mechanics", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.rov_team
        )

        # Roles
        cls.r_club_admin = Role.objects.create(
            code="president", name="President", role_type=MemberRoleType.ADMIN, scope=RoleScope.CLUB
        )
        cls.r_fs_admin = Role.objects.create(
            code="team-lead", name="Team Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        cls.r_rov_admin = Role.objects.create(
            code="rov-lead", name="ROV Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        cls.r_fs_head = Role.objects.create(
            code="fs-dept-head", name="FS Dept Head", role_type=MemberRoleType.HEAD_OF_DEPARTMENT, scope=RoleScope.TECHNICAL
        )
        cls.r_member = Role.objects.create(
            code="fs-eng", name="FS Engineer", role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL
        )

        # Members
        cls.club_admin = Member.objects.create_user(email="pres@enp.dz", first_name="Club", last_name="Admin")
        cls.fs_admin = Member.objects.create_user(email="fslead@enp.dz", first_name="FS", last_name="Lead")
        cls.rov_admin = Member.objects.create_user(email="rovlead@enp.dz", first_name="ROV", last_name="Lead")
        cls.pt_head = Member.objects.create_user(email="pthead@enp.dz", first_name="PT", last_name="Head")
        cls.ic_pm = Member.objects.create_user(email="icpm@enp.dz", first_name="IC", last_name="PM")
        cls.eng_assigned = Member.objects.create_user(email="eng1@enp.dz", first_name="Eng", last_name="One")
        cls.eng_other = Member.objects.create_user(email="eng2@enp.dz", first_name="Eng", last_name="Two")

        Membership.objects.create(member=cls.club_admin, org_unit=cls.board, role=cls.r_club_admin, is_primary=True)
        Membership.objects.create(member=cls.fs_admin, org_unit=cls.fs_team, role=cls.r_fs_admin, is_primary=True)
        Membership.objects.create(member=cls.rov_admin, org_unit=cls.rov_team, role=cls.r_rov_admin, is_primary=True)
        Membership.objects.create(member=cls.pt_head, org_unit=cls.fs_powertrain, role=cls.r_fs_head, is_primary=True)
        Membership.objects.create(member=cls.eng_assigned, org_unit=cls.fs_powertrain, role=cls.r_member, is_primary=True)
        Membership.objects.create(member=cls.eng_other, org_unit=cls.fs_suspension, role=cls.r_member, is_primary=True)

        # Projects
        cls.ic_project = Project.objects.create(
            code="ic-2027",
            name="IC 2027 Car",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.ic_pm,
        )
        cls.rov_project = Project.objects.create(
            code="rov-2027",
            name="MATE ROV 2027",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.rov_team,
            status=ProjectStatus.ACTIVE,
        )
        ProjectDepartment.objects.create(project=cls.ic_project, org_unit=cls.fs_powertrain)
        ProjectDepartment.objects.create(project=cls.ic_project, org_unit=cls.fs_suspension)
        ProjectDepartment.objects.create(project=cls.rov_project, org_unit=cls.rov_mech)

        # Subsystems
        cls.sub_fuel = Subsystem.objects.create(
            code="ic-fuel-system", name="Fuel System", project=cls.ic_project, org_unit=cls.fs_powertrain
        )
        cls.sub_rov_frame = Subsystem.objects.create(
            code="rov-frame", name="ROV Frame", project=cls.rov_project, org_unit=cls.rov_mech
        )
        MemberSubsystem.objects.create(
            subsystem=cls.sub_fuel, member=cls.eng_assigned, member_level=MemberLevel.MAIN
        )

    def test_template_creation_and_exact_fsuk_math(self):
        bom = BomService.create_bom(
            project=self.ic_project,
            template=self.fs_tpl,
            title="Formula Student IC 2027 BOM",
            created_by=self.fs_admin,
            metadata={"car_number": "19"},
        )
        self.assertEqual(bom.sections.count(), 9)
        self.assertEqual(bom.metadata["cover_backdrop_mode"], "readable_card")
        self.assertEqual(bom.metadata["team_name"], "Enp Racing Team")

        # Reproduce Brake Lines = 337.00 from BillOfMaterials-r1.pdf
        br = bom.sections.get(code="BR")
        asm_lines = BomService.create_assembly(section=br, code="0004", name="Brake Lines")
        BomService.create_line(
            assembly=asm_lines,
            name="AN3 Braided Hose",
            make_or_buy=MakeOrBuy.BOUGHT,
            quantity=Decimal("1"),
            unit_cost=Decimal("250.00"),
            actor=self.fs_admin,
        )
        BomService.create_line(
            assembly=asm_lines,
            name="AN3 Fittings Kit",
            make_or_buy=MakeOrBuy.BOUGHT,
            quantity=Decimal("1"),
            unit_cost=Decimal("87.00"),
            actor=self.fs_admin,
        )
        asm_lines.refresh_from_db()
        self.assertEqual(asm_lines.total_cost, Decimal("337.000000"))

        # Reproduce Made ('m') part with Qty > 1 rule (approved FSUK per-unit breakdown)
        en = bom.sections.get(code="EN")
        asm_fuel = BomService.create_assembly(
            section=en,
            code="0033",
            name="Fuel Tank - not the HV Battery",
            owner_org_unit=self.fs_powertrain,
            subsystem=self.sub_fuel,
        )
        made_tank = BomService.create_line(
            assembly=asm_fuel,
            name="Fuel Tank",
            make_or_buy=MakeOrBuy.MADE,
            quantity=Decimal("1"),
            actor=self.fs_admin,
        )
        self.assertEqual(made_tank.line_code, "EN-0033-001")
        self.assertIsNone(made_tank.unit_cost)

        # Add Material + Process sub-rows
        BomService.create_cost_item(
            bom_line=made_tank,
            item_type=CostItemType.MATERIAL,
            name="Aluminium Sheet",
            quantity=Decimal("4.0000"),
            unit=BomUnit.KG,
            unit_cost=Decimal("12.000000"),
            unit_carbon_kg=Decimal("8.240000"),
        )
        BomService.create_cost_item(
            bom_line=made_tank,
            item_type=CostItemType.PROCESS,
            name="TIG Welding",
            quantity=Decimal("1.5013"),
            unit=BomUnit.H,
            unit_cost=Decimal("15.580000"),
            unit_carbon_kg=Decimal("2.301730"),
        )
        made_tank.refresh_from_db()
        # 4*12 = 48.000000; 1.5013*15.58 = 23.390254 -> unit_cost = 71.390254
        self.assertEqual(made_tank.unit_cost, Decimal("71.390254"))
        self.assertEqual(made_tank.extended_cost, Decimal("71.390254"))

        # Now test Made part with Qty = 2 (per-unit breakdown multiplied by parent Qty!)
        made_hub = BomService.create_line(
            assembly=asm_fuel,
            name="Dual Bracket",
            make_or_buy=MakeOrBuy.MADE,
            quantity=Decimal("2"),
            actor=self.fs_admin,
        )
        BomService.create_cost_item(
            bom_line=made_hub,
            item_type=CostItemType.MATERIAL,
            name="Steel Billet",
            quantity=Decimal("2.0000"),
            unit=BomUnit.KG,
            unit_cost=Decimal("5.000000"),
            unit_carbon_kg=Decimal("2.000000"),
        )
        BomService.create_cost_item(
            bom_line=made_hub,
            item_type=CostItemType.PROCESS,
            name="CNC Machining",
            quantity=Decimal("0.5000"),
            unit=BomUnit.H,
            unit_cost=Decimal("10.000000"),
            unit_carbon_kg=Decimal("4.000000"),
        )
        made_hub.refresh_from_db()
        # Per-unit cost = (2*5) + (0.5*10) = 15.00; Qty = 2 -> Extended = 30.00
        # Per-unit carbon = (2*2) + (0.5*4) = 6.00; Qty = 2 -> Extended = 12.00
        self.assertEqual(made_hub.unit_cost, Decimal("15.000000"))
        self.assertEqual(made_hub.extended_cost, Decimal("30.000000"))
        self.assertEqual(made_hub.unit_carbon_kg, Decimal("6.000000"))
        self.assertEqual(made_hub.extended_carbon_kg, Decimal("12.000000"))

        bom.refresh_from_db()
        self.assertEqual(bom.total_cost, Decimal("337.000000") + Decimal("71.390254") + Decimal("30.000000"))

    def test_make_buy_constraints_and_rate_catalog_autofill(self):
        bom = BomService.create_bom(
            project=self.ic_project,
            template=self.fs_tpl,
            title="Constraint Check BOM",
            created_by=self.fs_admin,
        )
        en = bom.sections.get(code="EN")
        asm = BomService.create_assembly(section=en, code="0031", name="Engine")

        # Made part rejects manual unit_cost
        with self.assertRaises(BomValidationError):
            BomService.create_line(
                assembly=asm,
                name="Bad Made",
                make_or_buy=MakeOrBuy.MADE,
                unit_cost=Decimal("10.00"),
            )

        # Bought part rejects P/M/F/T children
        bought = BomService.create_line(
            assembly=asm, name="Spark Plug", make_or_buy=MakeOrBuy.BOUGHT, unit_cost=Decimal("12.00")
        )
        with self.assertRaises(BomValidationError):
            BomService.create_cost_item(
                bom_line=bought, item_type=CostItemType.PROCESS, name="Weld", quantity=Decimal("1")
            )

        # Rate catalog auto-fill works and snapshots values
        rate = BomRateCatalogItem.objects.get(code="proc-tig-welding")
        made = BomService.create_line(assembly=asm, name="Exhaust Pipe", make_or_buy=MakeOrBuy.MADE)
        ci = BomService.create_cost_item(bom_line=made, quantity=Decimal("2.0"), rate_catalog_item=rate)
        self.assertEqual(ci.item_type, CostItemType.PROCESS)
        self.assertEqual(ci.name, "TIG Welding")
        self.assertEqual(ci.unit_cost, Decimal("15.580000"))
        self.assertEqual(ci.extended_cost, Decimal("31.160000"))

        # Switching Made -> Bought blocked while cost_items exist
        with self.assertRaises(BomValidationError):
            BomService.update_line(made, make_or_buy=MakeOrBuy.BOUGHT)

        # Cross-project subsystem link rejected
        with self.assertRaises(BomValidationError):
            BomService.create_assembly(section=en, name="Invalid ROV Link", subsystem=self.sub_rov_frame)

    def test_workflow_revisions_immutability_and_ranking_safe_notifications(self):
        bom = BomService.create_bom(
            project=self.ic_project,
            template=self.fs_tpl,
            title="IC 2027 Official BOM",
            created_by=self.ic_pm,
            metadata={"car_number": "19"},
        )
        br = bom.sections.get(code="BR")
        asm = BomService.create_assembly(section=br, code="0001", name="Balance Bar")
        BomService.create_line(
            assembly=asm, name="Tilton Bar", make_or_buy=MakeOrBuy.BOUGHT, unit_cost=Decimal("120.00")
        )

        # Submit draft -> in_review
        bom = BomWorkflowService.submit(bom, actor=self.ic_pm, comment="Ready for review")
        self.assertEqual(bom.status, BomStatus.IN_REVIEW)

        # Mutations blocked while in_review
        with self.assertRaises(BomValidationError):
            BomService.create_line(assembly=asm, name="Blocked Edit", make_or_buy=MakeOrBuy.BOUGHT)

        # Request changes requires mandatory comment
        with self.assertRaises(BomValidationError):
            BomWorkflowService.request_changes(bom, actor=self.fs_admin, comment="   ")

        bom = BomWorkflowService.request_changes(bom, actor=self.fs_admin, comment="Add brake pads")
        self.assertEqual(bom.status, BomStatus.DRAFT)

        # Resubmit & approve r1
        bom = BomWorkflowService.submit(bom, actor=self.ic_pm)
        bom = BomWorkflowService.approve(bom, actor=self.fs_admin, comment="Approved r1")
        self.assertEqual(bom.status, BomStatus.APPROVED)

        # Approved r1 is immutable
        with self.assertRaises(BomValidationError):
            BomService.update_bom_header(bom, title="Tampered")

        # Create revision r2 from r1
        r2 = BomWorkflowService.create_revision(bom, actor=self.ic_pm)
        self.assertEqual(r2.revision_number, 2)
        self.assertEqual(r2.status, BomStatus.DRAFT)
        self.assertEqual(r2.previous_revision_id, bom.id)
        self.assertEqual(r2.total_cost, Decimal("120.000000"))

        # Approving r2 supersedes r1
        r2 = BomWorkflowService.submit(r2, actor=self.ic_pm)
        r2 = BomWorkflowService.approve(r2, actor=self.fs_admin)
        bom.refresh_from_db()
        self.assertEqual(r2.status, BomStatus.APPROVED)
        self.assertEqual(bom.status, BomStatus.SUPERSEDED)
        # Immutable approval audit logs record every transition (email/in-app notification kinds land in Phase 6)
        self.assertGreaterEqual(bom.approval_logs.count(), 4)
        self.assertGreaterEqual(r2.approval_logs.count(), 3)

    def test_subtree_scoped_permissions_and_cross_team_isolation(self):
        # FS Lead manages IC BOM, NOT ROV BOM
        self.assertTrue(is_bom_manager(self.fs_admin, self.ic_project))
        self.assertFalse(is_bom_manager(self.fs_admin, self.rov_project))
        self.assertTrue(is_bom_approver(self.fs_admin, self.ic_project))
        self.assertFalse(is_bom_approver(self.fs_admin, self.rov_project))

        # ROV Lead manages ROV BOM, NOT IC BOM
        self.assertTrue(is_bom_manager(self.rov_admin, self.rov_project))
        self.assertFalse(is_bom_manager(self.rov_admin, self.ic_project))

        # Club Board Admin manages both
        self.assertTrue(is_bom_manager(self.club_admin, self.ic_project))
        self.assertTrue(is_bom_manager(self.club_admin, self.rov_project))

        # IC Project Manager manages IC BOM, NOT ROV BOM
        self.assertTrue(is_bom_manager(self.ic_pm, self.ic_project))
        self.assertFalse(is_bom_manager(self.ic_pm, self.rov_project))

        # FS Powertrain Head can edit Powertrain assemblies on IC, NOT Suspension or ROV
        self.assertFalse(is_bom_manager(self.pt_head, self.ic_project))
        self.assertTrue(is_bom_dept_editor_or_manager(self.pt_head, self.ic_project, self.fs_powertrain.id))
        self.assertFalse(is_bom_dept_editor_or_manager(self.pt_head, self.ic_project, self.fs_suspension.id))
        self.assertFalse(is_bom_dept_editor_or_manager(self.pt_head, self.rov_project, self.rov_mech.id))

        # Assigned subsystem engineer can edit Fuel System lines on IC, NOT other subsystems or ROV
        self.assertTrue(
            is_bom_contributor_or_manager(self.eng_assigned, self.ic_project, self.fs_powertrain.id, self.sub_fuel.id)
        )
        self.assertFalse(
            is_bom_contributor_or_manager(self.eng_other, self.ic_project, self.fs_powertrain.id, self.sub_fuel.id)
        )
        self.assertFalse(is_bom_manager(self.eng_assigned, self.ic_project))
