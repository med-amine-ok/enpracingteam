"""
A made-up budget workbook for the tests, with the layout of the team's real one ("BOM IC + EV").

Every part, supplier and price is invented. The totals are computed here, row by row, and not with
BudgetCalculationService, so that `seed_budget --verify` still compares two separate calculations.
The rows matter: the importer's parity check reads fixed cells (H70, H113, H116-H119, H124-H127).
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment

from apps.finance.services.xlsx_importer import SHEET_NAME

HEADERS = (
    "Catégorie", "Désignation", "Photo", "Description", "Quantité", "Prix unitaire (DA)",
    "Livraison (DA)", "Coût total (DA)", "Fournisseur", "Priorité", "Sponsoring",
)
FS_CATEGORIES = (
    "IC – Moteur",
    "EV – Motorisation",
    "EV – Accumulateur",
    "EV – Sécurité HV",
    "Commun IC + EV – Freinage",
    "Commun IC + EV – Châssis",
    "Commun IC + EV – Direction",
    "Commun IC + EV – Équipement de sécurité du pilote",
)
STATUSES = (
    "Sécurisé (dossier fourni)", "Non sécurisé", "Estimation", "À financer",
    "Sécurisé", "À fabriquer", "Sécuriser", None,
)
FS_ROWS = range(2, 70)
FS_TOTAL_ROW = 70
ROV_TITLE_ROW = 71
ROV_HEADER_ROW = 72
ROV_ROWS = {
    "ROV – Structure": range(73, 99),
    "Flotteur – Capteurs": range(99, 106),
    "Excellence – Prototype": range(106, 112),
}
CONTINGENCY_ROW = 112
ROV_TOTAL_ROW = 113
CENT = Decimal("0.01")


def _write_item(sheet, row: int, category: str) -> tuple[Decimal, Decimal]:
    """Write one invented part; return its total and the secured share of it."""
    quantity = row % 4 + 1
    unit_price = Decimal(1000 + 10 * row) + Decimal(row % 3) / 4
    delivery = Decimal(100 * (row % 2))
    total = quantity * unit_price + delivery
    status = STATUSES[row % len(STATUSES)]
    values = (
        category, f"Sample part {row:03d}", None, "Made-up part for the tests", quantity, unit_price,
        delivery, total, "Sample supplier", "P1" if row % 3 else "P2", status,
    )
    for column, value in enumerate(values, start=1):
        sheet.cell(row, column, value)
    if row % 10 == 0:
        sheet.cell(row, 3, f'=IMAGE("https://example.invalid/part-{row}.png")')
        sheet.cell(row, 2).comment = Comment(f"Sample note {row}", "Tests")
    # The real workbook sums the statuses that start with "Sécurisé": "Sécuriser" is not one of them.
    return total, total if (status or "").startswith("Sécurisé") else Decimal(0)


def write_sample_budget_workbook(path: Path) -> Path:
    book = Workbook()
    sheet = book.active
    sheet.title = SHEET_NAME
    for row in (1, ROV_HEADER_ROW):
        for column, title in enumerate(HEADERS, start=1):
            sheet.cell(row, column, title)

    fs_total = secured = Decimal(0)
    for row in FS_ROWS:
        total, row_secured = _write_item(sheet, row, FS_CATEGORIES[row % len(FS_CATEGORIES)])
        fs_total += total
        secured += row_secured
    sheet.cell(FS_TOTAL_ROW, 1, "Budget total")

    sheet.cell(ROV_TITLE_ROW, 1, "MATE ROV Pioneer (sample)")
    rov_sums = []
    for category, rows in ROV_ROWS.items():
        subtotal = Decimal(0)
        for row in rows:
            total, row_secured = _write_item(sheet, row, category)
            subtotal += total
            secured += row_secured
        rov_sums.append(subtotal)

    contingency = (sum(rov_sums) * 15 / 100).quantize(CENT, ROUND_HALF_UP)
    sheet.cell(CONTINGENCY_ROW, 1, "Imprévus")
    sheet.cell(CONTINGENCY_ROW, 2, "Pièces de rechange et imprévus (15 %)")
    sheet.cell(CONTINGENCY_ROW, 6, "=SUM(H73:H111)*15/100")
    sheet.cell(CONTINGENCY_ROW, 10, "P1")
    sheet.cell(CONTINGENCY_ROW, 11, "Non sécurisé")
    sheet.cell(ROV_TOTAL_ROW, 1, "Budget total MATE ROV")

    rov_total = sum(rov_sums) + contingency
    grand_total = fs_total + rov_total
    totals = {
        "H70": fs_total,
        "H112": contingency,
        "H113": rov_total,
        "H116": rov_sums[0],
        "H117": rov_sums[1],
        "H118": rov_sums[2],
        "H119": contingency,
        "H124": grand_total,
        "H125": secured,
        "H126": grand_total - secured,
        "H127": secured / grand_total,
    }
    for cell, value in totals.items():
        sheet[cell] = value
    book.save(path)
    return path
