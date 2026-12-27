"""One budget plan per season: choosing it, starting it (empty or copied), and the past ones read-only."""

from decimal import Decimal
from importlib import import_module

from django.apps import apps as django_apps
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.finance.models import BudgetBlock, BudgetItem
from apps.members.models import Member, Membership, MemberRoleType, OrgUnit, OrgUnitType, Role, RoleScope
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.purchasing.access import OPERATIONS_UNIT
from apps.task_management.models import Season

PLAN = "/api/finance/plan"


def person(name, **extra):
    return Member.objects.create_user(
        email=f"{name}@example.invalid", password="pass", first_name=name.title(), last_name="Demo", **extra
    )


def project(name, season, **extra):
    return Project.objects.create(
        code=name, key=name.replace("-", "").upper()[:8], name=name, season=season, status=ProjectStatus.ACTIVE,
        project_type=ProjectType.TECHNICAL, **extra,
    )


class PlanSeasonsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.old = Season.objects.create(code="s1", year=2026, label="2025-2026")
        cls.now = Season.objects.create(code="s2", year=2027, label="2026-2027", is_active=True)
        cls.fs_unit = OrgUnit.objects.create(code="t-fs", name="FS", type=OrgUnitType.TECHNICAL_TEAM)
        cls.ev_unit = OrgUnit.objects.create(code="t-ev", name="EV", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.fs_unit)
        cls.rov_unit = OrgUnit.objects.create(code="t-rov", name="ROV", type=OrgUnitType.TECHNICAL_TEAM)
        operations = OrgUnit.objects.create(code=OPERATIONS_UNIT, name="Operations", type=OrgUnitType.CLUB_DEPARTMENT)
        cls.admin = person("leila", is_superuser=True, is_staff=True)
        cls.manager = person("lina")
        cls.reader = person("walid")
        cls.outsider = person("rayan")
        role = Role.objects.create(code="t-member", name="Member", role_type=MemberRoleType.MEMBER, scope=RoleScope.CLUB)
        Membership.objects.create(member=cls.reader, org_unit=operations, role=role, is_primary=True)

        def programme(suffix, season):
            fs = project(f"fs-{suffix}", season, org_unit=cls.fs_unit, project_manager=cls.manager,
                         hierarchy_role=ProjectHierarchyRole.PROGRAM)
            ev = project(f"ev-{suffix}", season, org_unit=cls.ev_unit, parent_project=fs,
                         hierarchy_role=ProjectHierarchyRole.PART)
            return fs, ev, project(f"rov-{suffix}", season, org_unit=cls.rov_unit)

        cls.old_fs, cls.old_ev, cls.old_rov = programme("2026", cls.old)
        cls.fs, cls.ev, cls.rov = programme("2027", cls.now)
        cls.fs_block = BudgetBlock.objects.create(
            season=cls.old, code="fs_ic_ev", name="Formula Student", position=1, project=cls.old_fs
        )
        cls.rov_block = BudgetBlock.objects.create(
            season=cls.old, code="mate_rov", name="MATE ROV", position=2, project=cls.old_rov,
            contingency_rate=Decimal("0.1000"), contingency_status="secured",
        )
        cls.battery = BudgetItem.objects.create(
            block=cls.fs_block, project=cls.old_ev, category="EV", name="Battery", quantity=2, unit_price=100,
            delivery_fee=50, status="secured", status_raw="Sécurisé", source_row=5, photo_path="budget/items/x.png",
            photo_url="https://example.invalid/x.png", supplier="Demo Supplier",
        )
        BudgetItem.objects.create(block=cls.fs_block, project=cls.old_fs, category="Commun", name="Brakes", unit_price=30)
        BudgetItem.objects.create(
            block=cls.rov_block, project=cls.old_rov, category="ROV", name="Thruster", unit_price=200, sub_block="rov"
        )

    def as_(self, member):
        self.client.force_authenticate(member)
        return self.client

    def start(self, member=None, **body):
        return self.as_(member or self.admin).post(f"{PLAN}/seasons/", body, format="json")

    def test_the_page_opens_on_the_current_season_and_the_past_one_is_apart(self):
        client = self.as_(self.admin)
        current = client.get(f"{PLAN}/summary/").json()
        self.assertEqual(current["season"], {"id": self.now.pk, "label": "2026-2027", "is_current": True, "is_past": False})
        self.assertEqual((current["blocks"], current["grand_total"], current["can_edit"]), ([], "0.00", False))
        self.assertEqual(client.get(f"{PLAN}/items/").json()["count"], 0)

        old = client.get(f"{PLAN}/items/?season={self.old.pk}").json()
        self.assertEqual(old["count"], 3)
        self.assertEqual(old["summary"]["grand_total"], "500.00")  # 250 + 30 + 200 and its 10 %
        self.assertTrue(old["summary"]["season"]["is_past"])
        self.assertEqual(client.get(f"{PLAN}/summary/?season=x").status_code, 400)
        self.assertEqual(client.get(f"{PLAN}/summary/?season=99999").status_code, 404)

    def test_the_list_of_seasons_follows_what_the_viewer_sees(self):
        rows = self.as_(self.admin).get(f"{PLAN}/seasons/").json()
        self.assertEqual([(row["label"], row["item_count"]) for row in rows["results"]], [("2026-2027", 0), ("2025-2026", 3)])
        self.assertTrue(rows["can_start"])
        self.assertEqual(
            rows["to_start"],
            [
                {"id": self.now.pk, "label": "2026-2027", "fs_project": self.fs.pk, "rov_project": self.rov.pk},
                {"id": None, "label": "2027-2028", "fs_project": None, "rov_project": None},
            ],
        )
        for member, lines in ((self.manager, 2), (self.reader, 3)):  # the manager: only the Formula Student block
            rows = self.as_(member).get(f"{PLAN}/seasons/").json()
            self.assertEqual([row["item_count"] for row in rows["results"]], [0, lines])
            self.assertEqual((rows["can_start"], rows["to_start"]), (False, []))
        self.assertEqual(self.as_(self.outsider).get(f"{PLAN}/seasons/").status_code, 403)

    def test_only_an_admin_starts_a_plan(self):
        for member in (self.manager, self.reader, self.outsider):
            self.assertEqual(self.start(member, season=self.now.pk).status_code, 403)
        self.assertFalse(BudgetBlock.objects.filter(season=self.now).exists())

    def test_an_empty_plan_is_filled_by_its_project_manager(self):
        started = self.start(season=self.now.pk, copy_from=None, fs_project=self.fs.pk, rov_project=self.rov.pk)
        self.assertEqual(started.status_code, 201, started.content)
        self.assertEqual([(b["code"], b["item_count"]) for b in started.json()["blocks"]], [("fs_ic_ev", 0), ("mate_rov", 0)])
        self.assertTrue(started.json()["can_edit"])

        line = {"block": "fs_ic_ev", "category": "EV", "name": "Motor", "quantity": "1", "unit_price": "900"}
        client = self.as_(self.manager)
        made = client.post(f"{PLAN}/items/", line, format="json")
        self.assertEqual(made.status_code, 201, made.content)
        self.assertEqual(made.json()["summary"]["season"]["label"], "2026-2027")
        self.assertEqual(BudgetItem.objects.get(name="Motor").block.season, self.now)
        self.assertEqual(client.post(f"{PLAN}/items/", {**line, "block": "mate_rov"}, format="json").status_code, 403)
        self.assertEqual(self.as_(self.reader).post(f"{PLAN}/items/", line, format="json").status_code, 403)
        # The plan has a line now: it cannot be started again.
        self.assertEqual(self.start(season=self.now.pk, copy_from=self.old.pk).status_code, 400)
        self.assertEqual(BudgetItem.objects.filter(block__season=self.now).count(), 1)

    def test_a_copy_takes_the_lines_and_prices_but_not_the_funding(self):
        started = self.start(
            season=self.now.pk, copy_from=self.old.pk, fs_project=self.fs.pk, rov_project=self.rov.pk
        ).json()
        self.assertEqual((started["item_count"], started["grand_total"], started["secured_amount"]), (3, "500.00", "0.00"))
        battery = BudgetItem.objects.get(block__season=self.now, name="Battery")
        self.assertEqual((battery.quantity, battery.unit_price, battery.total_cost), (2, 100, 250))
        self.assertEqual((battery.status, battery.supplier), ("unsecured", "Demo Supplier"))
        self.assertEqual((battery.source_row, battery.photo_path), (None, None))
        self.assertEqual(battery.photo_url, "https://example.invalid/x.png")
        self.assertEqual(battery.project, self.ev)  # the EV car of the new season
        self.assertEqual(BudgetItem.objects.get(block__season=self.now, name="Brakes").project, self.fs)
        # The old plan did not move.
        self.battery.refresh_from_db()
        self.assertEqual((self.battery.status, self.battery.photo_path), ("secured", "budget/items/x.png"))
        self.assertEqual(self.old.budget_blocks.count(), 2)

    def test_a_plan_with_empty_blocks_can_still_be_copied(self):
        self.start(season=self.now.pk, fs_project=self.fs.pk, rov_project=self.rov.pk)
        copied = self.start(season=self.now.pk, copy_from=self.old.pk, fs_project=self.fs.pk, rov_project=self.rov.pk)
        self.assertEqual((copied.status_code, copied.json()["item_count"]), (201, 3))
        self.assertEqual(BudgetBlock.objects.filter(season=self.now).count(), 2)

    def test_the_next_season_is_created_with_its_plan_and_does_not_become_current(self):
        started = self.start(season=None, copy_from=self.old.pk)
        self.assertEqual(started.status_code, 201, started.content)
        self.assertEqual(started.json()["season"]["label"], "2027-2028")
        coming = Season.objects.get(label="2027-2028")
        self.assertEqual((coming.year, coming.is_active), (2028, False))
        self.assertTrue(started.json()["can_edit"])
        self.assertFalse(BudgetItem.objects.filter(block__season=coming, project__isnull=False).exists())
        self.assertEqual(self.start(season=None).status_code, 400)
        # Its project is chosen later, once it exists.
        patched = self.client.patch(f"{PLAN}/blocks/fs_ic_ev/?season={coming.pk}", {"project": self.fs.pk}, format="json")
        self.assertEqual((patched.status_code, patched.json()["project_code"]), (200, "fs-2027"))
        self.fs_block.refresh_from_db()
        self.assertEqual(self.fs_block.project, self.old_fs)

    def test_a_wrong_start_is_refused(self):
        self.assertEqual(self.start(season=self.old.pk).status_code, 400)  # past
        self.assertEqual(self.start(season=self.now.pk, copy_from=self.now.pk).status_code, 400)
        self.assertEqual(self.start(copy_from=self.old.pk).status_code, 400)  # which season?
        empty = Season.objects.create(code="s0", year=2025, label="2024-2025")
        self.assertEqual(self.start(season=self.now.pk, copy_from=empty.pk).status_code, 400)
        self.assertFalse(BudgetBlock.objects.exclude(season=self.old).exists())

    def test_a_past_plan_is_read_only_even_for_the_admins(self):
        for member in (self.admin, self.manager):
            client = self.as_(member)
            self.assertFalse(client.get(f"{PLAN}/summary/?season={self.old.pk}").json()["can_edit"])
            url = f"{PLAN}/items/{self.battery.pk}/"
            self.assertEqual(client.get(url).status_code, 200)
            self.assertEqual(client.patch(url, {"unit_price": "1"}, format="json").status_code, 403)
            self.assertEqual(client.delete(url).status_code, 403)
            self.assertEqual(client.delete(f"{url}photo/").status_code, 403)
            self.assertEqual(
                client.patch(f"{PLAN}/blocks/fs_ic_ev/?season={self.old.pk}", {"notes": "x"}, format="json").status_code, 403
            )
            line = {"block": "fs_ic_ev", "category": "EV", "name": "Late", "quantity": "1", "unit_price": "1"}
            self.assertEqual(client.post(f"{PLAN}/items/?season={self.old.pk}", line, format="json").status_code, 403)
        self.battery.refresh_from_db()
        self.assertEqual(self.battery.unit_price, 100)

    def test_a_block_code_is_unique_in_its_season_only(self):
        BudgetBlock.objects.create(season=self.now, code="fs_ic_ev", name="Other season")
        with self.assertRaises(IntegrityError), transaction.atomic():
            BudgetBlock.objects.create(season=self.now, code="fs_ic_ev", name="Twice")


