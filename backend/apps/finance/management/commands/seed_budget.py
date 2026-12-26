"""
The budget plan of a season.

Usage:
    python manage.py seed_budget
        The empty blocks of the current season's plan, if it has none. Never a line: part of `seed_all`.
    python manage.py seed_budget --season 2025-2026 [--xlsx /path/to/workbook.xlsx] [--verify]
        Imports the budget workbook into the plan of the season you name (safe to re-run).

The workbook holds the team's real figures of one season and is never committed. It is imported only when a season is
named, so that an old workbook never fills the current plan (asked by the user on 26/12/2026).
"""
from __future__ import annotations

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.finance.models import BudgetBlock
from apps.finance.services import plan_seasons
from apps.finance.services.budget_service import BudgetCalculationService
from apps.finance.services.xlsx_importer import BudgetXlsxImporter, default_xlsx_path
from apps.finance.years import is_fiscal_year
from apps.projects.models import Project


class Command(BaseCommand):
    help = (
        "Creates the empty blocks of the current season's budget plan. With --season, imports the detailed budget "
        "XLSX ('BOM IC + EV') into the plan of that season. Safe to re-run."
    )

    def add_arguments(self, parser):
        parser.add_argument("--season", help='Season of the workbook, such as "2025-2026". Asks for the import.')
        parser.add_argument(
            "--xlsx",
            help="Path to the source XLSX workbook (default: settings.BUDGET_XLSX_PATH). Needs --season.",
        )
        parser.add_argument(
            "--verify",
            action="store_true",
            help="Compare computed totals against Excel cached values (data_only=True) after the import. Needs --season.",
        )

    def _empty_plan(self):
        season = plan_seasons.current_season()
        if season is None:
            raise CommandError("No season yet: run seed_task_management (or seed_all) first.")
        created = 0
        if not BudgetBlock.objects.filter(season=season).exists():
            linked = plan_seasons.suggested_projects(season)
            projects = Project.objects.in_bulk([pk for pk in linked.values() if pk is not None])
            created = plan_seasons.create_missing_blocks(season, {code: projects.get(pk) for code, pk in linked.items()})
        self.stdout.write(
            f"Budget plan of {season}: {created} empty block(s) created, no line added. "
            "To import a workbook, name its season: seed_budget --season 2025-2026"
        )

    def handle(self, *args, **options):
        if not options["season"]:
            if options["xlsx"] or options["verify"]:
                raise CommandError('Name the season of the workbook, for example --season "2025-2026".')
            self._empty_plan()
            return
        if not is_fiscal_year(options["season"]):
            raise CommandError('A season is written with its two years, for example "2025-2026".')
        xlsx_path = Path(options["xlsx"] or default_xlsx_path())
        if not xlsx_path.is_file():
            raise CommandError(f"Budget workbook not found: {xlsx_path}")
        season = plan_seasons.season_named(options["season"])
        try:
            report = BudgetXlsxImporter.import_from_xlsx(season, xlsx_path)
        except Exception as exc:
            raise CommandError(f"Budget XLSX import failed: {exc}") from exc

        summary = BudgetCalculationService.compute_summary(season)
        self.stdout.write(
            self.style.SUCCESS(
                f"Budget plan of {season} filled from {xlsx_path}\n"
                f"  Blocks : created={report.blocks_created}, updated={report.blocks_updated}\n"
                f"  Items  : created={report.items_created}, updated={report.items_updated}, "
                f"skipped={report.items_skipped} (FS={report.fs_items}, ROV={report.rov_items})\n"
                f"  Photos : {report.photos_extracted} URLs extracted\n"
                f"  Notes  : {report.comments_imported} cell comments preserved\n"
                f"  FS Total         : {summary['fs_total']} DA\n"
                f"  ROV Items        : {summary['rov_items_total']} DA "
                f"(ROV={summary['rov_sub_totals']['rov']}, "
                f"Flotteur={summary['rov_sub_totals']['flotteur']}, "
                f"Excellence={summary['rov_sub_totals']['excellence']})\n"
                f"  ROV Contingency  : {summary['rov_contingency_amount']} DA "
                f"(rate={summary['rov_contingency_rate']})\n"
                f"  ROV Total        : {summary['rov_total']} DA\n"
                f"  Grand Total      : {summary['grand_total']} DA\n"
                f"  Secured Amount   : {summary['secured_amount']} DA ({summary['secured_percentage']}%)\n"
                f"  Remaining Amount : {summary['remaining_amount']} DA"
            )
        )

        if options["verify"]:
            all_ok, rows = BudgetXlsxImporter.verify_against_xlsx(season, xlsx_path)
            self.stdout.write("\nExcel Parity Verification (data_only=True):")
            for row in rows:
                status_tag = "OK" if row["match"] else "MISMATCH"
                self.stdout.write(
                    f"  [{status_tag}] {row['metric']}: excel={row['excel']} vs "
                    f"backend={row['backend']} (diff={row['diff']})"
                )
            if not all_ok:
                raise CommandError("One or more computed totals did not match Excel cached values.")
            self.stdout.write(self.style.SUCCESS("All Excel totals matched to the DA."))
