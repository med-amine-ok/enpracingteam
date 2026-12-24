"""
UTF-8 (with BOM) CSV exporter for apps.bom, preserving all 4 hierarchy levels,
units, comments, costs, carbon footprints, and review flags for Excel & judging import.
"""
from __future__ import annotations

import csv
from io import StringIO

from apps.bom.models import BomDocument

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_csv_cell(value):
    """SEC-H11: Neutralize Excel/Calc spreadsheet formula injection in exported CSV cells."""
    if isinstance(value, str) and value and value[0] in _FORMULA_PREFIXES:
        return "'" + value
    return value


class _SafeCsvWriter:
    def __init__(self, writer):
        self._writer = writer

    def writerow(self, row):
        self._writer.writerow([_safe_csv_cell(cell) for cell in row])


class BomCsvExporter:
    """Flattened BOM CSV exporter."""

    HEADERS = [
        "Level",
        "Section Code",
        "Section Name",
        "Assembly Code",
        "Assembly Name",
        "ID",
        "Part / Item Name",
        "M/B",
        "P/M/F/T",
        "Comments",
        "Qty",
        "Unit",
        "Currency",
        "Unit Cost",
        "Extended Cost",
        "Cost Comments",
        "Unit Carbon (Kg CO2e)",
        "Extended Carbon (Kg CO2e)",
        "Carbon Comments",
        "Needs Review",
        "Review Note",
    ]

    @classmethod
    def get_filename(cls, bom: BomDocument) -> str:
        return f"BillOfMaterials-{bom.revision_label}.csv"

    @classmethod
    def render(cls, bom: BomDocument) -> bytes:
        buf = StringIO()
        writer = _SafeCsvWriter(csv.writer(buf))
        writer.writerow(cls.HEADERS)

        for sec in bom.sections.all():
            writer.writerow(
                [
                    "SECTION",
                    sec.code,
                    sec.name,
                    "",
                    "",
                    sec.code,
                    sec.name,
                    "",
                    "",
                    "",
                    "",
                    "",
                    bom.currency,
                    "",
                    f"{sec.total_cost:.6f}",
                    "",
                    "",
                    f"{sec.total_carbon_kg:.6f}",
                    "",
                    "",
                    "",
                ]
            )
            for asm in sec.assemblies.all():
                writer.writerow(
                    [
                        "ASSEMBLY",
                        sec.code,
                        sec.name,
                        asm.code,
                        asm.name,
                        f"{sec.code}-{asm.code}",
                        asm.name,
                        "",
                        "",
                        "",
                        "",
                        "",
                        bom.currency,
                        "",
                        f"{asm.total_cost:.6f}",
                        "",
                        "",
                        f"{asm.total_carbon_kg:.6f}",
                        "",
                        "",
                        "",
                    ]
                )
                for line in asm.lines.all():
                    writer.writerow(
                        [
                            "PART",
                            sec.code,
                            sec.name,
                            asm.code,
                            asm.name,
                            line.line_code,
                            line.name,
                            line.make_or_buy,
                            "",
                            line.comments,
                            f"{line.quantity:.4f}",
                            line.unit,
                            bom.currency,
                            f"{line.unit_cost:.6f}" if line.unit_cost is not None else "",
                            f"{line.extended_cost:.6f}",
                            line.cost_comments,
                            f"{line.unit_carbon_kg:.6f}" if line.unit_carbon_kg is not None else "",
                            f"{line.extended_carbon_kg:.6f}",
                            line.carbon_comments,
                            "yes" if line.needs_review else "no",
                            line.review_note,
                        ]
                    )
                    for ci in line.cost_items.all():
                        writer.writerow(
                            [
                                "COST_ITEM",
                                sec.code,
                                sec.name,
                                asm.code,
                                asm.name,
                                ci.item_code,
                                ci.name,
                                "",
                                ci.item_type,
                                ci.comments,
                                f"{ci.quantity:.4f}",
                                ci.unit,
                                bom.currency,
                                f"{ci.unit_cost:.6f}" if ci.unit_cost is not None else "",
                                f"{ci.extended_cost:.6f}",
                                ci.cost_comments,
                                f"{ci.unit_carbon_kg:.6f}" if ci.unit_carbon_kg is not None else "",
                                f"{ci.extended_carbon_kg:.6f}",
                                ci.carbon_comments,
                                "yes" if ci.needs_review else "no",
                                ci.review_note,
                            ]
                        )

        writer.writerow(
            [
                "GRAND_TOTAL",
                "",
                "",
                "",
                "",
                "",
                f"{bom.title} ({bom.revision_label})",
                "",
                "",
                "",
                "",
                "",
                bom.currency,
                "",
                f"{bom.total_cost:.6f}",
                "",
                "",
                f"{bom.total_carbon_kg:.6f}",
                "",
                "",
                "",
            ]
        )
        # UTF-8 with BOM for clean Excel compatibility
        return ("\ufeff" + buf.getvalue()).encode("utf-8")
