"""The seeds never fill a budget plan: a workbook is imported only into the season that is named."""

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
from apps.task_management.models import Season

MISSING = str(Path(settings.BASE_DIR) / "no-such-folder" / "budget.xlsx")


class BudgetPlanSeedsTests(APITestCase):
    def test_seed_all_leaves_the_plan_empty_even_when_a_workbook_is_there(self):
        self.assertTrue(Path(settings.BUDGET_XLSX_PATH).is_file())  # the made-up one of the test runner
        call_command("seed_all", stdout=StringIO())
        call_command("seed_all", stdout=StringIO())  # safe to re-run
        call_command("seed_all", "--verify", stdout=StringIO())
        self.assertEqual(BudgetItem.objects.count(), 0)
        self.assertEqual(
            sorted(BudgetBlock.objects.values_list("season__label", "code", "project__code")),
            [("2026-2027", "fs_ic_ev", "fs-2027"), ("2026-2027", "mate_rov", "rov-2027")],
        )

        # The plan works while empty, and accepts a first line, which another run keeps.
        admin = Member.objects.create_user(
            email="no-workbook@example.invalid", first_name="Sys", last_name="Admin", is_superuser=True, is_staff=True
        )
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.get("/api/finance/plan/summary/").json()["grand_total"], "0.00")
        item = {"block": "mate_rov", "category": "ROV", "name": "First item", "quantity": "1", "unit_price": "10"}
        self.assertEqual(self.client.post("/api/finance/plan/items/", item, format="json").status_code, 201)
        call_command("seed_all", stdout=StringIO())
        self.assertEqual(BudgetItem.objects.get().name, "First item")

    def test_a_workbook_goes_to_the_season_that_is_named(self):
        call_command("seed_all", stdout=StringIO())
        call_command("seed_budget", "--season", "2025-2026", "--verify", stdout=StringIO())
        old = Season.objects.get(label="2025-2026")
        self.assertEqual((old.year, old.is_active), (2026, False))
        self.assertGreater(BudgetItem.objects.filter(block__season=old).count(), 80)
        self.assertFalse(BudgetItem.objects.filter(block__season__is_active=True).exists())

        # The BOMs of the 2027 projects take the lines of their own season's plan, never last season's.
        call_command("seed_project_boms", stdout=StringIO())
        for code in ("ev-2027-bom", "rov-2027-bom"):
            bom = BomDocument.objects.get(code=code)
            self.assertFalse(BomLine.objects.filter(assembly__section__bom=bom).exists(), code)
        call_command("seed_budget", "--season", "2026-2027", stdout=StringIO())
        call_command("seed_project_boms", stdout=StringIO())
        for code in ("ev-2027-bom", "rov-2027-bom"):
            bom = BomDocument.objects.get(code=code)
            self.assertTrue(BomLine.objects.filter(assembly__section__bom=bom).exists(), code)

    def test_the_import_needs_a_season_and_an_existing_workbook(self):
        for args in (["--xlsx", MISSING], ["--verify"]):
            with self.assertRaisesMessage(CommandError, "Name the season"):
                call_command("seed_budget", *args, stdout=StringIO())
        with self.assertRaisesMessage(CommandError, "two years"):
            call_command("seed_budget", "--season", "2026", stdout=StringIO())
        with override_settings(BUDGET_XLSX_PATH=MISSING), self.assertRaisesMessage(CommandError, "not found"):
            call_command("seed_budget", "--season", "2025-2026", stdout=StringIO())
        self.assertEqual(BudgetBlock.objects.count(), 0)
        self.assertFalse(Season.objects.exists())
