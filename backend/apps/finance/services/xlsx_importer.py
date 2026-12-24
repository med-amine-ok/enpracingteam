"""
Idempotent XLSX importer and Excel-parity verifier for the ENP Racing Team 2027
Detailed Budget workbook ("BOM IC + EV").

Reads the sheet twice with openpyxl:
  - `data_only=False`: extracts `=IMAGE("url")` formulas, contingency rate formula,
    and all cell comments (`cell.comment`).
  - `data_only=True`: reads numeric values and cached totals strictly for parity checks.
Never imports `Coût total` or recap values; all totals are computed server-side.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import openpyxl
from django.conf import settings
from django.db import transaction

from apps.finance.models import (
    BudgetBlock,
    BudgetBlockCode,
    BudgetItem,
    BudgetPriority,
    BudgetSubBlock,
)
from apps.finance.services.budget_service import BudgetCalculationService
from apps.finance.services.status_normalizer import normalize_sponsorship_status
from apps.projects.models import Project

SHEET_NAME = "BOM IC + EV"
IMAGE_URL_RE = re.compile(r'IMAGE\("([^"]+)"\)')
CONTINGENCY_PCT_RE = re.compile(r"\*\s*(\d+(?:\.\d+)?)\s*/\s*100")


def default_xlsx_path() -> Path:
    """The team's workbook (settings.BUDGET_XLSX_PATH). It is never committed, so it may be absent."""
    return Path(settings.BUDGET_XLSX_PATH)


@dataclass
class ImportReport:
    blocks_created: int = 0
    blocks_updated: int = 0
    items_created: int = 0
    items_updated: int = 0
    items_skipped: int = 0
    photos_extracted: int = 0
    comments_imported: int = 0
    contingency_rate: Decimal = Decimal("0.1500")
    fs_items: int = 0
    rov_items: int = 0
    warnings: list[str] = field(default_factory=list)


def _clean_str(val) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _to_decimal(val, default: Decimal = Decimal("0.00")) -> Decimal:
    if val is None or str(val).strip() == "":
        return default
    return Decimal(str(val).strip())


def _extract_photo_url(raw_formula) -> str | None:
    if not raw_formula:
        return None
    m = IMAGE_URL_RE.search(str(raw_formula))
    return m.group(1).strip() if m else None


def _extract_row_comments(ws, row_idx: int) -> str:
    comments: list[str] = []
    for col_idx in range(1, 12):
        cm = ws.cell(row_idx, col_idx).comment
        if cm and cm.text and cm.text.strip():
            text = cm.text.strip()
            if text not in comments:
                comments.append(text)
    return "\n".join(comments)


def _infer_rov_sub_block(category: str, row_idx: int) -> str:
    upper = category.upper()
    if upper.startswith("ROV"):
        return BudgetSubBlock.ROV
    if upper.startswith("FLOTTEUR"):
        return BudgetSubBlock.FLOTTEUR
    if upper.startswith("EXCELLENCE"):
        return BudgetSubBlock.EXCELLENCE
    if 73 <= row_idx <= 98:
        return BudgetSubBlock.ROV
    if 99 <= row_idx <= 105:
        return BudgetSubBlock.FLOTTEUR
    return BudgetSubBlock.EXCELLENCE


def _parse_contingency_rate(formula_str) -> Decimal:
    default_rate = Decimal(
        str(getattr(settings, "BUDGET_DEFAULT_ROV_CONTINGENCY_RATE", Decimal("0.15")))
    )
    if not formula_str:
        return default_rate.quantize(Decimal("0.0001"))
    m = CONTINGENCY_PCT_RE.search(str(formula_str))
    if m:
        return (Decimal(m.group(1)) / Decimal("100")).quantize(Decimal("0.0001"))
    return default_rate.quantize(Decimal("0.0001"))


def _projects_by_code() -> dict[str, Project]:
    return {
        p.code: p
        for p in Project.objects.filter(code__in=["fs-2027", "ic-2027", "ev-2027", "rov-2027"])
    }


