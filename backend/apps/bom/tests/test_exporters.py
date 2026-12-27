from decimal import Decimal
from io import BytesIO

from django.core.management import call_command
from django.test.utils import override_settings
from pypdf import PdfReader
from rest_framework.test import APITestCase

from apps.bom.models import BomTemplate, BomUnit, CostItemType, MakeOrBuy
from apps.bom.services.bom_service import BomService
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


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class BomExporterTests(APITestCase):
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
        cls.rov_team = OrgUnit.objects.create(
            code="rov-team", name="ROV Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        r_admin = Role.objects.create(
            code="president", name="President", role_type=MemberRoleType.ADMIN, scope=RoleScope.CLUB
        )
        cls.user = Member.objects.create_user(email="export@enp.dz", first_name="Export", last_name="Tester")
        Membership.objects.create(member=cls.user, org_unit=cls.root, role=r_admin, is_primary=True)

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
            name="ROV 2027 Explorer",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.rov_team,
            status=ProjectStatus.ACTIVE,
        )

    def test_fs_cost_pdf_export_cover_readability_utf8_and_pagination(self):
        bom = BomService.create_bom(
            project=self.ic_project,
            template=self.fs_tpl,
            title="IC 2027 Competition BOM",
            created_by=self.user,
            metadata={
                "car_number": "19",
                "university": "National polytechnic school of Algiers",
                "team_name": "Enp Racing Team",
            },
        )
        br = bom.sections.get(code="BR")
        asm_br = BomService.create_assembly(section=br, code="0004", name="Brake Lines")
        BomService.create_line(
            assembly=asm_br,
            name="Steel Tube Ø31 × 3 mm — 90° Bend",
            make_or_buy=MakeOrBuy.BOUGHT,
            quantity=Decimal("2"),
            unit=BomUnit.M,
            unit_cost=Decimal("168.50"),
            cost_comments="Cost in €/m, surface 0.25 m²",
        )

        # Add enough rows across EN to force multi-page detail table (Page 1 of N .. Page N of N)
        en = bom.sections.get(code="EN")
        asm_en = BomService.create_assembly(section=en, code="0033", name="Fuel Tank - not the HV Battery")
        for idx in range(35):
            line = BomService.create_line(
                assembly=asm_en,
                name=f"Fabricated Bracket #{idx + 1}",
                make_or_buy=MakeOrBuy.MADE,
                quantity=Decimal("1"),
                cascade_up=False,
            )
            BomService.create_cost_item(
                bom_line=line,
                item_type=CostItemType.MATERIAL,
                name="Aluminium Al-2017A",
                quantity=Decimal("1.0000"),
                unit=BomUnit.KG,
                unit_cost=Decimal("10.000000"),
                unit_carbon_kg=Decimal("8.240000"),
                cost_comments="Qty in (Kg), Cost (€/Kg)",
            )

        bom.refresh_from_db()
        expected_total_cost = bom.total_cost
        expected_total_carbon = bom.total_carbon_kg

        self.client.force_authenticate(user=self.user)

        # 1. Default export (readable_card backdrop)
        resp_default = self.client.get(f"/api/bom/{bom.id}/export/pdf/")
        self.assertEqual(resp_default.status_code, 200)
        self.assertEqual(resp_default["Content-Type"], "application/pdf")
        self.assertIn('filename="BillOfMaterials-r1.pdf"', resp_default["Content-Disposition"])
        self.assertTrue(resp_default.content.startswith(b"%PDF-"))

        reader = PdfReader(BytesIO(resp_default.content))
        # Cover page + at least 2 detail pages for 35 Made parts + 35 Material items
        self.assertGreaterEqual(len(reader.pages), 3)
        detail_count = len(reader.pages) - 1

        cover_text = reader.pages[0].extract_text()
        self.assertIn("Car Number", cover_text)
        self.assertIn("19", cover_text)
        self.assertIn("Enp Racing Team", cover_text)
        self.assertIn("GRAND TOTAL", cover_text)
        self.assertIn("687.000000", cover_text)  # 337 + 35*10
        # Physical Page 1 must NOT contain "Page 1 of"
        self.assertNotIn("Page 1 of", cover_text)

        # Physical Page 2 must contain "Page 1 of {detail_count}" and UTF-8 symbols
        page2_text = reader.pages[1].extract_text()
        self.assertIn(f"Page 1 of {detail_count}", page2_text)
        self.assertIn("Ø31", page2_text)
        self.assertIn("€", page2_text)

        # Last page must contain "Page {detail_count} of {detail_count}"
        last_text = reader.pages[-1].extract_text()
        self.assertIn(f"Page {detail_count} of {detail_count}", last_text)

        # 2. Optional ?cover_backdrop=transparent presentation-only toggle
        resp_trans = self.client.get(f"/api/bom/{bom.id}/export/pdf/?cover_backdrop=transparent")
        self.assertEqual(resp_trans.status_code, 200)
        self.assertTrue(resp_trans.content.startswith(b"%PDF-"))
        bom.refresh_from_db()
        # Presentation toggle MUST NOT alter BOM data or totals!
        self.assertEqual(bom.total_cost, expected_total_cost)
        self.assertEqual(bom.total_carbon_kg, expected_total_carbon)
        self.assertEqual(bom.metadata.get("cover_backdrop_mode"), "readable_card")

        # 3. Invalid cover_backdrop param rejected with 400
        resp_bad = self.client.get(f"/api/bom/{bom.id}/export/pdf/?cover_backdrop=neon")
        self.assertEqual(resp_bad.status_code, 400)

        # 4. CSV export contains UTF-8 BOM, headers, parts, and grand total
        resp_csv = self.client.get(f"/api/bom/{bom.id}/export/csv/")
        self.assertEqual(resp_csv.status_code, 200)
        self.assertTrue(resp_csv.content.startswith(b"\xef\xbb\xbf"))
        csv_text = resp_csv.content.decode("utf-8-sig")
        self.assertIn("Steel Tube Ø31 × 3 mm — 90° Bend", csv_text)
        self.assertIn("GRAND_TOTAL", csv_text)
        self.assertIn("687.000000", csv_text)

    def test_generic_pdf_export_for_rov_hides_carbon_column(self):
        bom = BomService.create_bom(
            project=self.rov_project,
            template=self.generic_tpl,
            title="ROV 2027 Propulsion BOM",
            created_by=self.user,
        )
        sec = BomService.create_section(bom=bom, code="THR", name="Thrusters & Propulsion", color_hex="#38BDF8")
        asm = BomService.create_assembly(section=sec, code="0001", name="Main Thrusters")
        BomService.create_line(
            assembly=asm,
            name="BlueRobotics T200 Thruster",
            make_or_buy=MakeOrBuy.BOUGHT,
            quantity=Decimal("6"),
            unit=BomUnit.PCS,
            unit_cost=Decimal("220.00"),
        )

        self.client.force_authenticate(user=self.user)
        resp = self.client.get(f"/api/bom/{bom.id}/export/pdf/")
        self.assertEqual(resp.status_code, 200)
        reader = PdfReader(BytesIO(resp.content))
        self.assertEqual(len(reader.pages), 2)
        cover_txt = reader.pages[0].extract_text()
        detail_txt = reader.pages[1].extract_text()
        self.assertIn("ROV 2027 Propulsion BOM", cover_txt)
        self.assertIn("1,320.00", cover_txt)
        self.assertIn("BlueRobotics T200 Thruster", detail_txt)
        # Carbon column disabled on generic_bom_v1
        self.assertNotIn("Kg CO2e", detail_txt)
