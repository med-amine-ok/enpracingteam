from decimal import Decimal

from django.core.management import call_command
from django.test.utils import override_settings
from rest_framework.test import APITestCase

from apps.bom.models import BomTemplate, BomUnit, CostItemType, MakeOrBuy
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
from apps.purchasing.models import (
    Part,
    PartCategory,
    PurchaseAction,
    PurchaseRequest,
    PurchaseRequestEvent,
    PurchaseStatus,
)


@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
class BomProcurementBridgeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_bom_templates")
        cls.fs_tpl = BomTemplate.objects.get(code="fs_cost_bom_v1")
        root = OrgUnit.objects.create(code="enp-root", name="Enp Racing Team", type=OrgUnitType.ROOT)
        dept = OrgUnit.objects.create(
            code="dept-projet", name="Project Department", type=OrgUnitType.CLUB_DEPARTMENT, parent=root
        )
        fs_team = OrgUnit.objects.create(
            code="fs-team", name="FS Team", type=OrgUnitType.TECHNICAL_TEAM, parent=dept
        )
        r_admin = Role.objects.create(
            code="team-lead", name="Team Lead", role_type=MemberRoleType.ADMIN, scope=RoleScope.TECHNICAL
        )
        r_mem = Role.objects.create(
            code="fs-member", name="FS Member", role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL
        )
        cls.admin = Member.objects.create_user(email="lead@enp.dz", first_name="L", last_name="Lead")
        cls.plain = Member.objects.create_user(email="plain@enp.dz", first_name="P", last_name="Plain")
        Membership.objects.create(member=cls.admin, org_unit=fs_team, role=r_admin, is_primary=True)
        Membership.objects.create(member=cls.plain, org_unit=fs_team, role=r_mem, is_primary=True)
        cls.project = Project.objects.create(
            code="ic-2027",
            name="IC 2027",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=fs_team,
            status=ProjectStatus.ACTIVE,
        )
        cls.caliper = Part.objects.create(category=PartCategory.BRAKES, name="Caliper", reference="C1")
        StockItem.objects.create(part=cls.caliper, quantity_available=1, unit="pcs")

    def test_preview_and_generate_purchase_requests(self):
        bom = BomService.create_bom(
            project=self.project, template=self.fs_tpl, title="Bridge BOM", created_by=self.admin
        )
        br = bom.sections.get(code="BR")
        asm = BomService.create_assembly(section=br, code="0007", name="Calipers")
        bought = BomService.create_line(
            assembly=asm,
            name="Caliper",
            make_or_buy=MakeOrBuy.BOUGHT,
            quantity=Decimal("4"),
            unit_cost=Decimal("100"),
            catalog_part=self.caliper,
        )
        made = BomService.create_line(
            assembly=asm, name="Bracket", make_or_buy=MakeOrBuy.MADE, quantity=Decimal("2")
        )
        mat = BomService.create_cost_item(
            bom_line=made,
            item_type=CostItemType.MATERIAL,
            name="Aluminium",
            quantity=Decimal("1.5"),
            unit=BomUnit.KG,
            unit_cost=Decimal("12"),
        )
        proc = BomService.create_cost_item(
            bom_line=made,
            item_type=CostItemType.PROCESS,
            name="CNC",
            quantity=Decimal("1"),
            unit=BomUnit.H,
            unit_cost=Decimal("28"),
        )
        tooling = BomService.create_cost_item(
            bom_line=made,
            item_type=CostItemType.TOOLING,
            name="Welding Jig",
            quantity=Decimal("1"),
            unit=BomUnit.SET,
            unit_cost=Decimal("50"),
        )

        # Non-manager cannot preview
        self.client.force_authenticate(user=self.plain)
        self.assertEqual(self.client.get(f"/api/bom/{bom.id}/procurement-preview/").status_code, 403)

        self.client.force_authenticate(user=self.admin)
        resp = self.client.get(f"/api/bom/{bom.id}/procurement-preview/")
        self.assertEqual(resp.status_code, 200)
        items = {(i["source_type"], i["source_id"]): i for i in resp.data["items"]}
        # Process items are never purchasable; bought line + M/F/T cost items are
        self.assertEqual(len(items), 3)
        self.assertNotIn(("cost_item", proc.id), items)
        self.assertIn(("cost_item", tooling.id), items)
        line_row = items[("line", bought.id)]
        self.assertEqual(line_row["stock_available_qty"], 1)
        self.assertEqual(line_row["recommended_order_qty"], 3)
        # Material need = parent qty 2 * 1.5 = 3 kg
        mat_row = items[("cost_item", mat.id)]
        self.assertEqual(Decimal(mat_row["required_qty"]), Decimal("3"))
        self.assertEqual(mat_row["recommended_order_qty"], 3)

        # SEC-M05: Draft BOM cannot generate purchase requests until approved
        draft_blocked = self.client.post(
            f"/api/bom/{bom.id}/generate-purchase-requests/",
            {"selections": [{"source_type": "line", "source_id": bought.id}]},
            format="json",
        )
        self.assertEqual(draft_blocked.status_code, 400)

        # Approve BOM (using second approver per SEC-M05 SoD) before generating purchase requests
        self.assertEqual(self.client.post(f"/api/bom/{bom.id}/submit/", {}, format="json").status_code, 200)
        approver = Member.objects.create_superuser(email="bridge-approver@enp.dz", first_name="Sys", last_name="Approver")
        self.client.force_authenticate(user=approver)
        self.assertEqual(self.client.post(f"/api/bom/{bom.id}/approve/", {}, format="json").status_code, 200)
        self.client.force_authenticate(user=self.admin)

        # Generate PRs; Process item rejected
        bad = self.client.post(
            f"/api/bom/{bom.id}/generate-purchase-requests/",
            {"selections": [{"source_type": "cost_item", "source_id": proc.id, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        ok = self.client.post(
            f"/api/bom/{bom.id}/generate-purchase-requests/",
            {
                "priority": "high",
                "selections": [
                    {"source_type": "line", "source_id": bought.id},
                    {"source_type": "cost_item", "source_id": mat.id, "quantity": 3},
                    {"source_type": "cost_item", "source_id": tooling.id, "quantity": 2},
                ],
            },
            format="json",
        )
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(len(ok.data["created"]), 3)
        self.assertEqual(PurchaseRequest.objects.filter(bom_line=bought).count(), 1)
        pr = PurchaseRequest.objects.get(bom_cost_item=mat)
        # Routed through Project A's 6-status purchasing workflow with org_unit & initial event
        self.assertIn(
            pr.status,
            (
                PurchaseStatus.A_VALIDER_CHEF,
                PurchaseStatus.A_VALIDER_OPERATIONS,
                PurchaseStatus.A_COMMANDER,
            ),
        )
        self.assertEqual(pr.org_unit_id, self.project.org_unit_id)
        self.assertEqual(pr.quantity, 3)
        self.assertTrue(
            PurchaseRequestEvent.objects.filter(
                purchase_request=pr, action=PurchaseAction.REQUESTED
            ).exists()
        )
        self.assertTrue(PurchaseRequest.objects.filter(bom_cost_item=tooling).exists())

        # Open PRs now reduce the recommendation to 0
        resp2 = self.client.get(f"/api/bom/{bom.id}/procurement-preview/")
        for row in resp2.data["items"]:
            self.assertEqual(row["recommended_order_qty"], 0)
            self.assertGreater(row["existing_open_pr_qty"], 0)

        # Selection from a foreign BOM line is rejected
        other = BomService.create_bom(
            project=self.project, template=self.fs_tpl, title="Other BOM", created_by=self.admin
        )
        other_asm = BomService.create_assembly(section=other.sections.get(code="BR"), name="X")
        other_line = BomService.create_line(
            assembly=other_asm, name="Foreign", make_or_buy=MakeOrBuy.BOUGHT, unit_cost=Decimal("1")
        )
        foreign = self.client.post(
            f"/api/bom/{bom.id}/generate-purchase-requests/",
            {"selections": [{"source_type": "line", "source_id": other_line.id, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(foreign.status_code, 400)
