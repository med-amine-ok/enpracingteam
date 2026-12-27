import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.bom.services.exceptions import BomValidationError
from apps.bom.services.pdf_import_service import FsBomPdfImportService


class Command(BaseCommand):
    help = (
        "One-time idempotent importer for Formula Student Cost & Carbon BOM PDFs "
        "(imports into target project as a draft r1 BOM without inventing missing values)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "pdf_path",
            type=str,
            help="Path to the Formula Student BillOfMaterials PDF file (e.g. ../documentation/BillOfMaterials-r1.pdf).",
        )
        parser.add_argument(
            "--project-code",
            default="ic-2027",
            help="Target project code (default: ic-2027).",
        )
        parser.add_argument(
            "--bom-code",
            default="ic-2027-bom",
            help="Target BOM slug code (default: ic-2027-bom).",
        )
        parser.add_argument(
            "--title",
            default="Formula Student IC 2027 — Bill of Materials",
            help="Title for the created draft BOM.",
        )
        parser.add_argument(
            "--actor-email",
            default=None,
            help="Optional Member email to attribute as BOM creator (defaults to project manager / FS admin).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse, validate, and produce the full import report without writing to the database.",
        )
        parser.add_argument(
            "--report-json",
            default=None,
            help="Optional path to save the complete JSON import report.",
        )

    def handle(self, *args, **options):
        pdf_file = Path(options["pdf_path"]).resolve()
        if not pdf_file.is_file():
            raise CommandError(f"PDF file not found: {pdf_file}")

        try:
            report = FsBomPdfImportService.import_pdf(
                pdf_path=pdf_file,
                project_code=options["project_code"],
                bom_code=options["bom_code"],
                title=options["title"],
                revision_number=1,
                actor_email=options["actor_email"],
                dry_run=options["dry_run"],
            )
        except BomValidationError as exc:
            raise CommandError(str(exc)) from exc

        if options["report_json"]:
            out_path = Path(options["report_json"]).resolve()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            self.stdout.write(f"Saved detailed JSON report to: {out_path}")

        mode = "DRY-RUN" if report["dry_run"] else "IMPORT"
        c = report["counts"]
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n== BOM PDF {mode} REPORT =="))
        self.stdout.write(
            f"  Project: {report['project_code']} | BOM Code: {report['bom_code']} ({report['revision']}, status={report['status']})"
        )
        self.stdout.write(f"  Extracted Cover Metadata: {report['metadata_extracted']}")
        self.stdout.write(
            f"  Sections:   {c['sections_created']} created, {c['sections_skipped']} skipped\n"
            f"  Assemblies: {c['assemblies_created']} created, {c['assemblies_skipped']} skipped\n"
            f"  Parts:      {c['parts_created']} created, {c['parts_skipped']} skipped\n"
            f"  Cost Items: {c['cost_items_created']} created, {c['cost_items_skipped']} skipped\n"
            f"  Flagged for Review (missing prices / ambiguities): {c['flagged_for_review']}\n"
            f"  Failed Rows: {c['failed']}"
        )

        if report["reconciliation"]:
            rec = report["reconciliation"]
            self.stdout.write(
                f"\n  Reconciliation:\n"
                f"    Computed Grand Total Cost:   {rec['computed_grand_total_cost']} "
                f"(PDF printed: {rec['printed_pdf_grand_total_cost']})\n"
                f"    Computed Grand Total Carbon: {rec['computed_grand_total_carbon_kg']} "
                f"(PDF printed: {rec['printed_pdf_grand_total_carbon_kg']})"
            )

        if report["failed"]:
            self.stdout.write(self.style.WARNING("\n  Failed / Unclassified rows:"))
            for row in report["failed"][:20]:
                self.stdout.write(f"    - Page {row.get('page')}: {row.get('reason')} ({row.get('id') or row.get('raw')})")

        if report["flagged_for_review"]:
            self.stdout.write(
                self.style.WARNING(
                    f"\n  Sample Flagged Rows (showing up to 10 of {len(report['flagged_for_review'])}):"
                )
            )
            for row in report["flagged_for_review"][:10]:
                self.stdout.write(
                    f"    - [{row['row_type']}] {row.get('id')} {row.get('name')}: {'; '.join(row['reasons'])}"
                )

        self.stdout.write(self.style.SUCCESS(f"\nBOM PDF {mode} completed."))
