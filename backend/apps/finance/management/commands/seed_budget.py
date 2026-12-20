"""
Idempotent management command seeding the 2027 Detailed Budget from the XLSX workbook.

Usage:
    python manage.py seed_budget
    python manage.py seed_budget --xlsx /path/to/workbook.xlsx --verify
"""
from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from apps.finance.services.budget_service import BudgetCalculationService
from apps.finance.services.xlsx_importer import BudgetXlsxImporter, DEFAULT_XLSX_PATH


class Command(BaseCommand):
    help = (
        "Idempotently seed BudgetBlock and BudgetItem rows from the 2027 ENP Racing Team "
        "detailed budget XLSX ('BOM IC + EV'). Safe to re-run."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--xlsx",
            default=str(DEFAULT_XLSX_PATH),
            help="Path to the source XLSX workbook.",
        )
        parser.add_argument(
            "--verify",
            action="store_true",
            help="Compare computed totals against Excel cached values (data_only=True) after seeding.",
        )

    def handle(self, *args, **options):
        xlsx_path = options["xlsx"]
        try:
            report = BudgetXlsxImporter.import_from_xlsx(xlsx_path)
        except Exception as exc:
            raise CommandError(f"Budget XLSX import failed: {exc}") from exc

        summary = BudgetCalculationService.compute_summary()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded budget from {xlsx_path}\n"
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
            all_ok, rows = BudgetXlsxImporter.verify_against_xlsx(xlsx_path)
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
