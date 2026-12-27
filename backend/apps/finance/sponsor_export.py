"""The sponsors as an Excel workbook: one line per sponsor, then the totals, in French, English or Arabic."""

from io import BytesIO

from django.utils import translation
from django.utils.translation import gettext as _
from django.utils.translation import pgettext
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from apps.reporting.exports import safe_row, sheet_name

from .models import SponsorshipStatus, SponsorshipType
from .sponsors import SEVERAL

LANGUAGES = ("fr", "en", "ar")
MONEY = "#,##0.00"
DAY = "yyyy-mm-dd"


def workbook(sponsors, totals, language):
    book = Workbook()
    with translation.override(language):
        sheet = book.active
        sheet.title = sheet_name(_("Sponsors"))
        fill_sponsors(sheet, sponsors)
        fill_totals(book.create_sheet(sheet_name(_("Totals"))), totals)
        for page in book.worksheets:
            page.sheet_view.rightToLeft = translation.get_language_bidi()
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def headings(sheet, names, widths):
    sheet.append(names)
    for cell, width in zip(sheet[sheet.max_row], widths, strict=True):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="11202C")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = width


def who(sponsor):
    member = sponsor.managed_by
    return f"{member.first_name} {member.last_name}" if member else sponsor.managed_by_name


def fill_sponsors(sheet, sponsors):
    columns = [
        (_("Company"), 32), (_("Status"), 16), (_("Type"), 28), (_("Pack"), 14), (_("Amount"), 16),
        (_("Support offered"), 40), (_("Estimated value"), 16), (_("Currency"), 10), (_("Total value"), 16),
        (_("Contact"), 24), (_("Phone"), 18), (_("E-mail"), 30), (_("Confirmed on"), 14), (_("Agreement ends on"), 14),
        (_("Next follow-up"), 14), (_("Person in charge"), 24), (_("Projects"), 28), (_("Remarks and conditions"), 48),
    ]
    headings(sheet, [name for name, _width in columns], [width for _name, width in columns])
    for sponsor in sponsors:
        money, rest = sponsor.amount, sponsor.estimated_value
        total = None if money is None and rest is None else (money or 0) + (rest or 0)
        sheet.append(safe_row([
            sponsor.sponsor_name, str(sponsor.get_status_display()),
            ", ".join(str(SponsorshipType(kind).label) for kind in sponsor.types),
            sponsor.pack.code if sponsor.pack else "", money, sponsor.in_kind_description, rest, sponsor.currency,
            total, sponsor.contact_name, sponsor.contact_phone, sponsor.contact_email, sponsor.confirmed_at,
            sponsor.agreement_ends_at, sponsor.next_follow_up_at, who(sponsor),
            ", ".join(project.name for project in sponsor.projects.all()), sponsor.notes,
        ]))
        line = sheet[sheet.max_row]
        for index in (4, 6, 8):
            line[index].number_format = MONEY
        for index in (12, 13, 14):
            line[index].number_format = DAY
        for index in (5, 17):
            line[index].alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "B2"  # the headings, and the company
    sheet.auto_filter.ref = sheet.dimensions


def fill_totals(sheet, totals):
    def type_name(kind):
        if kind == SEVERAL:
            return _("Several types")
        return str(SponsorshipType(kind).label) if kind else _("Not said")

    def table(title, rows):
        sheet.append([title, _("Sponsors"), _("Currency"), _("Agreed"), _("Of which received"), _("Under discussion")])
        for cell in sheet[sheet.max_row]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="11202C")
        for name, count, amounts in rows:
            # One line per currency; the number of sponsors once.
            for index, amount in enumerate(amounts or [None]):
                sheet.append(safe_row([
                    name if index == 0 else "", count if index == 0 else None,
                    *([amount["currency"], amount["agreed"], amount["in_hand"], amount["expected"]] if amount else [""]),
                ]))
                for cell in sheet[sheet.max_row][3:]:
                    cell.number_format = MONEY
        sheet.append([])

    for letter, width in zip("ABCDEF", (32, 12, 12, 18, 20, 18), strict=True):
        sheet.column_dimensions[letter].width = width
    table(_("Total"), [(_("All"), totals["count"], totals["amounts"])])
    table(_("By pack"), [(row["pack"] or _("Without a pack"), row["count"], row["amounts"]) for row in totals["by_pack"]])
    table(_("By type"), [(type_name(row["type"]), row["count"], row["amounts"]) for row in totals["by_type"]])
    table(_("By status"), [
        (str(SponsorshipStatus(status).label), count, []) for status, count in totals["by_status"].items() if count
    ])
    sheet.append([pgettext("sponsors", "A sponsor with several types is counted in each of them; its value only once.")])
