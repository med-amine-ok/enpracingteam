from decimal import Decimal

from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext, override_settings
from rest_framework.test import APITestCase

from apps.bom.models import BomTemplate, CostItemType, MakeOrBuy
from apps.bom.services.bom_service import BomService
from apps.inventory.models import StockItem
from apps.members.models import (
    Member,
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
)
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.purchasing.models import Part, PartCategory
from apps.subsystems.models import MemberLevel, MemberSubsystem, Subsystem
from apps.task_management.models import ProjectDepartment


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class BomApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bom_templates")
        cls.fs_tpl = BomTemplate.objects.get(code="fs_cost_bom_v1")
        cls.generic_tpl = BomTemplate.objects.get(code="generic_bom_v1")

        cls.root = OrgUnit.objects.create(code="enp-root", name="Enp Racing Team", type=OrgUnitType.ROOT)
        cls.dept_proj = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT, parent=cls.root
        )
        cls.fs_team = OrgUnit.objects.create(
            code="fs-team", name="Formula Student Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        cls.fs_pt = OrgUnit.objects.create(
            code="fs-powertrain", name="Powertrain", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.fs_team
        )
        cls.fs_susp = OrgUnit.objects.create(
            code="fs-suspension", name="Suspension", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.fs_team
        )
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team", name="ROV Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        cls.rov_mech = OrgUnit.objects.create(
            code="rov-mech", name="ROV Mech", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.rov_team
        )

        r_fs_admin = Role.objects.create(
            code="team-lead", name="Team Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        r_rov_admin = Role.objects.create(
            code="rov-lead", name="ROV Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        r_head = Role.objects.create(
            code="fs-head", name="FS Head", role_type=MemberRoleType.HEAD_OF_DEPARTMENT, scope=RoleScope.TECHNICAL
        )
        r_mem = Role.objects.create(
            code="fs-member", name="FS Member", role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL
        )

        cls.fs_admin = Member.objects.create_user(email="fsadmin@enp.dz", first_name="FS", last_name="Admin")
        cls.rov_admin = Member.objects.create_user(email="rovadmin@enp.dz", first_name="ROV", last_name="Admin")
        cls.pt_head = Member.objects.create_user(email="pthead@enp.dz", first_name="PT", last_name="Head")
        cls.sub_eng = Member.objects.create_user(email="subeng@enp.dz", first_name="Sub", last_name="Eng")
        cls.plain_member = Member.objects.create_user(email="plain@enp.dz", first_name="Plain", last_name="Member")

        Membership.objects.create(member=cls.fs_admin, org_unit=cls.fs_team, role=r_fs_admin, is_primary=True)
        Membership.objects.create(member=cls.rov_admin, org_unit=cls.rov_team, role=r_rov_admin, is_primary=True)
        Membership.objects.create(member=cls.pt_head, org_unit=cls.fs_pt, role=r_head, is_primary=True)
        Membership.objects.create(member=cls.sub_eng, org_unit=cls.fs_pt, role=r_mem, is_primary=True)
        Membership.objects.create(member=cls.plain_member, org_unit=cls.fs_susp, role=r_mem, is_primary=True)

        cls.ic_project = Project.objects.create(
            code="ic-2027",
            name="IC 2027 Vehicle",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.fs_team,
            status=ProjectStatus.ACTIVE,
        )
        cls.rov_project = Project.objects.create(
            code="rov-2027",
            name="ROV 2027",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.rov_team,
            status=ProjectStatus.ACTIVE,
        )
        ProjectDepartment.objects.create(project=cls.ic_project, org_unit=cls.fs_pt)
        ProjectDepartment.objects.create(project=cls.ic_project, org_unit=cls.fs_susp)
        ProjectDepartment.objects.create(project=cls.rov_project, org_unit=cls.rov_mech)

        cls.sub_intake = Subsystem.objects.create(
            code="ic-intake", name="Intake", project=cls.ic_project, org_unit=cls.fs_pt
        )
        MemberSubsystem.objects.create(
            subsystem=cls.sub_intake, member=cls.sub_eng, member_level=MemberLevel.MAIN
        )

        cls.part_caliper = Part.objects.create(
            category=PartCategory.BRAKES, name="Wilwood GP200 Caliper", reference="WIL-GP200"
        )
        StockItem.objects.create(part=cls.part_caliper, quantity_available=1, unit="pcs", location="Shelf A")

    def test_full_bom_crud_workflow_and_rbac_isolation(self):
        # 1. Templates & Rate catalog readable by any authenticated member
        self.client.force_authenticate(user=self.plain_member)
        r_tpl = self.client.get("/api/bom/templates/")
        self.assertEqual(r_tpl.status_code, 200)
        self.assertEqual(len(r_tpl.data), 2)

        r_rates = self.client.get("/api/bom/rate-catalog/?item_type=P")
        self.assertEqual(r_rates.status_code, 200)
        self.assertGreaterEqual(len(r_rates.data), 5)

        # Plain member & ROV admin CANNOT create BOM on IC project (403)
        r_forbid_plain = self.client.post(
            "/api/bom/",
            {"project_id": self.ic_project.id, "template_code": "fs_cost_bom_v1", "title": "Unauthorized"},
            format="json",
        )
        self.assertEqual(r_forbid_plain.status_code, 403)

        self.client.force_authenticate(user=self.rov_admin)
        r_forbid_rov = self.client.post(
            "/api/bom/",
            {"project_id": self.ic_project.id, "template_code": "fs_cost_bom_v1", "title": "Cross Team"},
            format="json",
        )
        self.assertEqual(r_forbid_rov.status_code, 403)

        # 2. FS Admin creates IC BOM -> auto-populates 9 FSUK sections
        self.client.force_authenticate(user=self.fs_admin)
        r_create = self.client.post(
            "/api/bom/",
            {
                "project_id": self.ic_project.id,
                "template_code": "fs_cost_bom_v1",
                "title": "IC 2027 BOM",
                "metadata": {"car_number": "19"},
            },
            format="json",
        )
        self.assertEqual(r_create.status_code, 201)
        bom_id = r_create.data["id"]
        self.assertEqual(len(r_create.data["sections"]), 9)
        en_section_id = next(s["id"] for s in r_create.data["sections"] if s["code"] == "EN")
        br_section_id = next(s["id"] for s in r_create.data["sections"] if s["code"] == "BR")

        # 3. Powertrain Head creates an assembly owned by fs-powertrain & linked to sub_intake
        self.client.force_authenticate(user=self.pt_head)
        r_asm = self.client.post(
            f"/api/bom/sections/{en_section_id}/assemblies/",
            {
                "code": "0034",
                "name": "Intake Manifold",
                "owner_org_unit_id": self.fs_pt.id,
                "subsystem_id": self.sub_intake.id,
            },
            format="json",
        )
        self.assertEqual(r_asm.status_code, 201)
        asm_id = r_asm.data["id"]

        # Powertrain Head CANNOT create an assembly assigned to Suspension (403)
        r_asm_forbid = self.client.post(
            f"/api/bom/sections/{br_section_id}/assemblies/",
            {"name": "Sneaky Susp", "owner_org_unit_id": self.fs_susp.id},
            format="json",
        )
        self.assertEqual(r_asm_forbid.status_code, 403)

        # 4. Assigned Subsystem Engineer adds a Made ('m') part + P/M/F/T cost item on own subsystem
        self.client.force_authenticate(user=self.sub_eng)
        r_line = self.client.post(
            f"/api/bom/assemblies/{asm_id}/lines/",
            {"name": "Plenum Chamber", "make_or_buy": "m", "quantity": "2.0000", "unit": "pcs"},
            format="json",
        )
        self.assertEqual(r_line.status_code, 201)
        line_id = r_line.data["id"]
        self.assertEqual(r_line.data["line_code"], "EN-0034-001")

        # Manual unit_cost on Made part rejected with 400
        r_bad_cost = self.client.patch(
            f"/api/bom/lines/{line_id}/",
            {"unit_cost": "15.00"},
            format="json",
        )
        self.assertEqual(r_bad_cost.status_code, 400)

        # Add Material cost item using rate catalog
        r_ci = self.client.post(
            f"/api/bom/lines/{line_id}/cost-items/",
            {"item_type": "M", "name": "ABS", "quantity": "1.5000", "unit": "kg", "unit_cost": "20.00"},
            format="json",
        )
        self.assertEqual(r_ci.status_code, 201)
        self.assertEqual(r_ci.data["extended_cost"], "30.000000")

        # Plain member (unassigned) CANNOT edit that line (403)
        self.client.force_authenticate(user=self.plain_member)
        r_forbid_edit = self.client.patch(
            f"/api/bom/lines/{line_id}/", {"name": "Hacked"}, format="json"
        )
        self.assertEqual(r_forbid_edit.status_code, 403)

        # 5. Bulk line creation & stock availability check (?include_stock=true)
        self.client.force_authenticate(user=self.fs_admin)
        r_br_asm = self.client.post(
            f"/api/bom/sections/{br_section_id}/assemblies/",
            {"code": "0007", "name": "Calipers"},
            format="json",
        )
        self.assertEqual(r_br_asm.status_code, 201)
        br_asm_id = r_br_asm.data["id"]

        r_bulk = self.client.post(
            f"/api/bom/assemblies/{br_asm_id}/lines/",
            {
                "items": [
                    {
                        "name": "Wilwood GP200 Caliper",
                        "make_or_buy": "b",
                        "quantity": "4",
                        "unit_cost": "110.00",
                        "catalog_part_id": self.part_caliper.id,
                    },
                    {
                        "name": "Brake Bleed Nipple",
                        "make_or_buy": "b",
                        "quantity": "4",
                        "unit_cost": None,
                    },
                ]
            },
            format="json",
        )
        self.assertEqual(r_bulk.status_code, 201)
        self.assertEqual(len(r_bulk.data["items"]), 2)

        # Check completeness audit flags the 1 unpriced bought part
        r_comp = self.client.get(f"/api/bom/{bom_id}/completeness/")
        self.assertEqual(r_comp.status_code, 200)
        self.assertEqual(r_comp.data["total_lines"], 3)
        self.assertEqual(len(r_comp.data["unpriced_bought_line_ids"]), 1)
        self.assertFalse(r_comp.data["is_ready_for_submission"])

        # Check detail with ?include_stock=true shows stock_available_qty=1, shortage_qty=3.0000
        r_detail = self.client.get(f"/api/bom/{bom_id}/?include_stock=true")
        self.assertEqual(r_detail.status_code, 200)
        # Grand total: Made Plenum (Qty 2 * 30 = 60) + Caliper (4 * 110 = 440) = 500.000000
        self.assertEqual(r_detail.data["total_cost"], "500.000000")
        br_sec = next(s for s in r_detail.data["sections"] if s["code"] == "BR")
        cal_line = br_sec["assemblies"][0]["lines"][0]
        self.assertEqual(cal_line["stock_available_qty"], 1)
        self.assertEqual(Decimal(cal_line["shortage_qty"]), Decimal("3"))

        # 6. Workflow: submit -> approve (SEC-M05 SoD: non-superuser submitter cannot self-approve) -> create revision r2
        r_sub = self.client.post(f"/api/bom/{bom_id}/submit/", {"comment": "Submit r1"}, format="json")
        self.assertEqual(r_sub.status_code, 200)
        self.assertEqual(r_sub.data["status"], "in_review")

        # Submitter cannot self-approve (SoD)
        self.assertEqual(
            self.client.post(f"/api/bom/{bom_id}/approve/", {"comment": "Self"}, format="json").status_code,
            400,
        )
        # Second approver (e.g. system admin) approves
        approver = Member.objects.create_superuser(email="bomapprover@enp.dz", first_name="Sys", last_name="Approver")
        self.client.force_authenticate(user=approver)
        r_app = self.client.post(f"/api/bom/{bom_id}/approve/", {"comment": "LGTM"}, format="json")
        self.assertEqual(r_app.status_code, 200)
        self.assertEqual(r_app.data["status"], "approved")
        self.client.force_authenticate(user=self.fs_admin)

        # Cannot delete approved BOM (400)
        r_del = self.client.delete(f"/api/bom/{bom_id}/")
        self.assertEqual(r_del.status_code, 400)

        # Create r2 from approved r1
        r_rev = self.client.post(f"/api/bom/{bom_id}/create-revision/", {}, format="json")
        self.assertEqual(r_rev.status_code, 201)
        self.assertEqual(r_rev.data["revision_number"], 2)
        self.assertEqual(r_rev.data["status"], "draft")
        self.assertEqual(r_rev.data["total_cost"], "500.000000")

    def test_bom_detail_query_count_budget_constant_with_many_rows(self):
        bom = BomService.create_bom(
            project=self.ic_project,
            template=self.fs_tpl,
            title="Large Query Budget BOM",
            created_by=self.fs_admin,
        )
        en = bom.sections.get(code="EN")
        for a_idx in range(3):
            asm = BomService.create_assembly(
                section=en, code=f"010{a_idx}", name=f"Assembly {a_idx}", owner_org_unit=self.fs_pt
            )
            for l_idx in range(10):
                line = BomService.create_line(
                    assembly=asm,
                    name=f"Made Part {a_idx}-{l_idx}",
                    make_or_buy=MakeOrBuy.MADE,
                    quantity=Decimal("1"),
                    catalog_part=self.part_caliper if l_idx == 0 else None,
                    cascade_up=False,
                )
                BomService.create_cost_item(
                    bom_line=line,
                    item_type=CostItemType.MATERIAL,
                    name="Aluminium",
                    quantity=Decimal("1"),
                    unit_cost=Decimal("10.00"),
                )

        self.client.force_authenticate(user=self.fs_admin)
        with CaptureQueriesContext(connection) as ctx:
            resp = self.client.get(f"/api/bom/{bom.id}/")
        self.assertEqual(resp.status_code, 200)
        # 6 prefetch queries for 30 lines + 30 cost items (strictly <= 7!)
        self.assertLessEqual(len(ctx), 7, f"Expected <= 7 SQL queries, got {len(ctx)}")

        with CaptureQueriesContext(connection) as ctx_stock:
            resp_stock = self.client.get(f"/api/bom/{bom.id}/?include_stock=true")
        self.assertEqual(resp_stock.status_code, 200)
        self.assertLessEqual(len(ctx_stock), 8, f"Expected <= 8 SQL queries with stock, got {len(ctx_stock)}")

    def test_large_dzd_precision_and_private_image_streaming(self):
        import io
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmpdir, override_settings(MEDIA_ROOT=tmpdir):
            bom = BomService.create_bom(
                project=self.ic_project,
                template=self.fs_tpl,
                title="DZD Precision & Media BOM",
                created_by=self.fs_admin,
                currency="DZD",
            )
            br = bom.sections.get(code="BR")
            asm = BomService.create_assembly(section=br, code="0001", name="HV Pack")
            self.client.force_authenticate(user=self.fs_admin)

            # High-value DZD unit price (10 integer digits + 6 decimal places = max_digits=16)
            r_line = self.client.post(
                f"/api/bom/assemblies/{asm.id}/lines/",
                {
                    "name": "Battery Cells Batch",
                    "make_or_buy": "b",
                    "quantity": "1.0000",
                    "unit_cost": "1234567890.123456",
                },
                format="json",
            )
            self.assertEqual(r_line.status_code, 201)
            self.assertEqual(r_line.data["unit_cost"], "1234567890.123456")

            made = self.client.post(
                f"/api/bom/assemblies/{asm.id}/lines/",
                {"name": "Custom Enclosure", "make_or_buy": "m", "quantity": "1.0000"},
                format="json",
            )
            self.assertEqual(made.status_code, 201)
            r_ci = self.client.post(
                f"/api/bom/lines/{made.data['id']}/cost-items/",
                {
                    "item_type": "M",
                    "name": "Carbon Prepreg Sheet",
                    "quantity": "1.0000",
                    "unit_cost": "250000000.500000",
                },
                format="json",
            )
            self.assertEqual(r_ci.status_code, 201)
            self.assertEqual(r_ci.data["unit_cost"], "250000000.500000")

            # Fake non-image upload rejected (400)
            bad_file = SimpleUploadedFile("fake.png", b"not-an-image", content_type="image/png")
            r_bad = self.client.patch(
                f"/api/bom/{bom.id}/", {"cover_image": bad_file}, format="multipart"
            )
            self.assertEqual(r_bad.status_code, 400)

            # Valid PNG cover upload -> returns private authenticated API path (never /media/)
            buf = io.BytesIO()
            Image.new("RGB", (16, 16), color=(20, 40, 120)).save(buf, format="PNG")
            good_file = SimpleUploadedFile("cover.png", buf.getvalue(), content_type="image/png")
            r_ok = self.client.patch(
                f"/api/bom/{bom.id}/", {"cover_image": good_file}, format="multipart"
            )
            self.assertEqual(r_ok.status_code, 200)
            self.assertEqual(r_ok.data["cover_image"], f"/api/bom/{bom.id}/cover-image/")
            self.assertNotIn("/media/", r_ok.data["cover_image"])

            # Authenticated stream succeeds with nosniff
            r_stream = self.client.get(f"/api/bom/{bom.id}/cover-image/")
            self.assertEqual(r_stream.status_code, 200)
            self.assertEqual(r_stream["X-Content-Type-Options"], "nosniff")
            self.assertGreater(len(b"".join(r_stream.streaming_content)), 0)

            # Unauthenticated stream rejected (401)
            anon_client = self.client_class()
            self.assertEqual(anon_client.get(f"/api/bom/{bom.id}/cover-image/").status_code, 401)
            r_stream.close()
