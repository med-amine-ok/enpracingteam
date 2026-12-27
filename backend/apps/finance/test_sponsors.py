"""The sponsors (decided with the user on 27/12/2026): who sees what, the table, its totals, its export, what is
linked to a sponsor, the packs, the reminders, and the sponsors saved before."""

from datetime import date, timedelta
from decimal import Decimal
from importlib import import_module
from io import BytesIO, StringIO

from django.apps import apps as django_apps
from django.core import mail
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone
from openpyxl import load_workbook

from apps.communication import notify
from apps.communication.models import Notification, NotificationKind
from apps.documents.models import Document
from apps.equipment.models import Equipment, EquipmentStatus
from apps.finance.models import (
    BudgetBlock, BudgetItem, FinanceAuditLog, SponsorPack, Sponsorship, SponsorshipStatus as Status,
)
from apps.finance.services import plan_seasons
from apps.finance.tests import FinanceApiTestCase
from apps.inventory.models import StockItem, StockMovement
from apps.projects.work_fixtures import person
from apps.purchasing.models import Part
from apps.task_management.models import Season

URL = "/api/finance/sponsorships/"
PACKS = "/api/finance/sponsor-packs/"


class SponsorTestCase(FinanceApiTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        t = cls.t
        t.packs = {pack.code: pack for pack in SponsorPack.objects.all()}
        t.outsider = person("sponsor-friend")  # an ordinary member, in charge of the tyres
        create = Sponsorship.objects.create
        t.steel = create(
            sponsor_name="Steel Works", types=["finances", "material"], amount=300000, estimated_value=50000,
            in_kind_description="Tubes", status=Status.CONFIRMED, confirmed_at=date(2026, 10, 2), pack=t.packs["V8"],
            contact_name="Sam Contact", contact_email="sam@sponsor.example", contact_phone="0550 00 00 00",
            managed_by=t.coordinator, agreement_ends_at=timezone.localdate() + timedelta(days=400),
        )
        t.tyres = create(
            sponsor_name="Tyre Shop", types=["material", "service"], estimated_value=80000, status=Status.RECEIVED,
            confirmed_at=date(2025, 11, 5), pack=t.packs["I4"], managed_by=t.outsider, contact_name="Tina Tyre",
            notes="Logo on the wheels",
        )
        t.cloud = create(
            sponsor_name="Cloud Labs", types=["software"], estimated_value=1200, currency="EUR",
            status=Status.NEGOTIATING, managed_by_name="Former President",
        )
        t.paint = create(sponsor_name="Paint Factory", status=Status.PROSPECT)

    def names(self, member, query=""):
        return [row["sponsor_name"] for row in self.get(member, f"{URL}{query}")["results"]]

    def refused(self, member, method, url, data=None, status=400):
        response = self.send(member, method, url, data or {})
        self.assertEqual(response.status_code, status, response.content)
        return response.json()


class SponsorAccessTests(SponsorTestCase):
    """Operations and the admins see and change everything; the member in charge sees theirs, without the amounts;
    nobody else sees anything."""

    def test_who_sees_the_sponsors(self):
        for member in (self.t.ops_head, self.t.coordinator, self.t.junior, self.t.admin):
            row = self.get(member, f"{URL}{self.t.steel.pk}/")
            self.assertEqual((row["contact_phone"], row["amount"], row["total_value"]),
                             ("0550 00 00 00", "300000.00", "350000.00"), member.first_name)
            self.assertTrue(row["permissions"]["edit"])
        for member in (self.t.bureau, self.t.treasurer, self.t.lead, self.t.manager, self.t.team_lead, self.t.engineer):
            for url in (URL, f"{URL}summary/", f"{URL}export/", f"{URL}{self.t.steel.pk}/", PACKS):
                self.as_member(member)
                self.assertEqual(self.client.get(url).status_code, 403, (member.first_name, url))

    def test_the_member_in_charge_sees_only_theirs_without_the_amounts(self):
        out = self.t.outsider
        self.assertEqual(self.names(out), ["Tyre Shop"])
        row = self.get(out, f"{URL}{self.t.tyres.pk}/")
        self.assertEqual((row["contact_name"], row["notes"]), ("Tina Tyre", "Logo on the wheels"))
        self.assertEqual([row[name] for name in ("amount", "estimated_value", "total_value")], [None] * 3)
        self.assertEqual((row["agreements"], row["budget_lines"], row["permissions"]),
                         ([], [], {"edit": False, "see_amounts": False}))
        self.as_member(out)
        self.assertEqual(self.client.get(f"{URL}{self.t.steel.pk}/").status_code, 404)
        summary = self.get(out, f"{URL}summary/")
        self.assertEqual((summary["count"], summary["amounts"], summary["can_manage"]), (1, [], False))
        self.assertFalse(any(row["amounts"] for row in summary["by_pack"] + summary["by_type"]))
        # The order would tell who gives the most.
        self.assertEqual(self.client.get(f"{URL}?ordering=-value").status_code, 403)
        rights = self.get(out, "/api/finance/summary/")
        self.assertEqual((rights["can_see_sponsors"], rights["can_manage_sponsors"], rights["can_see_budgets"]),
                         (True, False, False))

    def test_only_operations_and_the_admins_change_anything(self):
        one = f"{URL}{self.t.tyres.pk}/"
        for member in (self.t.outsider, self.t.treasurer, self.t.manager):
            for method, url, data in (
                ("post", URL, {"sponsor_name": "X"}), ("patch", one, {"notes": "x"}), ("delete", one, {}),
                ("post", f"{one}links/", {"kind": "equipment", "id": 1, "linked": True}),
                ("post", f"{one}agreements/", {"title": "X", "link": "https://drive.example/x"}),
                ("patch", f"{PACKS}V8/", {"benefits": "x"}),
            ):
                self.refused(member, method, url, data, status=403)
        for url in (f"{URL}export/", PACKS, f"{URL}candidates/?kind=equipment"):
            self.as_member(self.t.outsider)
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.client.logout()


class SponsorChangeTests(SponsorTestCase):
    def test_operations_add_a_sponsor_and_follow_it(self):
        response = self.send(self.t.coordinator, "post", URL, {
            "sponsor_name": "  Brake   Company ", "types": ["service", "finances", "service"], "pack": "V12",
            "amount": "100000", "estimated_value": "20000", "in_kind_description": "Machining", "currency": "EUR",
            "contact_phone": "+213 550 00 00 01", "status": "contacted", "project_ids": [self.t.elec_project.pk],
        })
        self.assertEqual(response.status_code, 201, response.content)
        row = response.json()
        self.assertEqual(
            (row["sponsor_name"], row["types"], row["pack"], row["total_value"], row["currency"]),
            ("Brake Company", ["finances", "service"], "V12", "120000.00", "EUR"),
        )
        self.assertEqual((row["managed_by"]["id"], row["confirmed_at"]), (self.t.coordinator.pk, None))
        self.assertEqual([project["id"] for project in row["projects"]], [self.t.elec_project.pk])
        url = f"{URL}{row['id']}/"
        confirmed = self.send(self.t.ops_head, "patch", url, {"status": "confirmed"}).json()
        self.assertEqual(confirmed["confirmed_at"], timezone.localdate().isoformat())  # today when not said
        received = self.send(self.t.ops_head, "patch", url, {"status": "received", "confirmed_at": "2026-10-01"}).json()
        self.assertEqual(received["confirmed_at"], "2026-10-01")
        self.assertEqual(self.send(self.t.ops_head, "patch", url, {"status": "ended"}).json()["confirmed_at"], "2026-10-01")
        self.assertEqual(self.send(self.t.ops_head, "patch", url, {"status": "negotiating"}).json()["confirmed_at"], None)
        self.assertEqual(FinanceAuditLog.objects.filter(entity_type="Sponsorship", entity_id=row["id"]).count(), 5)
        self.assertNotIn("550", str(list(FinanceAuditLog.objects.values_list("after_json", flat=True))))  # a person's
        self.assertEqual(self.send(self.t.admin, "delete", url).status_code, 204)

    def test_the_money_and_the_estimated_value_never_repeat_each_other(self):
        self.assertIn("amount", self.refused(self.t.admin, "post", URL, {"sponsor_name": "X", "types": ["service"], "amount": "5"}))
        self.assertIn("estimated_value", self.refused(
            self.t.admin, "post", URL, {"sponsor_name": "X", "types": ["finances"], "amount": "5", "estimated_value": "5"}
        ))
        # Also when only the types change.
        self.assertIn("amount", self.refused(self.t.admin, "patch", f"{URL}{self.t.steel.pk}/", {"types": ["material"]}))

    def test_wrong_values_are_refused(self):
        one = f"{URL}{self.t.steel.pk}/"
        for data, field in (
            ({"sponsor_name": " "}, "sponsor_name"), ({"types": ["money"]}, "types"), ({"pack": "V6000"}, "pack"),
            ({"amount": "-1"}, "amount"), ({"currency": "XXX"}, "currency"), ({"contact_email": "sam"}, "contact_email"),
            ({"agreement_ends_at": "2026-10-01"}, "agreement_ends_at"), ({"status": "declined"}, "status"),
        ):
            self.assertIn(field, self.refused(self.t.admin, "patch", one, data))

    def test_the_person_in_charge_is_a_member_or_a_name_not_both(self):
        one = f"{URL}{self.t.steel.pk}/"
        row = self.send(self.t.admin, "patch", one, {"managed_by_name": " Old  Friend "}).json()
        self.assertEqual((row["managed_by"], row["managed_by_name"]), (None, "Old Friend"))
        row = self.send(self.t.admin, "patch", one, {"managed_by_id": self.t.outsider.pk}).json()
        self.assertEqual((row["managed_by"]["id"], row["managed_by_name"]), (self.t.outsider.pk, ""))
        told = Notification.objects.get(kind=NotificationKind.SPONSOR_ASSIGNED)
        self.assertEqual((told.member, told.data), (self.t.outsider, {"sponsor": "Steel Works", "sponsor_id": self.t.steel.pk}))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Sponsorship.objects.filter(pk=self.t.steel.pk).update(managed_by_name="Both")

    def test_a_sponsor_something_is_linked_to_is_not_removed(self):
        Equipment.objects.create(name="Press", sponsorship=self.t.steel)
        self.refused(self.t.admin, "delete", f"{URL}{self.t.steel.pk}/")
        self.assertTrue(Sponsorship.objects.filter(pk=self.t.steel.pk).exists())

    def test_a_declined_sponsor_saved_before_is_kept_and_may_still_be_corrected(self):
        old = Sponsorship.objects.create(sponsor_name="Old No", status=Status.DECLINED)
        row = self.send(self.t.admin, "patch", f"{URL}{old.pk}/", {"status": "declined", "notes": "Maybe later"})
        self.assertEqual((row.status_code, row.json()["status"], row.json()["notes"]), (200, "declined", "Maybe later"))


class SponsorTableTests(SponsorTestCase):
    def test_the_search_and_the_filters(self):
        head = self.t.ops_head
        for query, names in (
            ("", ["Cloud Labs", "Paint Factory", "Steel Works", "Tyre Shop"]),
            ("?search=steel", ["Steel Works"]), ("?search=tina", ["Tyre Shop"]), ("?search=former+pres", ["Cloud Labs"]),
            ("?search=steel+tina", []), ("?status=prospect,negotiating", ["Cloud Labs", "Paint Factory"]),
            ("?type=material", ["Steel Works", "Tyre Shop"]), ("?pack=V8", ["Steel Works"]),
            ("?pack=none", ["Cloud Labs", "Paint Factory"]), ("?year=2025-2026", ["Tyre Shop"]),
            (f"?managed_by={self.t.outsider.pk}", ["Tyre Shop"]), ("?type=material&pack=I4", ["Tyre Shop"]),
        ):
            self.assertEqual(self.names(head, query), names, query)
        for query in ("?year=2026", "?attention=x", "?ordering=notes", "?project=x"):
            self.as_member(head)
            self.assertEqual(self.client.get(f"{URL}{query}").status_code, 400, query)

    def test_the_sponsors_that_need_attention(self):
        today = timezone.localdate()
        Sponsorship.objects.filter(pk=self.t.paint.pk).update(next_follow_up_at=today)
        Sponsorship.objects.filter(pk=self.t.cloud.pk).update(next_follow_up_at=today + timedelta(days=1))
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(agreement_ends_at=today + timedelta(days=20))
        self.assertEqual(self.names(self.t.admin, "?attention=follow_up"), ["Paint Factory"])
        self.assertEqual(self.names(self.t.admin, "?attention=expiring"), ["Tyre Shop"])
        row = self.get(self.t.admin, f"{URL}{self.t.tyres.pk}/")
        self.assertEqual((row["ends_soon"], row["follow_up_due"]), (True, False))
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(status=Status.ENDED)
        self.assertEqual(self.names(self.t.admin, "?attention=expiring"), [])

    def test_the_order_keeps_the_empty_ones_last_both_ways(self):
        admin = self.t.admin
        self.assertEqual(self.names(admin, "?ordering=-sponsor_name")[0], "Tyre Shop")
        self.assertEqual(self.names(admin, "?ordering=pack"), ["Tyre Shop", "Steel Works", "Cloud Labs", "Paint Factory"])
        self.assertEqual(self.names(admin, "?ordering=-pack"), ["Steel Works", "Tyre Shop", "Cloud Labs", "Paint Factory"])
        self.assertEqual(self.names(admin, "?ordering=status"), ["Paint Factory", "Cloud Labs", "Steel Works", "Tyre Shop"])
        self.assertEqual(self.names(admin, "?ordering=-value"), ["Steel Works", "Tyre Shop", "Paint Factory", "Cloud Labs"])

    def test_the_pages(self):
        page = self.get(self.t.admin, f"{URL}?page_size=3")
        self.assertEqual((page["count"], len(page["results"])), (4, 3))
        self.assertEqual(self.names(self.t.admin, "?page_size=3&page=2"), ["Tyre Shop"])

    def test_the_totals_by_pack_and_by_type_add_up_to_the_same_total(self):
        summary = self.get(self.t.ops_head, f"{URL}summary/")
        self.assertEqual((summary["count"], summary["agreed_count"], summary["by_status"]["negotiating"]), (4, 2, 1))
        dinars = {"currency": "DZD", "agreed": "430000.00", "in_hand": "80000.00", "expected": "0.00"}
        euros = {"currency": "EUR", "agreed": "0.00", "in_hand": "0.00", "expected": "1200.00"}
        self.assertEqual(summary["amounts"], [dinars, euros])  # never added up together
        packs = {row["pack"]: row for row in summary["by_pack"]}
        self.assertEqual(list(packs), ["I4", "V6", "V8", "V10", "V12", None])
        self.assertEqual((packs["V8"]["count"], packs["V8"]["amounts"][0]["agreed"]), (1, "350000.00"))
        self.assertEqual((packs["V6"]["count"], packs["V6"]["amounts"]), (0, []))
        kinds = {row["type"]: row for row in summary["by_type"]}
        # The money with the finances, the rest with the other type; the tyres give two things: a line of their own.
        self.assertEqual(kinds["finances"]["amounts"][0]["agreed"], "300000.00")
        self.assertEqual((kinds["material"]["count"], kinds["material"]["amounts"][0]["agreed"]), (2, "50000.00"))
        self.assertEqual((kinds["service"]["count"], kinds["service"]["amounts"]), (1, []))
        self.assertEqual(kinds["several"]["amounts"][0]["agreed"], "80000.00")
        for table in ("by_pack", "by_type"):
            for total in (dinars, euros):
                for name in ("agreed", "in_hand", "expected"):
                    added = sum(
                        Decimal(amount[name]) for row in summary[table] for amount in row["amounts"]
                        if amount["currency"] == total["currency"]
                    )
                    self.assertEqual(added, Decimal(total[name]), (table, total["currency"], name))

    def test_the_totals_follow_the_filters(self):
        summary = self.get(self.t.ops_head, f"{URL}summary/?pack=V8")
        self.assertEqual((summary["count"], summary["amounts"][0]["agreed"]), (1, "350000.00"))

    def test_the_export_has_the_same_lines_and_neutralises_the_formulas(self):
        Sponsorship.objects.create(sponsor_name="=HYPERLINK(1)", status=Status.PROSPECT, notes="+1")
        self.as_member(self.t.ops_head)
        response = self.client.get(f"{URL}export/?lang=fr&ordering=-value")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        book = load_workbook(BytesIO(response.content))
        rows = list(book.worksheets[0].iter_rows(values_only=True))
        self.assertEqual((rows[0][0], len(rows)), ("Entreprise", 6))
        steel = rows[1]
        self.assertEqual((steel[0], steel[3], steel[4], steel[8], steel[12].date()),
                         ("Steel Works", "V8", 300000, 350000, date(2026, 10, 2)))
        self.assertIn("'=HYPERLINK(1)", [row[0] for row in rows])
        totals = list(book.worksheets[1].iter_rows(values_only=True))
        self.assertEqual(totals[1][:4], ("Tous", 5, "DZD", 430000))
        arabic = load_workbook(BytesIO(self.client.get(f"{URL}export/?lang=ar&pack=V8").content))
        self.assertTrue(arabic.worksheets[0].sheet_view.rightToLeft)
        self.assertEqual(arabic.worksheets[0].max_row, 2)


class SponsorPackTests(SponsorTestCase):
    def test_the_five_packs_are_there_and_empty(self):
        packs = self.get(self.t.junior, PACKS)
        self.assertEqual([pack["code"] for pack in packs], ["I4", "V6", "V8", "V10", "V12"])
        self.assertEqual({(pack["minimum_value"], pack["benefits"], pack["notes"]) for pack in packs}, {(None, "", "")})

    def test_operations_fill_a_pack_its_name_stays(self):
        pack = self.send(self.t.coordinator, "patch", f"{PACKS}V8/", {
            "minimum_value": "250000", "benefits": "Logo on the car", "code": "V9",
        }).json()
        self.assertEqual((pack["code"], pack["minimum_value"], pack["benefits"]), ("V8", "250000.00", "Logo on the car"))
        self.assertEqual(self.send(self.t.admin, "patch", f"{PACKS}V8/", {"minimum_value": None}).json()["minimum_value"], None)
        self.assertEqual(self.send(self.t.admin, "patch", f"{PACKS}V8/", {"minimum_value": "-1"}).status_code, 400)

    def test_a_pack_is_added_after_the_others_and_used_like_them(self):
        t = self.t
        added = self.send(t.coordinator, "post", PACKS, {"code": " V16 ", "minimum_value": "2000000"})
        self.assertEqual(added.status_code, 201, added.content)
        pack = added.json()
        self.assertEqual((pack["code"], pack["minimum_value"], pack["benefits"], pack["can_delete"]),
                         ("V16", "2000000.00", "", True))
        self.assertEqual([one["code"] for one in self.get(t.junior, PACKS)][-2:], ["V12", "V16"])
        self.assertEqual(self.send(t.admin, "patch", f"{URL}{t.steel.pk}/", {"pack": "V16"}).json()["pack"], "V16")
        self.assertEqual(self.names(t.admin, "?pack=V16"), ["Steel Works"])
        total = next(row for row in self.get(t.admin, f"{URL}summary/")["by_pack"] if row["pack"] == "V16")
        self.assertEqual(total["count"], 1)
        # A name with a space is found too.
        self.assertEqual(self.send(t.admin, "post", PACKS, {"code": "Partenaire Or"}).status_code, 201)
        changed = self.send(t.admin, "patch", f"{PACKS}Partenaire%20Or/", {"notes": "To decide"})
        self.assertEqual((changed.status_code, changed.json()["notes"]), (200, "To decide"))

    def test_the_names_a_pack_cannot_have_and_who_adds_one(self):
        for code in ("", "v8", "None", "V/8", "V" * 21, "?"):
            with self.subTest(code=code):
                response = self.send(self.t.admin, "post", PACKS, {"code": code})
                self.assertEqual(response.status_code, 400)
                self.assertIn("code", response.json())
        for member in (self.t.outsider, self.t.manager):
            self.assertEqual(self.send(member, "post", PACKS, {"code": "V16"}).status_code, 403)
            self.assertEqual(self.send(member, "delete", f"{PACKS}V8/").status_code, 403)
        self.assertEqual(SponsorPack.objects.count(), 5)

    def test_only_an_added_pack_no_sponsor_has_is_removed(self):
        t = self.t
        self.send(t.admin, "post", PACKS, {"code": "V16"})
        self.send(t.admin, "patch", f"{URL}{t.steel.pk}/", {"pack": "V16"})
        for code in ("V6", "V16"):  # one of the first five; one a sponsor has
            self.assertEqual(self.send(t.admin, "delete", f"{PACKS}{code}/").status_code, 400)
        self.send(t.admin, "patch", f"{URL}{t.steel.pk}/", {"pack": "V8"})
        self.assertEqual(self.send(t.admin, "delete", f"{PACKS}V16/").status_code, 204)
        self.assertEqual(SponsorPack.objects.count(), 5)
        self.assertTrue(FinanceAuditLog.objects.filter(action="sponsor_pack_removed").exists())


class SponsorLinkTests(SponsorTestCase):
    """What a sponsor gave or pays for: one sponsor per item, and only a mention."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        t = cls.t
        t.press = Equipment.objects.create(name="Press")
        Equipment.objects.create(name="Old saw", status=EquipmentStatus.RETIRED)
        line = StockItem.objects.create(part=Part.objects.create(name="Steel tube"), quantity_available=10)
        t.gift = StockMovement.objects.create(stock_item=line, movement_type="in", quantity=10, moved_by=t.coordinator, notes="Gift")
        StockMovement.objects.create(stock_item=line, movement_type="out", quantity=2, moved_by=t.coordinator)
        StockMovement.objects.create(stock_item=line, movement_type="in", quantity=1, moved_by=t.engineer, handed_to=t.engineer)
        t.season = plan_seasons.season_named("2026-2027")
        Season.objects.filter(pk=t.season.pk).update(is_active=True)
        block = BudgetBlock.objects.create(season=t.season, code="fs_ic_ev", name="FS")
        t.line = BudgetItem.objects.create(block=block, category="Chassis", name="Tubes", unit_price=90000)
        past = plan_seasons.season_named(f"{t.season.year - 2}-{t.season.year - 1}")
        t.old_line = BudgetItem.objects.create(
            block=BudgetBlock.objects.create(season=past, code="fs_ic_ev", name="FS"), category="Chassis", name="Old tubes",
        )

    def link(self, sponsor, kind, found, linked=True, status=200):
        response = self.send(self.t.coordinator, "post", f"{URL}{sponsor.pk}/links/", {"kind": kind, "id": found.pk, "linked": linked})
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def candidates(self, kind, search=""):
        return [row["label"] for row in self.get(self.t.ops_head, f"{URL}candidates/?kind={kind}&search={search}")]

    def test_only_what_may_come_from_a_sponsor_is_offered(self):
        self.assertEqual(self.candidates("equipment"), ["Press"])  # not the retired one
        # Neither the exit, nor the parts a member put back.
        self.assertEqual([row["id"] for row in self.get(self.t.ops_head, f"{URL}candidates/?kind=stock_entry")], [self.t.gift.pk])
        self.assertEqual(self.candidates("budget_line"), ["Tubes"])  # not the past season's
        self.assertEqual(self.candidates("budget_line", "saw"), [])

    def test_an_item_has_one_sponsor_and_changes_no_total(self):
        before = self.get(self.t.ops_head, f"{URL}summary/")
        for kind, found in (("equipment", self.t.press), ("stock_entry", self.t.gift), ("budget_line", self.t.line)):
            row = self.link(self.t.steel, kind, found)
            self.link(self.t.tyres, kind, found, status=400)
            self.assertEqual(self.candidates(kind), [])
        self.assertEqual([row[name][0]["label"] for name in ("equipment", "stock_entries", "budget_lines")],
                         ["Press", "Steel tube", "Tubes"])
        self.assertEqual(row["budget_lines"][0]["cost"], "90000.00")
        self.assertEqual(self.get(self.t.ops_head, f"{URL}summary/"), before)
        self.t.line.refresh_from_db()
        self.assertEqual((self.t.line.status, self.t.line.total_cost), ("unsecured", Decimal("90000.00")))
        for kind, found in (("equipment", self.t.press), ("stock_entry", self.t.gift), ("budget_line", self.t.line)):
            row = self.link(self.t.steel, kind, found, linked=False)
        self.assertEqual((row["equipment"], row["stock_entries"], row["budget_lines"]), ([], [], []))

    def test_a_past_plan_is_not_changed(self):
        self.link(self.t.steel, "budget_line", self.t.old_line, status=404)

    def test_a_gift_retired_since_may_still_be_unlinked(self):
        self.link(self.t.steel, "equipment", self.t.press)
        Equipment.objects.filter(pk=self.t.press.pk).update(status=EquipmentStatus.RETIRED)
        self.assertEqual(len(self.get(self.t.admin, f"{URL}{self.t.steel.pk}/")["equipment"]), 1)
        self.assertEqual(self.link(self.t.steel, "equipment", self.t.press, linked=False)["equipment"], [])

    def test_the_equipment_page_names_the_sponsor_to_those_who_follow_them(self):
        self.link(self.t.steel, "equipment", self.t.press)
        url = f"/api/equipment/{self.t.press.pk}/"
        self.assertEqual(self.get(self.t.ops_head, url)["sponsor"], {"id": self.t.steel.pk, "name": "Steel Works"})
        self.assertEqual(self.get(self.t.engineer, url)["sponsor"], None)

    def test_an_agreement_is_a_document_only_those_who_follow_the_sponsors_see(self):
        response = self.send(self.t.coordinator, "post", f"{URL}{self.t.tyres.pk}/agreements/", {
            "title": "Tyre agreement", "link": "https://drive.example/agreement",
        })
        self.assertEqual(response.status_code, 201, response.content)
        agreement = response.json()["agreements"][0]
        self.assertEqual((agreement["title"], agreement["link"]), ("Tyre agreement", "https://drive.example/agreement"))
        document = Document.objects.get(pk=agreement["id"])
        url = f"/api/documents/{document.pk}/"
        # Even filed for the whole team, or moved to a project.
        for place in ({"org_unit": self.t.operations}, {"org_unit": None}, {"org_unit": None, "project": self.t.elec_project}):
            Document.objects.filter(pk=document.pk).update(**place)
            for member in (self.t.ops_head, self.t.junior, self.t.admin):
                self.assertEqual(self.get(member, url)["sponsor"]["name"], "Tyre Shop")
            for member in (self.t.outsider, self.t.bureau, self.t.treasurer, self.t.engineer, self.t.elec_manager):
                self.as_member(member)
                self.assertEqual(self.client.get(url).status_code, 404, (member.first_name, place))
                self.assertEqual(self.get(member, "/api/documents/")["count"], 0)
                self.assertEqual(self.get(member, "/api/documents/folders/"), [])
        self.assertEqual(self.get(self.t.outsider, f"{URL}{self.t.tyres.pk}/")["agreements"], [])
        self.refused(self.t.admin, "post", f"{URL}{self.t.tyres.pk}/agreements/", {"title": "X", "link": "javascript:alert(1)"})


class SponsorReminderTests(SponsorTestCase):
    def told(self, kind):
        return sorted(Notification.objects.filter(kind=kind).values_list("member__first_name", flat=True))

    def test_the_member_in_charge_is_reminded_once_per_date(self):
        today = timezone.localdate()
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(next_follow_up_at=today)
        Sponsorship.objects.filter(pk=self.t.cloud.pk).update(next_follow_up_at=today)  # someone outside the ERP
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(notify.sponsor_reminders(today), 2)
        self.assertEqual(self.told(NotificationKind.SPONSOR_FOLLOW_UP),
                         sorted([self.t.outsider.first_name, self.t.ops_head.first_name]))
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn(f"/finance/sponsors/{self.t.tyres.pk}", "".join(message.body for message in mail.outbox))
        self.assertNotIn("Tina", "".join(message.body for message in mail.outbox))
        self.assertEqual(notify.sponsor_reminders(today + timedelta(days=1)), 0)
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(next_follow_up_at=today + timedelta(days=5))
        self.assertEqual(notify.sponsor_reminders(today + timedelta(days=4)), 0)
        self.assertEqual(notify.sponsor_reminders(today + timedelta(days=5)), 1)

    def test_the_end_of_an_agreement_is_told_30_and_7_days_before_and_once_it_ended(self):
        ends = timezone.localdate() + timedelta(days=100)
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(agreement_ends_at=ends)
        counts = {
            days: notify.sponsor_reminders(ends - timedelta(days=days)) for days in (31, 30, 29, 7, 3, 0, -1, -2)
        }
        # The member in charge and the head of Operations.
        self.assertEqual(counts, {31: 0, 30: 2, 29: 0, 7: 2, 3: 0, 0: 0, -1: 2, -2: 0})
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(agreement_ends_at=ends + timedelta(days=30))
        self.assertEqual(notify.sponsor_reminders(ends), 2)  # another date
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(status=Status.ENDED, next_follow_up_at=ends)
        self.assertEqual(notify.sponsor_reminders(ends + timedelta(days=30)), 0)

    def test_the_daily_command_sends_them(self):
        Sponsorship.objects.filter(pk=self.t.tyres.pk).update(next_follow_up_at=timezone.localdate())
        out = StringIO()
        call_command("send_deadline_reminders", stdout=out)
        self.assertIn("Sponsor reminders: 1.", out.getvalue())


class ExistingSponsorsMigrationTests(SponsorTestCase):
    def test_the_sponsors_saved_before_are_kept(self):
        money = Sponsorship.objects.create(sponsor_name="Money", amount=1000, status=Status.DECLINED, notes="Kept")
        words = Sponsorship.objects.create(sponsor_name="Words", in_kind_description="Paint")
        SponsorPack.objects.filter(code="V8").update(benefits="Mine")
        migration = import_module("apps.finance.migrations.0012_packs_and_types_of_existing_sponsors")
        migration.fill(django_apps, None)
        money.refresh_from_db(), words.refresh_from_db()
        self.assertEqual((money.types, money.amount, money.status, money.notes), (["finances"], 1000, "declined", "Kept"))
        self.assertEqual((words.types, words.in_kind_description), ([], "Paint"))
        self.assertEqual((SponsorPack.objects.count(), SponsorPack.objects.get(code="V8").benefits), (5, "Mine"))
