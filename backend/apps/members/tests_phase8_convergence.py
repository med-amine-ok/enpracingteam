"""Phase 8 convergence & seed coexistence tests.

Verifies on a fresh isolated test database that:
1. `seed_all` runs cleanly from an empty database (all 11 canonical Project B seeds) and passes `seed_all --verify`.
2. Re-running `seed_all` is 100% idempotent (zero duplicate org units, roles, members, projects, subsystems, budget items, or BOM lines).
3. `seed_budget --season <season> --verify` passes with exact Excel DA parity.
4. `seed_demo` and `seed_work_demo` coexist cleanly alongside canonical `seed_all` data without key/code collisions,
   and `--clear` removes only demo data while leaving `seed_all --verify` 100% green.
"""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.bom.models import BomDocument, BomLine
from apps.finance.models import BudgetBlock, BudgetItem
from apps.members.models import Member, Membership, OrgUnit, Role
from apps.projects.models import Project
from apps.subsystems.models import MemberSubsystem, Subsystem


class Phase8SeedCoexistenceTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_all_fresh_idempotent_budget_parity_and_demo_coexistence(self):
        # 1. Fresh DB seed_all (all 11 canonical Project B seeds).
        out = StringIO()
        call_command("seed_all", stdout=out)
        self.assertIn("OK:", out.getvalue())

        snapshot = (
            OrgUnit.objects.count(),
            Role.objects.count(),
            Member.objects.count(),
            Membership.objects.filter(end_date__isnull=True).count(),
            Project.objects.count(),
            Subsystem.objects.count(),
            MemberSubsystem.objects.filter(end_date__isnull=True).count(),
            BudgetBlock.objects.count(),
            BudgetItem.objects.count(),
            BomDocument.objects.count(),
            BomLine.objects.count(),
        )

        # 2. Idempotent re-run produces identical counts.
        call_command("seed_all", stdout=StringIO())
        after_rerun = (
            OrgUnit.objects.count(),
            Role.objects.count(),
            Member.objects.count(),
            Membership.objects.filter(end_date__isnull=True).count(),
            Project.objects.count(),
            Subsystem.objects.count(),
            MemberSubsystem.objects.filter(end_date__isnull=True).count(),
            BudgetBlock.objects.count(),
            BudgetItem.objects.count(),
            BomDocument.objects.count(),
            BomLine.objects.count(),
        )
        self.assertEqual(snapshot, after_rerun, "Re-running seed_all must be 100% idempotent")

        # 3. Exact Excel budget parity check + read-only seed_all --verify.
        call_command("seed_budget", season="2026-2027", verify=True, stdout=StringIO())
        call_command("seed_all", verify=True, stdout=StringIO())

        # 4. Demo data (seed_demo + seed_work_demo) coexists cleanly with canonical data without colliding.
        call_command("seed_demo", stdout=StringIO())
        self.assertTrue(Project.objects.filter(code="demo-ev-2027", key="DEV27").exists())
        self.assertTrue(Project.objects.filter(code="ev-2027").exists())
        call_command("seed_work_demo", stdout=StringIO())
        call_command("seed_all", verify=True, stdout=StringIO())

        # 5. Clearing demo data removes only demo records and preserves all canonical records.
        call_command("seed_work_demo", clear=True, stdout=StringIO())
        call_command("seed_demo", clear=True, stdout=StringIO())
        call_command("seed_all", verify=True, stdout=StringIO())
        self.assertEqual(Project.objects.count(), snapshot[4])
        self.assertEqual(Subsystem.objects.count(), snapshot[5])
        self.assertEqual(Member.objects.count(), snapshot[2])
