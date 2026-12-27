"""
Server-side budget calculations (exact Decimal arithmetic, zero floats) and
authenticated private item photo upload/streaming/deletion services for apps.finance.
"""
from __future__ import annotations

import mimetypes
import uuid
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.urls import reverse
from PIL import Image, UnidentifiedImageError

from apps.finance.models import (
    BudgetBlock,
    BudgetBlockCode,
    BudgetItem,
    BudgetPriority,
    BudgetSponsorshipStatus,
    BudgetSubBlock,
    SECURED_BUDGET_STATUSES,
)
from apps.finance.services.plan_purchases import figures, with_purchases
from apps.task_management.models import Season

ZERO = Decimal("0.00")
TWO_DP = Decimal("0.01")
FOUR_DP = Decimal("0.0001")
TEN_DP = Decimal("0.0000000001")

ALLOWED_IMAGE_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}

EXT_TO_MIME: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

ROV_SUB_BLOCK_ORDER = (
    BudgetSubBlock.ROV,
    BudgetSubBlock.FLOTTEUR,
    BudgetSubBlock.EXCELLENCE,
)


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _fmt_money(value: Decimal) -> str:
    return f"{_q2(value):.2f}"


def _fmt_ratio(value: Decimal) -> str:
    return f"{value.quantize(TEN_DP, rounding=ROUND_HALF_UP):.10f}"


def _fmt_pct(ratio: Decimal) -> str:
    return f"{(ratio * Decimal('100')).quantize(TWO_DP, rounding=ROUND_HALF_UP):.2f}"


def _is_secured_status(status: str) -> bool:
    """Replicates Excel H125 `SUMIFS(..., "Sécurisé*")` via normalized status enum."""
    return status in SECURED_BUDGET_STATUSES