def _block_specs(projects_by_code: dict[str, Project]) -> dict[str, dict]:
    """The two budget blocks, with the values that do not come from the workbook."""
    return {
        BudgetBlockCode.FS_IC_EV: {
            "name": "Formula Student IC + EV",
            "subtitle": "ENP Racing Team 2027 — Formula Student IC + EV",
            "project": projects_by_code.get("fs-2027"),
            "position": 1,
            "contingency_rate": Decimal("0.0000"),
            "contingency_category": "",
            "contingency_label": "",
            "contingency_description": "",
        },
        BudgetBlockCode.MATE_ROV: {
            "name": "MATE ROV Pioneer",
            "subtitle": "MATE ROV Pioneer",
            "project": projects_by_code.get("rov-2027"),
            "position": 2,
            "contingency_rate": _parse_contingency_rate(None),
            "contingency_category": "Imprévus",
        },
    }


class BudgetXlsxImporter:
    """Idempotent reader/seeder for the ENP Racing Team 2027 budget spreadsheet."""

    @staticmethod
    @transaction.atomic
    def create_empty_blocks() -> int:
        """
        Without the workbook: create the missing budget blocks, with no item, so that the planner can be
        filled by hand (the API has no way to create a block). Existing blocks and items are not touched.
        Returns the number of blocks created.
        """
        return sum(
            BudgetBlock.objects.get_or_create(code=code, defaults=defaults)[1]
            for code, defaults in _block_specs(_projects_by_code()).items()
        )

    @classmethod
    @transaction.atomic
    def import_from_xlsx(cls, xlsx_path: str | Path | None = None) -> ImportReport:
        path = Path(xlsx_path) if xlsx_path else default_xlsx_path()
        if not path.exists():
            raise FileNotFoundError(f"Budget XLSX not found: {path}")

        wb_f = openpyxl.load_workbook(path, data_only=False)
        wb_v = openpyxl.load_workbook(path, data_only=True)
        if SHEET_NAME not in wb_f.sheetnames:
            raise ValueError(f"Sheet '{SHEET_NAME}' not found in {path.name} ({wb_f.sheetnames})")

        ws_f = wb_f[SHEET_NAME]
        ws_v = wb_v[SHEET_NAME]

        report = ImportReport()

        header_comment = _extract_row_comments(ws_f, 1)
        if header_comment:
            report.comments_imported += 1

        rov_title_row = None
        rov_header_row = None
        fs_total_row = None
        rov_total_row = None
        contingency_row = None

        for r in range(2, ws_f.max_row + 1):
            a_val = _clean_str(ws_f.cell(r, 1).value)
            b_val = _clean_str(ws_f.cell(r, 2).value)
            a_low = a_val.lower()
            if fs_total_row is None and a_low == "budget total":
                fs_total_row = r
            elif rov_title_row is None and "mate rov" in a_low and not b_val:
                rov_title_row = r
            elif rov_title_row is not None and rov_header_row is None and a_low == "catégorie":
                rov_header_row = r
            elif rov_header_row is not None and a_low == "imprévus":
                contingency_row = r
            elif rov_header_row is not None and a_low.startswith("budget total mate rov"):
                rov_total_row = r
                break

        if not all((fs_total_row, rov_header_row, rov_total_row)):
            raise ValueError(
                f"Unexpected sheet layout: fs_total={fs_total_row}, "
                f"rov_header={rov_header_row}, rov_total={rov_total_row}"
            )

        rov_rate = Decimal(
            str(getattr(settings, "BUDGET_DEFAULT_ROV_CONTINGENCY_RATE", Decimal("0.15")))
        ).quantize(Decimal("0.0001"))
        cont_category = "Imprévus"
        cont_label = "Pièces de rechange et imprévus (15 %)"
        cont_desc = ""
        cont_prio = BudgetPriority.P1
        cont_status = normalize_sponsorship_status("Non sécurisé")[0]
        if contingency_row:
            rov_rate = _parse_contingency_rate(ws_f.cell(contingency_row, 6).value)
            cont_category = _clean_str(ws_f.cell(contingency_row, 1).value) or cont_category
            cont_label = _clean_str(ws_f.cell(contingency_row, 2).value) or cont_label
            cont_desc = _clean_str(ws_f.cell(contingency_row, 4).value)
            p_raw = _clean_str(ws_f.cell(contingency_row, 10).value).upper()
            if p_raw in BudgetPriority.values:
                cont_prio = p_raw
            cont_status, _ = normalize_sponsorship_status(ws_f.cell(contingency_row, 11).value)
        report.contingency_rate = rov_rate

        projects_by_code = _projects_by_code()
        fs_project = projects_by_code.get("fs-2027")
        ic_project = projects_by_code.get("ic-2027")
        ev_project = projects_by_code.get("ev-2027")
        rov_project = projects_by_code.get("rov-2027")

        block_specs = _block_specs(projects_by_code)
        block_specs[BudgetBlockCode.FS_IC_EV]["notes"] = header_comment
        block_specs[BudgetBlockCode.MATE_ROV].update(
            contingency_rate=rov_rate,
            contingency_category=cont_category,
            contingency_label=cont_label,
            contingency_description=cont_desc,
            contingency_priority=cont_prio,
            contingency_status=cont_status,
        )
        if rov_title_row:
            block_specs[BudgetBlockCode.MATE_ROV]["subtitle"] = _clean_str(ws_f.cell(rov_title_row, 1).value)

        blocks: dict[str, BudgetBlock] = {}
        for code, defaults in block_specs.items():
            blk, created = BudgetBlock.objects.update_or_create(code=code, defaults=defaults)
            blocks[code] = blk
            if created:
                report.blocks_created += 1
            else:
                report.blocks_updated += 1

        def _resolve_item_project(block_code: str, category: str) -> Project | None:
            if block_code == BudgetBlockCode.MATE_ROV:
                return rov_project
            up = category.upper()
            if up.startswith("IC –") or up.startswith("IC -") or up == "IC":
                return ic_project or fs_project
            if up.startswith("EV –") or up.startswith("EV -") or up == "EV":
                return ev_project or fs_project
            return fs_project

        def _upsert_row(block: BudgetBlock, row_idx: int, pos: int, sub_block: str):
            category = _clean_str(ws_f.cell(row_idx, 1).value)
            name = _clean_str(ws_f.cell(row_idx, 2).value)
            if not category and not name:
                report.items_skipped += 1
                return

            photo_url = _extract_photo_url(ws_f.cell(row_idx, 3).value)
            if photo_url:
                report.photos_extracted += 1

            description = _clean_str(ws_f.cell(row_idx, 4).value)
            quantity = _to_decimal(ws_v.cell(row_idx, 5).value, Decimal("1.00"))
            unit_price = _to_decimal(ws_v.cell(row_idx, 6).value, Decimal("0.00"))
            delivery_fee = _to_decimal(ws_v.cell(row_idx, 7).value, Decimal("0.00"))
            supplier = _clean_str(ws_f.cell(row_idx, 9).value)
            priority_raw = _clean_str(ws_f.cell(row_idx, 10).value).upper()
            priority = (
                priority_raw if priority_raw in BudgetPriority.values else BudgetPriority.P1
            )
            status, status_raw = normalize_sponsorship_status(ws_f.cell(row_idx, 11).value)
            notes = _extract_row_comments(ws_f, row_idx)
            if notes:
                report.comments_imported += 1

            # Preserve existing uploaded/cached `photo_path` and `supplier_ref` on idempotent re-run
            defaults = {
                "project": _resolve_item_project(block.code, category),
                "sub_block": sub_block,
                "position": pos,
                "category": category,
                "name": name,
                "description": description,
                "quantity": quantity,
                "unit_price": unit_price,
                "delivery_fee": delivery_fee,
                "supplier": supplier,
                "priority": priority,
                "status": status,
                "status_raw": status_raw,
                "photo_url": photo_url,
                "notes": notes,
            }
            obj, created = BudgetItem.objects.get_or_create(
                block=block,
                source_row=row_idx,
                defaults=defaults,
            )
            if created:
                report.items_created += 1
            else:
                for k, v in defaults.items():
                    setattr(obj, k, v)
                obj.save()
                report.items_updated += 1

        # Block A: FS IC+EV items (rows 2 .. fs_total_row - 1)
        fs_pos = 0
        for r in range(2, fs_total_row):
            if not _clean_str(ws_f.cell(r, 2).value):
                report.items_skipped += 1
                continue
            fs_pos += 1
            _upsert_row(blocks[BudgetBlockCode.FS_IC_EV], r, fs_pos, BudgetSubBlock.NONE)
        report.fs_items = fs_pos

        # Block B: MATE ROV items (rows rov_header_row + 1 .. contingency_row - 1)
        rov_end = contingency_row if contingency_row else rov_total_row
        rov_pos = 0
        for r in range(rov_header_row + 1, rov_end):
            if not _clean_str(ws_f.cell(r, 2).value):
                report.items_skipped += 1
                continue
            rov_pos += 1
            cat = _clean_str(ws_f.cell(r, 1).value)
            sub = _infer_rov_sub_block(cat, r)
            _upsert_row(blocks[BudgetBlockCode.MATE_ROV], r, rov_pos, sub)
        report.rov_items = rov_pos

        return report

    @staticmethod
    def verify_against_xlsx(xlsx_path: str | Path | None = None) -> tuple[bool, list[dict]]:
        """
        Compare live backend computed summary against Excel cached values (`data_only=True`):
        H70, H113, H116-H119, H124, H125, H126, H127.
        """
        path = Path(xlsx_path) if xlsx_path else default_xlsx_path()
        wb_v = openpyxl.load_workbook(path, data_only=True)
        ws_v = wb_v[SHEET_NAME]
        summary = BudgetCalculationService.compute_summary()

        def _dec(val) -> Decimal:
            return Decimal(str(val))

        checks = [
            ("FS Total (H70)", "H70", _dec(ws_v["H70"].value), _dec(summary["fs_total"]), Decimal("0.01")),
            (
                "ROV Sub-total: ROV (H116)",
                "H116",
                _dec(ws_v["H116"].value),
                _dec(summary["rov_sub_totals"]["rov"]),
                Decimal("0.01"),
            ),
            (
                "ROV Sub-total: Flotteur (H117)",
                "H117",
                _dec(ws_v["H117"].value),
                _dec(summary["rov_sub_totals"]["flotteur"]),
                Decimal("0.01"),
            ),
            (
                "ROV Sub-total: Excellence (H118)",
                "H118",
                _dec(ws_v["H118"].value),
                _dec(summary["rov_sub_totals"]["excellence"]),
                Decimal("0.01"),
            ),
            (
                "ROV Contingency 15% (H119)",
                "H119",
                _dec(ws_v["H119"].value),
                _dec(summary["rov_sub_totals"]["contingency"]),
                Decimal("0.01"),
            ),
            ("ROV Total (H113)", "H113", _dec(ws_v["H113"].value), _dec(summary["rov_total"]), Decimal("0.01")),
            ("Grand Total (H124)", "H124", _dec(ws_v["H124"].value), _dec(summary["grand_total"]), Decimal("0.01")),
            ("Secured Amount (H125)", "H125", _dec(ws_v["H125"].value), _dec(summary["secured_amount"]), Decimal("0.01")),
            ("Remaining to Fund (H126)", "H126", _dec(ws_v["H126"].value), _dec(summary["remaining_amount"]), Decimal("0.01")),
            (
                "Secured Ratio (H127)",
                "H127",
                _dec(ws_v["H127"].value),
                _dec(summary["secured_ratio"]),
                Decimal("0.0000001"),
            ),
        ]

        rows: list[dict] = []
        all_ok = True
        for label, cell, excel_val, backend_val, tol in checks:
            diff = abs(backend_val - excel_val)
            ok = (diff == 0) if tol == Decimal("0.01") else (diff <= tol)
            if not ok:
                all_ok = False
            rows.append(
                {
                    "metric": label,
                    "cell": cell,
                    "excel": str(excel_val),
                    "backend": str(backend_val),
                    "diff": str(diff),
                    "match": ok,
                }
            )
        return all_ok, rows
