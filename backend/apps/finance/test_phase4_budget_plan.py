"""Comprehensive Phase 4 tests: Procurement Budget Planner (/api/finance/plan/*),
exact 10-cell 2027 Excel workbook parity, RBAC D-5, private Pillow-validated photo
streaming (SEC-07), and ERP schema bridges (purchasing, inventory, equipment)."""

from decimal import Decimal
from io import BytesIO, StringIO
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from apps.equipment.models import Equipment
from apps.finance.models import (
    BudgetBlock,
    BudgetBlockCode,
    BudgetItem,
    BudgetSponsorshipStatus,
)
from apps.finance.services.xlsx_importer import BudgetXlsxImporter
from apps.inventory.models import StockItem, StockMovement
from apps.members.models import Member, Membership, OrgUnit, Role
from apps.members.services import GroupSyncService
from apps.projects.models import Project
from apps.purchasing.models import Part, Supplier
from apps.task_management.models import Deliverable, Season, WorkOrder


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (16, 16), color=(220, 0, 0))
    img.save(buf, format="PNG")
    return buf.getvalue()


class Phase4BudgetPlannerAndBridgesTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_all", stdout=StringIO())
        # Nothing imports a workbook on its own: the tests put the made-up one in the current season.
        call_command("seed_budget", "--season", "2026-2027", stdout=StringIO())

        cls.admin = Member.objects.create_user(
            email="p4-admin@enp.test",
            password="pass",
            first_name="Sys",
            last_name="Admin",
            is_superuser=True,
            is_staff=True,
        )
        cls.member = Member.objects.create_user(
            email="p4-member@enp.test",
            password="pass",
            first_name="Regular",
            last_name="Member",
        )
        cls.president = Member.objects.create_user(
            email="p4-president@enp.test",
            password="pass",
            first_name="Club",
            last_name="President",
        )
        cls.team_lead = Member.objects.create_user(
            email="p4-lead@enp.test",
            password="pass",
            first_name="Team",
            last_name="Lead",
        )

        bureau = OrgUnit.objects.get(code="executive-bureau")
        fs_board = OrgUnit.objects.get(code="fs-team-board")
        dept_media = OrgUnit.objects.get(code="dept-media")

        Membership.objects.create(
            member=cls.member,
            org_unit=dept_media,
            role=Role.objects.get(code="club-member"),
            is_primary=True,
        )
        Membership.objects.create(
            member=cls.president,
            org_unit=bureau,
            role=Role.objects.get(code="president"),
            is_primary=True,
        )
        Membership.objects.create(
            member=cls.team_lead,
            org_unit=fs_board,
            role=Role.objects.get(code="team-lead"),
            is_primary=True,
        )
        GroupSyncService.sync_members([cls.member.id, cls.president.id, cls.team_lead.id])

    def as_user(self, user):
        self.client.force_authenticate(user)

    # ------------------------------------------------------------------
    # 1. Canonical 2027 XLSX Seed Parity & Idempotency
    # ------------------------------------------------------------------

    def test_seed_budget_matches_2027_excel_to_exact_da_and_is_idempotent(self):
        all_ok, rows = BudgetXlsxImporter.verify_against_xlsx(Season.objects.get(is_active=True))
        self.assertTrue(all_ok, f"Excel parity mismatch: {rows}")
        self.assertEqual(len(rows), 10)

        fs_block = BudgetBlock.objects.get(code=BudgetBlockCode.FS_IC_EV)
        rov_block = BudgetBlock.objects.get(code=BudgetBlockCode.MATE_ROV)
        self.assertEqual(fs_block.project.code, "fs-2027")
        self.assertEqual(rov_block.project.code, "rov-2027")
        self.assertEqual(rov_block.contingency_rate, Decimal("0.1500"))

        initial_count = BudgetItem.objects.count()
        self.assertGreater(initial_count, 80)

        # Idempotent re-run keeps exact row count and passes --verify
        call_command("seed_budget", "--season", "2026-2027", "--verify", stdout=StringIO())
        call_command("seed_all", "--verify", stdout=StringIO())
        self.assertEqual(BudgetItem.objects.count(), initial_count)

    # ------------------------------------------------------------------
    # 2. Policy D-5 RBAC, Server-Side Totals & Contingency Recalculation
    # ------------------------------------------------------------------

    def test_rbac_d5_readonly_member_and_authorized_editor_crud(self):
        # SEC-C08: Regular members have ZERO access to /api/finance/plan/* (403) and see 0 accounting budgets
        self.as_user(self.member)
        self.assertEqual(self.client.get("/api/finance/plan/summary/").status_code, 403)
        self.assertEqual(self.client.get("/api/finance/plan/blocks/").status_code, 403)
        self.assertEqual(self.client.get("/api/finance/plan/items/").status_code, 403)
        # Accounting budgets stay need-to-know: regular member sees 0 accounting budgets
        acct_resp = self.client.get("/api/finance/budgets/")
        self.assertEqual(acct_resp.status_code, 200)
        self.assertEqual(acct_resp.json()["results"], [])

        # The Team Lead (project manager) sees only their own team's block (fs_ic_ev, not mate_rov)
        self.as_user(self.team_lead)
        head_blocks = self.client.get("/api/finance/plan/blocks/").json()["results"]
        self.assertEqual([b["code"] for b in head_blocks], ["fs_ic_ev"])

        self.as_user(self.member)
        refused = self.client.post(
            "/api/finance/plan/items/",
            {
                "block": "fs_ic_ev",
                "category": "EV – Test",
                "name": "Unauthorized Item",
                "quantity": "1",
                "unit_price": "1000",
            },
            format="json",
        )
        self.assertEqual(refused.status_code, 403)

        # A club admin CAN create; client-supplied total_cost is ignored
        self.as_user(self.president)
        before_grand = Decimal(self.client.get("/api/finance/plan/summary/").json()["grand_total"])

        supplier = Supplier.objects.create(name="Phase4 Test Supplier")
        created = self.client.post(
            "/api/finance/plan/items/",
            {
                "block": "fs_ic_ev",
                "category": "EV – HV Safety",
                "name": "HV Interlock Relay",
                "quantity": "3",
                "unit_price": "15000.00",
                "delivery_fee": "2500.00",
                "total_cost": "1.00",  # tampered client value must be ignored
                "supplier_ref": supplier.id,
                "priority": "P1",
                "status": "Sécurisé (dossier fourni)",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        data = created.json()
        self.assertEqual(data["total_cost"], "47500.00")
        self.assertEqual(data["status"], BudgetSponsorshipStatus.SECURED_FILE)
        self.assertTrue(data["is_secured"])
        self.assertEqual(data["supplier_ref"], supplier.id)
        self.assertEqual(data["supplier"], "Phase4 Test Supplier")
        self.assertEqual(Decimal(data["summary"]["grand_total"]), before_grand + Decimal("47500.00"))

        # Updating block contingency rate dynamically recomputes ROV total
        rov_before = Decimal(data["summary"]["rov_total"])
        patch_blk = self.client.patch(
            "/api/finance/plan/blocks/mate_rov/",
            {"contingency_rate": "0.2000"},
            format="json",
        )
        self.assertEqual(patch_blk.status_code, 200)
        rov_after = Decimal(patch_blk.json()["summary"]["rov_total"])
        self.assertGreater(rov_after, rov_before)

        # Delete item cleanly recomputes summary
        del_resp = self.client.delete(f"/api/finance/plan/items/{data['id']}/")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(del_resp.json()["deleted_id"], data["id"])

    # ------------------------------------------------------------------
    # 3. Private Media Photo Upload, Validation & Streaming (SEC-07)
    # ------------------------------------------------------------------

    def test_private_photo_upload_validation_and_authenticated_streaming(self):
        item = BudgetItem.objects.first()
        self.assertIsNotNone(item)

        with tempfile.TemporaryDirectory() as tmpdir, override_settings(MEDIA_ROOT=tmpdir):
            self.as_user(self.team_lead)

            # Reject corrupt non-image bytes
            bad = SimpleUploadedFile("fake.png", b"not-a-real-image", content_type="image/png")
            bad_resp = self.client.post(f"/api/finance/plan/items/{item.id}/photo/", {"file": bad})
            self.assertEqual(bad_resp.status_code, 400)

            # Accept valid PNG and return private authenticated endpoint URL (never /media/)
            good = SimpleUploadedFile("part.png", _make_png_bytes(), content_type="image/png")
            ok_resp = self.client.post(f"/api/finance/plan/items/{item.id}/photo/", {"file": good})
            self.assertEqual(ok_resp.status_code, 200)
            photo_url = ok_resp.json()["photo"]
            self.assertIn(f"/api/finance/plan/items/{item.id}/photo/", photo_url)
            self.assertNotIn("/media/", photo_url)

            # Unauthenticated GET is blocked (401)
            self.client.force_authenticate(None)
            unauth = self.client.get(f"/api/finance/plan/items/{item.id}/photo/")
            self.assertEqual(unauth.status_code, 401)

            # SEC-C08: Regular member is blocked (403) from private finance item photos
            self.as_user(self.member)
            self.assertEqual(self.client.get(f"/api/finance/plan/items/{item.id}/photo/").status_code, 403)

            # Authorized viewer (club admin / own-team project manager) streams bytes with X-Content-Type-Options: nosniff
            self.as_user(self.president)
            stream = self.client.get(f"/api/finance/plan/items/{item.id}/photo/")
            self.assertEqual(stream.status_code, 200)
            self.assertEqual(stream["Content-Type"], "image/png")
            self.assertEqual(stream["X-Content-Type-Options"], "nosniff")
            self.assertGreater(len(b"".join(stream.streaming_content)), 0)

            # Editor deletes stored local photo cleanly
            self.as_user(self.team_lead)
            del_photo = self.client.delete(f"/api/finance/plan/items/{item.id}/photo/")
            self.assertEqual(del_photo.status_code, 200)
            self.assertIsNone(del_photo.json()["photo_path"])

    # ------------------------------------------------------------------
    # 4. ERP Schema Bridges: Purchasing, Inventory, Equipment
    # ------------------------------------------------------------------

    def test_erp_schema_bridges_across_purchasing_inventory_and_equipment(self):
        self.as_user(self.admin)

        # Purchasing: Supplier.partner_since & Supplier.categories
        sup_resp = self.client.post(
            "/api/purchasing/suppliers/",
            {
                "name": "Bridge Machining Co",
                "type": "usinage",
                "partner_since": 2024,
                "categories": ["CNC", "Carbon"],
            },
            format="json",
        )
        self.assertEqual(sup_resp.status_code, 201)
        self.assertEqual(sup_resp.json()["partner_since"], 2024)
        self.assertEqual(sup_resp.json()["categories"], ["CNC", "Carbon"])

        # Equipment: Equipment.reference
        eq_resp = self.client.post(
            "/api/equipment/",
            {
                "name": "Digital Oscilloscope",
                "reference": "TEK-TBS1052C",
                "category": "electronics",
                "location": "Lab B1",
            },
            format="json",
        )
        self.assertEqual(eq_resp.status_code, 201)
        self.assertEqual(eq_resp.json()["reference"], "TEK-TBS1052C")
        self.assertEqual(Equipment.objects.get(pk=eq_resp.json()["id"]).reference, "TEK-TBS1052C")

        # Inventory: StockItem.unit & StockMovement.deliverable
        part = Part.objects.create(name="Bridge Aluminum Sheet", category="chassis_body")
        stock_resp = self.client.post(
            "/api/inventory/items/",
            {
                "part_id": part.id,
                "unit": "m2",
                "location": "Rack A1",
                "min_threshold": 2,
                "initial_quantity": 10,
            },
            format="json",
        )
        self.assertEqual(stock_resp.status_code, 201)
        stock_id = stock_resp.json()["id"]
        self.assertEqual(stock_resp.json()["unit"], "m2")

        season = (
            Season.objects.filter(is_active=True).first()
            or Season.objects.create(code="2026-2027-p4", year=2026, label="2026-2027", is_active=True)
        )
        elec = OrgUnit.objects.get(code="fs-electronics")
        wo = WorkOrder.objects.create(
            season=season, department=elec, project=Project.objects.get(code="ev-2027"), title="HV Enclosure"
        )
        deliv = Deliverable.objects.create(work_order=wo, code="DEL-P4-01", title="Cut Baseplate")

        take_resp = self.client.post(
            f"/api/inventory/items/{stock_id}/take/",
            {"quantity": 3, "deliverable_id": deliv.id, "notes": "CNC batch"},
            format="json",
        )
        self.assertEqual(take_resp.status_code, 200)
        self.assertEqual(StockItem.objects.get(pk=stock_id).quantity_available, 7)
        self.assertTrue(StockMovement.objects.filter(deliverable=deliv).exists())

        journal = self.client.get(f"/api/inventory/movements/?deliverable={deliv.id}").json()
        self.assertEqual(journal["count"], 1)
        self.assertEqual(journal["results"][0]["deliverable"]["code"], "DEL-P4-01")
        self.assertEqual(journal["results"][0]["stock_item"]["unit"], "m2")