class BudgetCalculationService:
    """Live server-side rollup engine replicating every total of the team's budget sheet, for one season's plan."""

    @staticmethod
    def compute_summary(season: Season | None, allowed_block_ids: set[int] | None = None) -> dict:
        blocks_qs = BudgetBlock.objects.filter(season=season).select_related("project").order_by("position", "id")
        items_qs = BudgetItem.objects.filter(block__season=season).select_related("block", "project").order_by(
            "block__position", "position", "id"
        )
        if allowed_block_ids is not None:
            blocks_qs = blocks_qs.filter(pk__in=allowed_block_ids)
            items_qs = items_qs.filter(block_id__in=allowed_block_ids)
        blocks = list(blocks_qs)
        items = list(with_purchases(items_qs))

        items_by_block: dict[int, list[BudgetItem]] = defaultdict(list)
        proj_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
        proj_secured: dict[str, Decimal] = defaultdict(lambda: ZERO)
        proj_counts: dict[str, int] = defaultdict(int)
        proj_meta: dict[str, tuple[int | None, str]] = {}
        for item in items:
            items_by_block[item.block_id].append(item)

        blocks_payload: dict[str, dict] = {}
        blocks_list: list[dict] = []

        grand_total = ZERO
        secured_amount = ZERO
        ordered_amount = ZERO
        paid_amount = ZERO
        over_count = 0
        status_totals: dict[str, Decimal] = {c: ZERO for c in BudgetSponsorshipStatus.values}
        status_counts: dict[str, int] = {c: 0 for c in BudgetSponsorshipStatus.values}
        priority_totals: dict[str, Decimal] = {c: ZERO for c in BudgetPriority.values}
        priority_counts: dict[str, int] = {c: 0 for c in BudgetPriority.values}

        fs_total = ZERO
        rov_items_total = ZERO
        rov_contingency_rate = Decimal(
            str(getattr(settings, "BUDGET_DEFAULT_ROV_CONTINGENCY_RATE", Decimal("0.15")))
        )
        rov_contingency_amount = ZERO
        rov_total = ZERO
        rov_sub_totals: dict[str, Decimal] = {
            BudgetSubBlock.ROV: ZERO,
            BudgetSubBlock.FLOTTEUR: ZERO,
            BudgetSubBlock.EXCELLENCE: ZERO,
            "contingency": ZERO,
        }

        for block in blocks:
            b_items = items_by_block.get(block.id, [])
            b_items_sum = ZERO
            b_secured = ZERO
            b_ordered = ZERO
            b_paid = ZERO
            sub_sums: dict[str, Decimal] = defaultdict(lambda: ZERO)
            sub_counts: dict[str, int] = defaultdict(int)

            for it in b_items:
                line_total = BudgetItem.compute_total(it.quantity, it.unit_price, it.delivery_fee)
                b_items_sum += line_total
                spent = figures(it)
                b_ordered += spent["ordered"]
                b_paid += spent["paid"]
                over_count += spent["left"] < 0
                if it.sub_block:
                    sub_sums[it.sub_block] += line_total
                    sub_counts[it.sub_block] += 1
                if _is_secured_status(it.status):
                    b_secured += line_total
                if it.status in status_totals:
                    status_totals[it.status] += line_total
                    status_counts[it.status] += 1
                if it.priority in priority_totals:
                    priority_totals[it.priority] += line_total
                    priority_counts[it.priority] += 1
                p_id = it.project_id or block.project_id
                p_project = it.project if it.project_id else block.project
                # A project may have no code.
                p_code = (p_project.code or str(p_id)) if p_project is not None else "unassigned"
                p_name = (
                    it.project.name
                    if it.project_id
                    else (block.project.name if block.project_id else "Unassigned")
                )
                proj_meta[p_code] = (p_id, p_name)
                proj_totals[p_code] += line_total
                proj_counts[p_code] += 1
                if _is_secured_status(it.status):
                    proj_secured[p_code] += line_total

            b_items_sum = _q2(b_items_sum)
            rate = Decimal(str(block.contingency_rate))
            contingency_amount = _q2(b_items_sum * rate) if rate > 0 else ZERO
            b_total = _q2(b_items_sum + contingency_amount)

            # Replicates Excel H125 range H73:H112 (includes contingency row if its status is secured)
            if contingency_amount > 0 and _is_secured_status(block.contingency_status):
                b_secured += contingency_amount

            b_secured = _q2(b_secured)
            b_remaining = _q2(b_total - b_secured)
            b_ratio = (b_secured / b_total) if b_total > 0 else Decimal("0")

            contingency_line = None
            if rate > 0:
                rate_pct_display = (rate * Decimal("100")).normalize()
                label = block.contingency_label or (
                    f"Pièces de rechange et imprévus ({rate_pct_display:f} %)"
                )
                contingency_line = {
                    "is_computed": True,
                    "block": block.code,
                    "category": block.contingency_category or "Imprévus",
                    "name": label,
                    "description": block.contingency_description,
                    "quantity": "1.00",
                    "unit_price": _fmt_money(contingency_amount),
                    "delivery_fee": "0.00",
                    "total_cost": _fmt_money(contingency_amount),
                    "supplier": "Estimation",
                    "priority": block.contingency_priority,
                    "status": block.contingency_status,
                    "status_label": str(BudgetSponsorshipStatus(block.contingency_status).label),
                    "rate": f"{rate.quantize(FOUR_DP):.4f}",
                    "rate_percentage": _fmt_pct(rate),
                }

            sub_blocks_out: list[dict] = []
            if block.code == BudgetBlockCode.MATE_ROV or sub_sums:
                ordered_keys = list(ROV_SUB_BLOCK_ORDER)
                for extra_k in sub_sums:
                    if extra_k not in ordered_keys:
                        ordered_keys.append(extra_k)
                for sk in ordered_keys:
                    if block.code == BudgetBlockCode.MATE_ROV or sk in sub_sums:
                        label = (
                            str(BudgetSubBlock(sk).label)
                            if sk in BudgetSubBlock.values
                            else sk
                        )
                        sub_blocks_out.append(
                            {
                                "code": sk,
                                "label": label,
                                "item_count": sub_counts.get(sk, 0),
                                "total": _fmt_money(sub_sums.get(sk, ZERO)),
                            }
                        )
                if rate > 0:
                    sub_blocks_out.append(
                        {
                            "code": "contingency",
                            "label": f"Imprévus ({(rate * Decimal('100')).normalize():f} %)",
                            "item_count": 0,
                            "total": _fmt_money(contingency_amount),
                        }
                    )

            block_entry = {
                "code": block.code,
                "name": block.name,
                "subtitle": block.subtitle,
                "project_id": block.project_id,
                "project_code": block.project.code if block.project_id else None,
                "position": block.position,
                "item_count": len(b_items),
                "items_total": _fmt_money(b_items_sum),
                "contingency_rate": f"{rate.quantize(FOUR_DP):.4f}",
                "contingency_amount": _fmt_money(contingency_amount),
                "contingency_line": contingency_line,
                "total": _fmt_money(b_total),
                "secured_amount": _fmt_money(b_secured),
                "remaining_amount": _fmt_money(b_remaining),
                "ordered_amount": _fmt_money(b_ordered),
                "paid_amount": _fmt_money(b_paid),
                "left_amount": _fmt_money(b_total - b_ordered - b_paid),
                "secured_ratio": _fmt_ratio(b_ratio),
                "secured_percentage": _fmt_pct(b_ratio),
                "sub_blocks": sub_blocks_out,
                "notes": block.notes,
            }
            blocks_payload[block.code] = block_entry
            blocks_list.append(block_entry)

            grand_total += b_total
            secured_amount += b_secured
            ordered_amount += b_ordered
            paid_amount += b_paid

            if block.code == BudgetBlockCode.FS_IC_EV:
                fs_total = b_total
            elif block.code == BudgetBlockCode.MATE_ROV:
                rov_items_total = b_items_sum
                rov_contingency_rate = rate
                rov_contingency_amount = contingency_amount
                rov_total = b_total
                rov_sub_totals = {
                    BudgetSubBlock.ROV: _q2(sub_sums.get(BudgetSubBlock.ROV, ZERO)),
                    BudgetSubBlock.FLOTTEUR: _q2(sub_sums.get(BudgetSubBlock.FLOTTEUR, ZERO)),
                    BudgetSubBlock.EXCELLENCE: _q2(sub_sums.get(BudgetSubBlock.EXCELLENCE, ZERO)),
                    "contingency": contingency_amount,
                }

        grand_total = _q2(grand_total)
        secured_amount = _q2(secured_amount)
        remaining_amount = _q2(grand_total - secured_amount)
        secured_ratio = (secured_amount / grand_total) if grand_total > 0 else Decimal("0")

        return {
            "currency": "DA",
            "item_count": len(items),
            "fs_total": _fmt_money(fs_total),
            "rov_items_total": _fmt_money(rov_items_total),
            "rov_contingency_rate": f"{rov_contingency_rate.quantize(FOUR_DP):.4f}",
            "rov_contingency_amount": _fmt_money(rov_contingency_amount),
            "rov_total": _fmt_money(rov_total),
            "rov_sub_totals": {k: _fmt_money(v) for k, v in rov_sub_totals.items()},
            "grand_total": _fmt_money(grand_total),
            "secured_amount": _fmt_money(secured_amount),
            "remaining_amount": _fmt_money(remaining_amount),
            "ordered_amount": _fmt_money(ordered_amount),
            "paid_amount": _fmt_money(paid_amount),
            "left_amount": _fmt_money(grand_total - ordered_amount - paid_amount),
            "over_count": over_count,
            "secured_ratio": _fmt_ratio(secured_ratio),
            "secured_percentage": _fmt_pct(secured_ratio),
            "blocks": blocks_list,
            "blocks_by_code": blocks_payload,
            "by_status": [
                {
                    "status": code,
                    "label": str(label),
                    "is_secured": _is_secured_status(code),
                    "count": status_counts[code],
                    "total": _fmt_money(status_totals[code]),
                }
                for code, label in BudgetSponsorshipStatus.choices
            ],
            "by_priority": [
                {
                    "priority": code,
                    "count": priority_counts[code],
                    "total": _fmt_money(priority_totals[code]),
                }
                for code, _ in BudgetPriority.choices
            ],
            "by_project": [
                {
                    "project_id": proj_meta[pcode][0],
                    "project_code": pcode,
                    "project_name": proj_meta[pcode][1],
                    "item_count": proj_counts[pcode],
                    "items_total": _fmt_money(proj_totals[pcode]),
                    "secured_amount": _fmt_money(proj_secured[pcode]),
                }
                for pcode in sorted(proj_meta.keys())
            ],
        }


