"""
Generic Technical / Project BOM PDF Renderer (`export_renderer = "generic_pdf"`).

Designed for ROV, complementary competitions, and club projects whose layouts are
not bound to Formula Student's 9-system format. Dynamically hides disabled template
columns (e.g. Carbon Footprint, P/M/F/T, or Make/Buy) cleanly.
"""
from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    LongTable,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from apps.bom.exporters.base import (
    FONT_BOLD,
    FONT_ITALIC,
    FONT_REGULAR,
    BaseBomPdfRenderer,
    NumberedDetailCanvas,
    fmt_decimal,
    fmt_qty,
    hex_to_color,
    register_bom_fonts,
    safe_xml,
)
from apps.bom.models import BomDocument, MakeOrBuy

PAGE_W, PAGE_H = landscape(A4)
MARGIN_X = 24
MARGIN_TOP = 26
MARGIN_BOTTOM = 30
USABLE_W = PAGE_W - 2 * MARGIN_X


class GenericBomPdfRenderer(BaseBomPdfRenderer):
    """Flexible branded Landscape A4 PDF renderer for non-FS projects."""

    def get_filename(self, bom: BomDocument) -> str:
        return f"{bom.code}-{bom.revision_label}.pdf"

    def render(self, bom: BomDocument, *, cover_backdrop: str | None = None) -> bytes:
        register_bom_fonts()
        tpl = bom.template
        sections = list(bom.sections.all())
        buffer = BytesIO()

        def _draw_header(canv, doc):
            canv.saveState()
            canv.setFont(FONT_ITALIC, 7.5)
            canv.setFillColor(colors.HexColor("#4B5563"))
            canv.drawRightString(
                PAGE_W - MARGIN_X,
                PAGE_H - 16,
                f"{bom.project.name} — {bom.title} ({bom.revision_label}, {bom.currency})",
            )
            canv.restoreState()

        doc = BaseDocTemplate(
            buffer,
            pagesize=(PAGE_W, PAGE_H),
            leftMargin=MARGIN_X,
            rightMargin=MARGIN_X,
            topMargin=MARGIN_TOP,
            bottomMargin=MARGIN_BOTTOM,
            title=f"{bom.title} ({bom.revision_label})",
        )
        frame = Frame(
            MARGIN_X,
            MARGIN_BOTTOM,
            USABLE_W,
            PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="main_frame",
        )
        doc.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[frame]),
                PageTemplate(id="Detail", frames=[frame], onPage=_draw_header),
            ]
        )

        story = []
        if tpl.enable_cover_page:
            story.extend(self._build_cover(bom, sections))
            story.append(NextPageTemplate("Detail"))
            story.append(PageBreak())
        story.extend(self._build_detail_table(bom, sections))

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: NumberedDetailCanvas(
                *args, skip_first_page=tpl.enable_cover_page, **kwargs
            ),
        )
        return buffer.getvalue()

    def _build_cover(self, bom: BomDocument, sections) -> list:
        tpl = bom.template
        title_style = ParagraphStyle(
            "GenTitle", fontName=FONT_BOLD, fontSize=20, leading=26, textColor=colors.HexColor("#0F172A")
        )
        sub_style = ParagraphStyle(
            "GenSub", fontName=FONT_REGULAR, fontSize=11, leading=16, textColor=colors.HexColor("#334155")
        )
        hdr = ParagraphStyle("GenHdr", fontName=FONT_BOLD, fontSize=9.5, textColor=colors.white)
        hdr_r = ParagraphStyle("GenHdrR", parent=hdr, alignment=TA_RIGHT)
        cell = ParagraphStyle("GenCell", fontName=FONT_REGULAR, fontSize=9.5, textColor=colors.HexColor("#0F172A"))
        cell_r = ParagraphStyle("GenCellR", parent=cell, alignment=TA_RIGHT)
        tot = ParagraphStyle("GenTot", fontName=FONT_BOLD, fontSize=10, textColor=colors.HexColor("#0F172A"))
        tot_r = ParagraphStyle("GenTotR", parent=tot, alignment=TA_RIGHT)

        headers = [Paragraph("Section", hdr), Paragraph(f"Total Cost ({safe_xml(bom.currency)})", hdr_r)]
        widths = [430, 160]
        if tpl.enable_carbon_footprint:
            headers.append(Paragraph("Carbon (Kg CO2e)", hdr_r))
            widths = [330, 140, 140]

        rows = [headers]
        for sec in sections:
            r = [
                Paragraph(safe_xml(f"{sec.code} — {sec.name}"), cell),
                Paragraph(fmt_decimal(sec.total_cost, 2), cell_r),
            ]
            if tpl.enable_carbon_footprint:
                r.append(Paragraph(fmt_decimal(sec.total_carbon_kg, 6, dash_if_zero=True), cell_r))
            rows.append(r)

        tot_row = [Paragraph("GRAND TOTAL", tot), Paragraph(fmt_decimal(bom.total_cost, 2), tot_r)]
        if tpl.enable_carbon_footprint:
            tot_row.append(Paragraph(fmt_decimal(bom.total_carbon_kg, 6), tot_r))
        rows.append(tot_row)

        table = Table(rows, colWidths=widths, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E2E8F0")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )

        return [
            Spacer(1, 20),
            Paragraph(safe_xml(bom.title), title_style),
            Spacer(1, 6),
            Paragraph(
                safe_xml(
                    f"Project: {bom.project.name}  |  Revision: {bom.revision_label}  |  "
                    f"Status: {bom.get_status_display()}  |  Currency: {bom.currency}"
                ),
                sub_style,
            ),
            Spacer(1, 28),
            table,
        ]

    def _build_detail_table(self, bom: BomDocument, sections) -> list:
        tpl = bom.template
        show_mb = tpl.enable_make_buy
        show_carbon = tpl.enable_carbon_footprint

        hdr = ParagraphStyle("GH", fontName=FONT_BOLD, fontSize=7.5, leading=9.5, textColor=colors.white)
        hdr_r = ParagraphStyle("GHR", parent=hdr, alignment=TA_RIGHT)
        hdr_c = ParagraphStyle("GHC", parent=hdr, alignment=TA_CENTER)
        cell = ParagraphStyle("GC", fontName=FONT_REGULAR, fontSize=7.2, leading=9, textColor=colors.HexColor("#0F172A"))
        cell_b = ParagraphStyle("GCB", parent=cell, fontName=FONT_BOLD)
        cell_r = ParagraphStyle("GCR", parent=cell, alignment=TA_RIGHT)
        cell_c = ParagraphStyle("GCC", parent=cell, alignment=TA_CENTER)

        col_defs: list[tuple[str, float, ParagraphStyle]] = [
            ("ID", 76, hdr),
            ("Part / Item", 165, hdr),
        ]
        if show_mb:
            col_defs.append(("M/B", 28, hdr_c))
        col_defs.extend(
            [
                ("Comments / Specs", 180, hdr),
                ("Qty", 42, hdr_r),
                ("Unit", 36, hdr_c),
                (f"Unit Cost ({bom.currency})", 72, hdr_r),
                (f"Extended ({bom.currency})", 76, hdr_r),
            ]
        )
        if show_carbon:
            col_defs.append(("Carbon (Kg CO2e)", 76, hdr_r))

        total_defined = sum(w for _, w, _ in col_defs)
        scale = USABLE_W / total_defined
        col_widths = [w * scale for _, w, _ in col_defs]
        ncols = len(col_defs)

        rows = [[Paragraph(safe_xml(title), st) for title, _, st in col_defs]]
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
        row_idx = 1

        for sec in sections:
            sec_row = [""] * ncols
            sec_row[0] = Paragraph(safe_xml(f"{sec.code} — {sec.name.upper()}"), cell_b)
            ext_col = ncols - 2 if show_carbon else ncols - 1
            sec_row[ext_col] = Paragraph(fmt_decimal(sec.total_cost, 2), ParagraphStyle("SecR", parent=cell_b, alignment=TA_RIGHT))
            if show_carbon:
                sec_row[ncols - 1] = Paragraph(fmt_decimal(sec.total_carbon_kg, 6, blank_if_zero=True), ParagraphStyle("SecCR", parent=cell_b, alignment=TA_RIGHT))
            rows.append(sec_row)
            style_cmds.extend(
                [
                    ("SPAN", (0, row_idx), (ext_col - 1, row_idx)),
                    ("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#E2E8F0")),
                ]
            )
            row_idx += 1

            for asm in sec.assemblies.all():
                asm_row = [""] * ncols
                asm_row[0] = Paragraph(safe_xml(f"{sec.code}-{asm.code}  {asm.name}"), cell_b)
                asm_row[ext_col] = Paragraph(fmt_decimal(asm.total_cost, 2), ParagraphStyle("AsmR", parent=cell_b, alignment=TA_RIGHT))
                if show_carbon:
                    asm_row[ncols - 1] = Paragraph(fmt_decimal(asm.total_carbon_kg, 6, blank_if_zero=True), ParagraphStyle("AsmCR", parent=cell_b, alignment=TA_RIGHT))
                rows.append(asm_row)
                style_cmds.extend(
                    [
                        ("SPAN", (0, row_idx), (ext_col - 1, row_idx)),
                        ("BACKGROUND", (0, row_idx), (-1, row_idx), hex_to_color(sec.color_hex)),
                    ]
                )
                row_idx += 1

                for line in asm.lines.all():
                    r = [
                        Paragraph(safe_xml(line.line_code), cell),
                        Paragraph(safe_xml(line.name), cell_b if line.make_or_buy == MakeOrBuy.MADE else cell),
                    ]
                    if show_mb:
                        r.append(Paragraph(safe_xml(line.make_or_buy), cell_c))
                    r.extend(
                        [
                            Paragraph(safe_xml(line.comments), cell),
                            Paragraph(fmt_qty(line.quantity), cell_r),
                            Paragraph(safe_xml(line.unit), cell_c),
                            Paragraph(fmt_decimal(line.unit_cost, 2) if line.unit_cost is not None else "", cell_r),
                            Paragraph(fmt_decimal(line.extended_cost, 2), cell_r),
                        ]
                    )
                    if show_carbon:
                        r.append(Paragraph(fmt_decimal(line.extended_carbon_kg, 6, blank_if_zero=True), cell_r))
                    rows.append(r)
                    row_idx += 1

                    if tpl.enable_pmft_breakdown:
                        for ci in line.cost_items.all():
                            cr = [
                                Paragraph(safe_xml(ci.item_code), cell),
                                Paragraph(f"&nbsp;&nbsp;[{safe_xml(ci.item_type)}] {safe_xml(ci.name)}", cell),
                            ]
                            if show_mb:
                                cr.append("")
                            cr.extend(
                                [
                                    Paragraph(safe_xml(ci.comments), cell),
                                    Paragraph(fmt_qty(ci.quantity), cell_r),
                                    Paragraph(safe_xml(ci.unit), cell_c),
                                    Paragraph(fmt_decimal(ci.unit_cost, 2) if ci.unit_cost is not None else "", cell_r),
                                    Paragraph(fmt_decimal(ci.extended_cost, 2), cell_r),
                                ]
                            )
                            if show_carbon:
                                cr.append(Paragraph(fmt_decimal(ci.extended_carbon_kg, 6, blank_if_zero=True), cell_r))
                            rows.append(cr)
                            style_cmds.append(("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#F8FAFC")))
                            row_idx += 1

        table = LongTable(rows, colWidths=col_widths, repeatRows=1, splitByRow=1)
        table.setStyle(TableStyle(style_cmds))
        return [table]
