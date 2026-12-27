"""
Idempotent scheduled command to dispatch deliverable deadline reminders (J-3, J-1)
and overdue warnings (assigned members, then once the leaders and the project manager) using Africa/Algiers dates.

Usage:
    python manage.py send_deliverable_alerts
    python manage.py send_deliverable_alerts --dry-run
    python manage.py send_deliverable_alerts --date 2026-12-10
"""
from __future__ import annotations

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.communication.alerts import run_deliverable_alerts


class Command(BaseCommand):
    help = (
        "Send deduplicated deadline reminders (REMINDER_DAYS_BEFORE) and overdue "
        "warnings for active deliverables (timezone: Africa/Algiers)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Evaluate alerts without creating notifications or sending e-mails.",
        )
        parser.add_argument(
            "--date",
            default=None,
            help="Optional reference date override (YYYY-MM-DD) for deterministic runs.",
        )

    def handle(self, *args, **options):
        ref_date = None
        if options["date"]:
            try:
                ref_date = date.fromisoformat(options["date"])
            except ValueError as exc:
                raise CommandError("Invalid --date format. Expected YYYY-MM-DD.") from exc

        stats = run_deliverable_alerts(today=ref_date, dry_run=bool(options["dry_run"]))
        mode = "DRY-RUN" if stats["dry_run"] else "SENT"
        self.stdout.write(
            self.style.SUCCESS(
                f"send_deliverable_alerts [{mode}] date={stats['reference_date']} ({stats['timezone']}): "
                f"reminders={stats['reminders_queued']}, late_warnings={stats['late_warnings_queued']}, "
                f"leaders={stats['leaders_told']}, "
                f"email_retries={stats['email_retries_queued']}, skipped_dedupe={stats['skipped_dedupe']}, "
                f"skipped_max={stats['skipped_max_warnings']}, skipped_unassigned={stats['skipped_no_assignee']}"
            )
        )