class BudgetPhotoService:
    """Upload validation, private storage management, and authenticated URL building for BudgetItem photos."""

    @staticmethod
    def max_upload_bytes() -> int:
        return int(getattr(settings, "BUDGET_ITEM_PHOTO_MAX_BYTES", 5 * 1024 * 1024))

    @staticmethod
    def resolve_photo_url(item: BudgetItem, request=None) -> str | None:
        """
        Private Media Invariant (SEC-07): stored local files (`photo_path`) are ALWAYS exposed
        through the authenticated streaming endpoint `/api/finance/plan/items/<pk>/photo/`,
        never via a public `/media/` path. External `photo_url` is returned as fallback.
        """
        if item.photo_path:
            api_path = reverse("finance-plan-item-photo", kwargs={"pk": item.pk})
            return request.build_absolute_uri(api_path) if request is not None else api_path
        if item.photo_url:
            return item.photo_url
        return None

    @staticmethod
    def open_stored_photo(item: BudgetItem) -> tuple[object, str] | None:
        """Safely open `item.photo_path` from Django storage with its validated MIME type."""
        if not item.photo_path or ".." in item.photo_path or item.photo_path.startswith(("/", "\\")):
            return None
        if not default_storage.exists(item.photo_path):
            return None
        low = item.photo_path.lower()
        mime = next((m for ext, m in EXT_TO_MIME.items() if low.endswith(ext)), None)
        if mime is None:
            mime = mimetypes.guess_type(item.photo_path)[0] or "application/octet-stream"
        return default_storage.open(item.photo_path, "rb"), mime

    @classmethod
    def validate_image_bytes(cls, raw_bytes: bytes) -> tuple[str, str]:
        """Validate byte size (<= 5 MB) and actual image format (JPEG/PNG/WEBP via Pillow)."""
        max_bytes = cls.max_upload_bytes()
        if not raw_bytes:
            raise ValidationError({"file": ["Uploaded image file is empty."]})
        if len(raw_bytes) > max_bytes:
            raise ValidationError(
                {"file": [f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."]}
            )
        try:
            with Image.open(BytesIO(raw_bytes)) as img:
                fmt = (img.format or "").upper()
                img.verify()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise ValidationError(
                {"file": ["Invalid or corrupted image file. Allowed types: JPEG, PNG, WEBP."]}
            ) from exc

        if fmt not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError(
                {"file": [f"Unsupported image format '{fmt}'. Allowed types: JPEG, PNG, WEBP."]}
            )
        return ALLOWED_IMAGE_FORMATS[fmt]

    @classmethod
    def save_photo_bytes(cls, item: BudgetItem, raw_bytes: bytes) -> BudgetItem:
        ext, _ = cls.validate_image_bytes(raw_bytes)
        old_path = item.photo_path

        rel_path = f"budget/items/item_{item.pk}_{uuid.uuid4().hex[:10]}{ext}"
        saved_path = default_storage.save(rel_path, ContentFile(raw_bytes))

        item.photo_path = saved_path
        item.save(update_fields=["photo_path", "updated_at"])

        if old_path and old_path != saved_path:
            try:
                if default_storage.exists(old_path):
                    default_storage.delete(old_path)
            except Exception:
                pass
        return item

    @classmethod
    def upload_photo(cls, item: BudgetItem, uploaded_file) -> BudgetItem:
        if uploaded_file is None:
            raise ValidationError({"file": ["No image file provided."]})
        max_bytes = cls.max_upload_bytes()
        if getattr(uploaded_file, "size", None) and uploaded_file.size > max_bytes:
            raise ValidationError(
                {"file": [f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."]}
            )
        raw_bytes = uploaded_file.read(max_bytes + 1)
        return cls.save_photo_bytes(item, raw_bytes)

    @staticmethod
    def delete_photo(item: BudgetItem) -> BudgetItem:
        old_path = item.photo_path
        item.photo_path = None
        item.save(update_fields=["photo_path", "updated_at"])
        if old_path:
            try:
                if default_storage.exists(old_path):
                    default_storage.delete(old_path)
            except Exception:
                pass
        return item
