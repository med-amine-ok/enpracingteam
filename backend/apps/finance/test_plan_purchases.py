"""Step 2 of the budget (27/12/2026): the purchases on the lines of the plan, and what each line has left."""

from datetime import date
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.finance.models import BudgetBlock, BudgetItem, Expense, FinanceAuditLog
from apps.finance.services import plan_seasons
from apps.finance.tests import FinanceApiTestCase, ordered
from apps.purchasing.models import Part, PurchaseOrder, PurchaseRequest, PurchaseStatus
from apps.task_management.models import Season

PLAN = "/api/finance/plan"


class PlanPurchasesTests(FinanceApiTestCase):
    """The FS block belongs to the project `manager` manages (FS Team); the ROV block to nobody in particular."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        t = cls.t
        t.season = plan_seasons.season_named("2026-2027")
        t.past = plan_seasons.season_named("2025-2026")
        Season.objects.filter(pk=t.season.pk).update(is_active=True)
        t.ev.season = t.season
        t.ev.save()
        t.fs = BudgetBlock.objects.create(season=t.season, code="fs_ic_ev", name="FS", project=t.ev)
        t.rov = BudgetBlock.objects.create(season=t.season, code="mate_rov", name="ROV", position=2, contingency_rate="0.1")
        old = BudgetBlock.objects.create(season=t.past, code="fs_ic_ev", name="FS")
        create = BudgetItem.objects.create
        t.tubes = create(block=t.fs, category="Chassis", name="Tubes", quantity=2, unit_price=5000)
        t.brakes = create(block=t.fs, category="Chassis", name="Brakes", unit_price=3000, position=2)
        t.motor = create(block=t.rov, category="ROV", name="Motor", unit_price=1000)
        t.old_line = create(block=old, category="Chassis", name="Old tubes", unit_price=700)
        t.steel = ordered(t, t.fs_team, price="1500.00", quantity=2)  # 3 000 DA
        t.bolts = ordered(t, t.fs_team, price="10.00", quantity=10, currency="EUR", rate="250")  # 25 000 DA

    def put(self, member, purchase, line, status=200):
        response = self.send(member, "put", f"{PLAN}/purchases/{purchase.pk}/", {"line": line.pk if line else None})
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def line(self, item, member=None):
        return self.get(member or self.t.admin, f"{PLAN}/items/{item.pk}/")

    def figures(self, item):
        row = self.line(item)
        return tuple(row[name] for name in ("total_cost", "ordered", "paid", "left"))

    def test_an_order_goes_from_ordered_to_paid_and_is_never_in_both(self):
        t = self.t
        self.assertEqual(self.figures(t.tubes), ("10000.00", "0.00", "0.00", "10000.00"))
        answer = self.put(t.coordinator, t.steel, t.tubes)
        self.assertEqual((answer["line"]["name"], answer["line"]["left"]), ("Tubes", "7000.00"))
        self.assertEqual(self.figures(t.tubes), ("10000.00", "3000.00", "0.00", "7000.00"))
        self.receive(t.steel, date(2026, 10, 20))
        self.assertEqual(self.figures(t.tubes), ("10000.00", "0.00", "3000.00", "7000.00"))
        purchase, = self.line(t.tubes)["purchases"]
        self.assertEqual((purchase["id"], purchase["status"], purchase["paid"], purchase["priced"]),
                         (t.steel.pk, "livre", "3000.00", True))
        Expense.objects.filter(purchase_order__purchase_request=t.steel).update(is_voided=True)
        self.assertEqual(self.figures(t.tubes)[2:], ("0.00", "10000.00"))

    def test_the_line_that_costs_more_than_planned_and_the_totals(self):
        t = self.t
        self.put(t.admin, t.steel, t.brakes)
        self.put(t.admin, t.bolts, t.tubes)  # the total in dinars, not in euros
        self.assertEqual(self.figures(t.tubes)[1:], ("25000.00", "0.00", "-15000.00"))
        self.assertEqual(self.figures(t.brakes)[3], "0.00")
        self.receive(t.steel, date(2026, 10, 20))
        summary = self.get(t.ops_head, f"{PLAN}/summary/")
        names = ("grand_total", "ordered_amount", "paid_amount", "left_amount", "over_count")
        self.assertEqual([summary[name] for name in names], ["14100.00", "25000.00", "3000.00", "-13900.00", 1])
        blocks = {block["code"]: block for block in summary["blocks"]}
        self.assertEqual(blocks["fs_ic_ev"]["left_amount"], "-15000.00")
        self.assertEqual((blocks["mate_rov"]["ordered_amount"], blocks["mate_rov"]["left_amount"]), ("0.00", "1100.00"))
        # The money still to find for the plan does not change with the purchases.
        self.assertEqual(summary["remaining_amount"], "14100.00")

    def test_what_is_not_ordered_or_has_no_price_counts_for_nothing_but_is_shown(self):
        t = self.t
        unpriced = ordered(t, t.fs_team, price=None)
        asked = PurchaseRequest.objects.create(part=Part.objects.create(name="Pads"), requested_by=t.engineer, quantity=1,
                                               org_unit=t.fs_team)
        for purchase in (unpriced, asked):
            self.put(t.admin, purchase, t.brakes)
        row = self.line(t.brakes)
        self.assertEqual((row["ordered"], row["left"]), ("0.00", "3000.00"))
        self.assertEqual([purchase["priced"] for purchase in row["purchases"]], [False, True])
        # Cancelled: it leaves the line, and cannot be put on one.
        PurchaseRequest.objects.filter(pk=asked.pk).update(status=PurchaseStatus.ANNULE)
        self.assertEqual(len(self.line(t.brakes)["purchases"]), 1)
        PurchaseRequest.objects.filter(pk=asked.pk).update(budget_item=None)
        self.put(t.admin, asked, t.brakes, status=403)

    def test_a_cancelled_order_counts_no_more(self):
        t = self.t
        self.put(t.admin, t.steel, t.tubes)
        PurchaseOrder.objects.filter(purchase_request=t.steel).update(status=PurchaseStatus.ANNULE)
        PurchaseRequest.objects.filter(pk=t.steel.pk).update(status=PurchaseStatus.A_COMMANDER)
        self.assertEqual(self.figures(t.tubes)[1:], ("0.00", "0.00", "10000.00"))

    def test_who_puts_a_purchase_on_a_line(self):
        t = self.t
        self.put(t.manager, t.steel, t.tubes)  # their project's plan
        self.put(t.manager, t.steel, t.motor, status=403)  # not theirs
        self.put(t.junior, t.steel, t.brakes, status=403)  # Operations, reads the plan only
        for member in (t.engineer, t.lead, t.treasurer):
            for method in ("get", "put"):
                self.as_member(member)
                self.assertEqual(getattr(self.client, method)(f"{PLAN}/purchases/{t.steel.pk}/").status_code, 403)
            self.assertEqual(self.client.get(f"{PLAN}/purchases/").status_code, 403)
        seen = self.get(t.junior, f"{PLAN}/purchases/{t.steel.pk}/")
        self.assertEqual((seen["line"]["name"], seen["can_change"], seen["options"]), ("Tubes", False, []))
        # On a line of the ROV: the manager of the FS project learns only that, and does not take it back.
        self.put(t.ops_head, t.steel, t.motor)
        seen = self.get(t.manager, f"{PLAN}/purchases/{t.steel.pk}/")
        self.assertEqual((seen["line"], seen["is_elsewhere"], seen["can_change"], seen["options"]), (None, True, False, []))
        self.put(t.manager, t.steel, t.tubes, status=403)
        self.put(t.ops_head, t.steel, None)
        self.assertEqual(FinanceAuditLog.objects.filter(action="PUT_ON_PLAN_LINE", entity_id=t.steel.pk).count(), 3)

    def test_the_plan_of_a_past_season_does_not_change(self):
        t = self.t
        self.put(t.admin, t.steel, t.old_line, status=403)
        PurchaseRequest.objects.filter(pk=t.steel.pk).update(budget_item=t.old_line)
        seen = self.get(t.admin, f"{PLAN}/purchases/{t.steel.pk}/")
        self.assertEqual((seen["line"]["season"], seen["can_change"]), ("2025-2026", False))
        self.put(t.admin, t.steel, None, status=403)

    def test_a_line_with_purchases_is_not_removed(self):
        t = self.t
        self.put(t.admin, t.steel, t.tubes)
        url = f"{PLAN}/items/{t.tubes.pk}/"
        self.assertEqual(self.send(t.admin, "delete", url).status_code, 400)
        self.put(t.admin, t.steel, None)
        self.assertEqual(self.send(t.admin, "delete", url).status_code, 200)

    def test_the_purchases_without_a_line(self):
        t = self.t
        ordered(t, t.electronics, price="100.00", quantity=1)
        ordered(t, t.fs_team, price="99.00", ordered_on=date(2025, 10, 1))  # the season before
        found = self.get(t.ops_head, f"{PLAN}/purchases/")
        self.assertEqual((found["count"], found["amount"], found["can_change"]), (3, "28100.00", True))
        self.assertEqual([choice["name"] for choice in found["options"]], ["Tubes", "Brakes", "Motor"])
        self.put(t.ops_head, t.bolts, t.tubes)
        found = self.get(t.ops_head, f"{PLAN}/purchases/")
        self.assertEqual((found["count"], found["amount"]), (2, "3100.00"))
        # A project manager: the lines of their plan only.
        found = self.get(t.manager, f"{PLAN}/purchases/")
        self.assertEqual([choice["name"] for choice in found["options"]], ["Tubes", "Brakes"])
        old = self.get(t.admin, f"{PLAN}/purchases/?season={t.past.pk}")
        self.assertEqual((old["count"], old["amount"], old["can_change"], old["options"]), (1, "198.00", False, []))

    def test_a_copied_plan_starts_without_purchases_nor_sponsor(self):
        t = self.t
        self.put(t.admin, t.steel, t.tubes)
        started = self.send(t.admin, "post", f"{PLAN}/seasons/", {"season": None, "copy_from": t.season.pk}).json()
        self.assertEqual((started["item_count"], started["ordered_amount"]), (3, "0.00"))
        self.assertEqual(self.figures(t.tubes)[1], "3000.00")

    def test_the_sponsor_of_a_line_is_named_to_those_who_follow_them(self):
        from apps.finance.models import Sponsorship

        t = self.t
        BudgetItem.objects.filter(pk=t.tubes.pk).update(sponsorship=Sponsorship.objects.create(sponsor_name="Steel Works"))
        self.assertEqual(self.line(t.tubes, t.ops_head)["sponsor"]["name"], "Steel Works")
        self.assertEqual(self.line(t.tubes, t.manager)["sponsor"], None)

    def test_the_list_does_not_ask_the_database_for_each_line(self):
        t = self.t
        self.put(t.admin, t.steel, t.tubes)

        def count():
            with CaptureQueriesContext(connection) as queries:
                self.get(t.admin, f"{PLAN}/items/?season={t.season.pk}")
            return len(queries)

        before = count()
        for number in range(5):
            line = BudgetItem.objects.create(block=t.fs, category="Chassis", name=f"Line {number}", unit_price=Decimal("5"))
            PurchaseRequest.objects.filter(pk=ordered(t, t.fs_team).pk).update(budget_item=line)
        self.assertEqual(count(), before)
