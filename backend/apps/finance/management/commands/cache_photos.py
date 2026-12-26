"""
Optional maintenance command to download remote `photo_url`s into private local/S3
storage (`photo_path`) with timeout + retries. Skips failures and never blocks seeding.
"""
from __future__ import annotations

import time
import urllib.error
import urllib.request

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db.models import Q

from apps.finance.models import BudgetItem
from apps.finance.services.budget_service import BudgetPhotoService

USER_AGENT = "ENP-Racing-ERP-PhotoCache/1.0 (+https://enpracing.team)"


def _download_with_retries(url: str, *, timeout: float, retries: int, max_bytes: int) -> bytes:
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ValueError(f"Remote file exceeds {max_bytes} bytes")
                return data
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(str(last_exc))


class Command(BaseCommand):
    help = (
        "Download remote BudgetItem photo_url images to private storage (`photo_path`) with "
        "timeout + retries. Skips failures gracefully without blocking."
    )

    def add_arguments(self, parser):
        parser.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout in seconds.")
        parser.add_argument("--retries", type=int, default=2, help="Number of retries on failure.")
        parser.add_argument(
            "--force",
            action="store_true",
            help="Re-download even if `photo_path` is already populated.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="Optional max number of items to process (0 = all).",
        )

    def handle(self, *args, **options):
        timeout: float = options["timeout"]
        retries: int = options["retries"]
        force: bool = options["force"]
        limit: int = options["limit"]
        max_bytes = BudgetPhotoService.max_upload_bytes()

        qs = BudgetItem.objects.filter(photo_url__isnull=False).exclude(photo_url="")
        if not force:
            qs = qs.filter(Q(photo_path__isnull=True) | Q(photo_path=""))
        qs = qs.order_by("block__season_id", "block__position", "position", "id")
        if limit > 0:
            qs = qs[:limit]

        items = list(qs)
        cached = 0
        skipped = 0
        failed: list[tuple[int, str, str]] = []

        for item in items:
            try:
                raw = _download_with_retries(
                    item.photo_url,
                    timeout=timeout,
                    retries=retries,
                    max_bytes=max_bytes,
                )
                BudgetPhotoService.save_photo_bytes(item, raw)
                cached += 1
            except (RuntimeError, ValidationError, Exception) as exc:
                skipped += 1
                failed.append((item.pk, item.name, str(exc)))

        self.stdout.write(
            self.style.SUCCESS(
                f"cache_photos complete: processed={len(items)}, cached={cached}, skipped={skipped}"
            )
        )
        for pk, name, err in failed[:15]:
            self.stdout.write(self.style.WARNING(f"  skipped item #{pk} ({name}): {err}"))
        if len(failed) > 15:
            self.stdout.write(self.style.WARNING(f"  ... and {len(failed) - 15} more skipped."))
