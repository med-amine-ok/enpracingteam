import json
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from pypdf import PdfReader

from apps.bom.exporters import FsCostBomPdfRenderer
from apps.bom.models import (
    BomAssembly,
    BomCostItem,
    BomDocument,
    BomLine,
    BomStatus,
)
from apps.bom.services.pdf_import_service import FsBomPdfImportService
from apps.bom.services.workflow_service import BomWorkflowService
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

SAMPLE_PDF_PATH = Path(settings.BASE_DIR).parent / "documentation" / "BillOfMaterials-r1.pdf"


class BomPdfImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bom_templates")
        cls.root = OrgUnit.objects.create(code="enp-root", name="Enp Racing Team", type=OrgUnitType.ROOT)
        cls.dept_proj = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT, parent=cls.root
        )
        cls.fs_team = OrgUnit.objects.create(
            code="fs-team", name="Formula Student Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        r_fs_admin = Role.objects.create(
            code="team-lead", name="Team Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        cls.fs_admin = Member.objects.create_user(email="fslead@enp.dz", first_name="FS", last_name="Lead")
        Membership.objects.create(member=cls.fs_admin, org_unit=cls.fs_team, role=r_fs_admin, is_primary=True)

        cls.ic_project = Project.objects.create(
            code="ic-2027",
            name="IC 2027 Vehicle",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.fs_team,
            status=ProjectStatus.ACTIVE,
            project_manager=cls.fs_admin,
        )

    def test_dry_run_import_idempotency_missing_value_preservation_and_roundtrip_export(self):
        self.assertTrue(SAMPLE_PDF_PATH.is_file(), f"Missing sample PDF at {SAMPLE_PDF_PATH}")

        # 1. Dry-run writes NOTHING to the database
        dry_report = FsBomPdfImportService.import_pdf(
            pdf_path=SAMPLE_PDF_PATH,
            project_code="ic-2027",
            dry_run=True,
        )
        self.assertTrue(dry_report["dry_run"])
        self.assertEqual(BomDocument.objects.count(), 0)
        self.assertEqual(dry_report["counts"]["failed"], 0)
        self.assertEqual(dry_report["counts"]["sections_created"], 9)
        self.assertGreaterEqual(dry_report["counts"]["parts_created"], 140)
        self.assertGreater(dry_report["counts"]["flagged_for_review"], 50)

        # 2. Live import via management command + JSON report export
        with TemporaryDirectory() as tmpdir:
            report_file = Path(tmpdir) / "import_report.json"
            call_command(
                "import_fs_bom_pdf",
                str(SAMPLE_PDF_PATH),
                project_code="ic-2027",
                report_json=str(report_file),
            )
            self.assertTrue(report_file.is_file())
            saved_report = json.loads(report_file.read_text(encoding="utf-8"))

        self.assertEqual(BomDocument.objects.count(), 1)
        bom = BomDocument.objects.get(project=self.ic_project, code="ic-2027-bom", revision_number=1)
        # Strictly DRAFT, never approved/released
        self.assertEqual(bom.status, BomStatus.DRAFT)
        self.assertEqual(bom.revision_number, 1)
        self.assertEqual(bom.metadata.get("car_number"), "19")
        self.assertEqual(bom.metadata.get("team_name"), "Enp Racing Team")

        # Verify section totals match printed PDF figures cleanly (within rounding precision of PDF display)
        br = bom.sections.get(code="BR")
        fr = bom.sections.get(code="FR")
        dr = bom.sections.get(code="DR")
        en = bom.sections.get(code="EN")
        el = bom.sections.get(code="EL")
        ms = bom.sections.get(code="MS")
        st = bom.sections.get(code="ST")
        su = bom.sections.get(code="SU")
        wt = bom.sections.get(code="WT")

        self.assertEqual(br.total_cost, Decimal("1188.000000"))
        self.assertEqual(fr.total_cost, Decimal("766.000000"))
        self.assertEqual(dr.total_cost, Decimal("0.000000"))
        self.assertEqual(el.total_cost, Decimal("247.000000"))
        self.assertEqual(ms.total_cost, Decimal("258.000000"))
        self.assertEqual(st.total_cost, Decimal("548.000000"))
        self.assertEqual(su.total_cost, Decimal("2224.000000"))
        self.assertEqual(wt.total_cost, Decimal("1512.704000"))
        # EN has displayed 2-decimal hours on sub-rows vs unrounded internal hours in iTextSharp (< 0.15 EUR diff)
        self.assertAlmostEqual(float(en.total_cost), 2093.5612, delta=0.25)
        self.assertAlmostEqual(float(en.total_carbon_kg), 61.417632, delta=0.25)
        self.assertAlmostEqual(float(bom.total_cost), 8837.2652, delta=0.25)
        self.assertEqual(saved_report["reconciliation"]["printed_pdf_grand_total_cost"], "8,837.265200")

        # Missing prices MUST remain None (never silently invented!) and flagged needs_review=True
        brake_fluid = BomLine.objects.get(line_code="BR-0003-006")
        self.assertIsNone(brake_fluid.unit_cost)
        self.assertTrue(brake_fluid.needs_review)
        self.assertIn("Missing unit cost", brake_fluid.review_note)

        # 3. Idempotency: running a second time creates 0 new rows and skips every existing row
        part_count_before = BomLine.objects.count()
        ci_count_before = BomCostItem.objects.count()
        asm_count_before = BomAssembly.objects.count()

        second_report = FsBomPdfImportService.import_pdf(
            pdf_path=SAMPLE_PDF_PATH,
            project_code="ic-2027",
            dry_run=False,
        )
        self.assertEqual(second_report["counts"]["sections_created"], 0)
        self.assertEqual(second_report["counts"]["assemblies_created"], 0)
        self.assertEqual(second_report["counts"]["parts_created"], 0)
        self.assertEqual(second_report["counts"]["cost_items_created"], 0)
        self.assertEqual(second_report["counts"]["parts_skipped"], part_count_before)
        self.assertEqual(second_report["counts"]["cost_items_skipped"], ci_count_before)
        self.assertEqual(BomLine.objects.count(), part_count_before)
        self.assertEqual(BomCostItem.objects.count(), ci_count_before)
        self.assertEqual(BomAssembly.objects.count(), asm_count_before)

        # 4. Round-trip export: render the full ~147-part imported BOM back to Competition PDF
        from apps.bom.api.views import _get_bom_detail_queryset

        full_bom = _get_bom_detail_queryset().get(pk=bom.pk)
        pdf_bytes = FsCostBomPdfRenderer().render(full_bom)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        reader = PdfReader(BytesIO(pdf_bytes))
        self.assertGreaterEqual(len(reader.pages), 6)
        self.assertIn("Enp Racing Team", reader.pages[0].extract_text())
        self.assertIn(f"Page 1 of {len(reader.pages) - 1}", reader.pages[1].extract_text())

        # 5. Once r1 is submitted/approved, re-running import safely refuses to touch it
        BomWorkflowService.submit(bom, actor=self.fs_admin)
        with self.assertRaises(CommandError):
            call_command("import_fs_bom_pdf", str(SAMPLE_PDF_PATH), project_code="ic-2027")
