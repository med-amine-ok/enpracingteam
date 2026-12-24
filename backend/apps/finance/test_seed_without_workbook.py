"""A fresh clone has no budget workbook (real figures, never committed): seed_all must still work."""

from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.bom.models import BomDocument, BomLine
from apps.finance.models import BudgetBlock, BudgetItem
from apps.members.models import Member

MISSING = str(Path(settings.BASE_DIR) / "no-such-folder" / "budget.xlsx")


class SeedWithoutBudgetWorkbookTests(APITestCase):
    def test_seed_all_starts_an_empty_planner_then_imports_once_the_workbook_is_there(self):
        out = StringIO()
        with override_settings(BUDGET_XLSX_PATH=MISSING):
            call_command("seed_all", stdout=out)
            call_command("seed_all", stdout=StringIO())  # safe to re-run
            call_command("seed_all", "--verify", stdout=StringIO())
        self.assertIn("Budget import skipped", out.getvalue())
        self.assertIn(MISSING, out.getvalue())
        self.assertEqual(BudgetItem.objects.count(), 0)
        self.assertEqual(
            dict(BudgetBlock.objects.values_list("code", "project__code")),
            {"fs_ic_ev": "fs-2027", "mate_rov": "rov-2027"},
        )

        # The planner works while empty, and accepts a first item.
        admin = Member.objects.create_user(
            email="no-workbook@example.invalid", first_name="Sys", last_name="Admin", is_superuser=True, is_staff=True
        )
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.get("/api/finance/plan/summary/").json()["grand_total"], "0.00")
        item = {"block": "mate_rov", "category": "ROV", "name": "First item", "quantity": "1", "unit_price": "10"}
        self.assertEqual(self.client.post("/api/finance/plan/items/", item, format="json").status_code, 201)

        # Workbook still absent: another run keeps what was typed in.
        with override_settings(BUDGET_XLSX_PATH=MISSING):
            call_command("seed_all", stdout=StringIO())
        self.assertEqual(BudgetItem.objects.get().name, "First item")
        BudgetItem.objects.all().delete()
        BomLine.objects.filter(assembly__section__bom__code="rov-2027-bom").delete()

        # Workbook now there: the same command fills the planner and the BOMs that were empty.
        call_command("seed_all", stdout=StringIO())
        call_command("seed_budget", "--verify", stdout=StringIO())
        self.assertGreater(BudgetItem.objects.count(), 80)
        for code in ("ev-2027-bom", "rov-2027-bom"):
            bom = BomDocument.objects.get(code=code)
            self.assertTrue(BomLine.objects.filter(assembly__section__bom=bom).exists(), code)

    def test_a_workbook_asked_for_explicitly_must_exist(self):
        with self.assertRaisesMessage(CommandError, "not found"):
            call_command("seed_budget", "--xlsx", MISSING, stdout=StringIO())
        with override_settings(BUDGET_XLSX_PATH=MISSING), self.assertRaisesMessage(CommandError, "not found"):
            call_command("seed_budget", "--verify", stdout=StringIO())
        self.assertEqual(BudgetBlock.objects.count(), 0)