class ExistingPlanMigrationTests(TestCase):
    """Where 0009 puts the plan that was there before the seasons (run on the real models: same fields)."""

    def attach(self, with_source_row):
        season = Season.objects.create(code="s2", year=2027, label="2026-2027", is_active=True)
        block = BudgetBlock.objects.create(season=season, code="fs_ic_ev", name="FS")
        BudgetItem.objects.create(block=block, category="EV", name="Line", source_row=4 if with_source_row else None)

        class Unattached:  # before 0010 the season could be null: every block is to attach
            class objects:
                @staticmethod
                def filter(**kwargs):
                    return BudgetBlock.objects.all()

        class Apps:
            @staticmethod
            def get_model(app, name):
                return Unattached if name == "BudgetBlock" else django_apps.get_model(app, name)

        import_module("apps.finance.migrations.0009_existing_plan_to_its_season").attach(Apps, None)
        return BudgetBlock.objects.get().season

    def test_an_imported_plan_goes_to_the_season_before(self):
        season = self.attach(with_source_row=True)
        self.assertEqual((season.label, season.year, season.is_active), ("2025-2026", 2026, False))
        self.assertEqual(BudgetItem.objects.count(), 1)

    def test_a_plan_typed_in_by_hand_stays_in_the_current_season(self):
        self.assertEqual(self.attach(with_source_row=False).label, "2026-2027")
