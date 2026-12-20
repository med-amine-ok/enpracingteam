"""
Formula Student Cost & Carbon BOM PDF Renderer (`export_renderer = "fs_cost_pdf"`).

Faithfully reproduces the structure, Landscape A4 geometry, Cover Page + 9-system summary,
color-coded Assembly banners, 12-column detail table, and `Page 1 of N` numbering of
IMechE Formula Student `BillOfMaterials-r1.pdf`, while fixing:
  - Cover Page readability via default translucent white card (`readable_card`),
    with optional `?cover_backdrop=transparent` presentation-only toggle.
  - Full UTF-8 symbol support (€, Ø, ×, °, m²) via ReportLab Bitstream Vera Sans.
  - Generous numeric column widths eliminating trailing-zero line wrapping.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image as PilImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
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
    DEFAULT_FS_COVER_PATH,
    DEFAULT_FS_LOGO_PATH,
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

PAGE_W, PAGE_H = landscape(A4)  # 841.89 x 595.28 pt
MARGIN_X = 20
MARGIN_TOP = 22
MARGIN_BOTTOM = 30
USABLE_W = PAGE_W - 2 * MARGIN_X  # ~801.89 pt

# 12 columns summing to 800 pt (fits comfortably within ~801.89 pt usable width)
DETAIL_COL_WIDTHS = [
    36,   # 0: System
    66,   # 1: Assembly
    86,   # 2: Part
    22,   # 3: M/B
    70,   # 4: P/M/F/T
    118,  # 5: Comments
    36,   # 6: Qty
    68,   # 7: Cost (per piece)
    78,   # 8: Cost Comments
    68,   # 9: Carbon Footprint (Kg CO2e)
    76,   # 10: Carbon Comments
    76,   # 11: ID
]


def _resolve_file_path(file_field, fallback: Path) -> Path | None:
    if file_field and getattr(file_field, "name", None):
        try:
            path = Path(file_field.path)
            if path.is_file():
                return path
        except Exception:
            pass
    return fallback if fallback.is_file() else None


def _load_aspect_fill_cover(path: Path) -> ImageReader | None:
    """Crop/resize cover image to Landscape A4 aspect ratio so it fills cleanly without distortion."""
    try:
        with PilImage.open(path) as img:
            img = img.convert("RGB")
            target_ratio = PAGE_W / PAGE_H
            w, h = img.size
            src_ratio = w / h
            if src_ratio > target_ratio:
                new_w = int(h * target_ratio)
                left = (w - new_w) // 2
                img = img.crop((left, 0, left + new_w, h))
            else:
                new_h = int(w / target_ratio)
                top = (h - new_h) // 2
                img = img.crop((0, top, w, top + new_h))
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=85)
            buf.seek(0)
            return ImageReader(buf)
    except Exception:
        return None


class FsCostBomPdfRenderer(BaseBomPdfRenderer):
    """IMechE Formula Student Cost & Carbon BOM PDF renderer."""

    def get_filename(self, bom: BomDocument) -> str:
        return f"BillOfMaterials-{bom.revision_label}.pdf"

    def render(self, bom: BomDocument, *, cover_backdrop: str | None = None) -> bytes:
        register_bom_fonts()
        meta = bom.metadata or {}
        backdrop_mode = cover_backdrop or meta.get("cover_backdrop_mode") or "readable_card"
        if backdrop_mode not in ("readable_card", "transparent"):
            backdrop_mode = "readable_card"

        cover_path = _resolve_file_path(bom.cover_image, DEFAULT_FS_COVER_PATH)
        logo_path = _resolve_file_path(bom.competition_logo, DEFAULT_FS_LOGO_PATH)
        cover_reader = _load_aspect_fill_cover(cover_path) if cover_path else None

        sections = list(bom.sections.all())
        buffer = BytesIO()

        def _draw_cover_bg(canv, doc):
            canv.saveState()
            if cover_reader is not None:
                canv.drawImage(cover_reader, 0, 0, width=PAGE_W, height=PAGE_H)
            else:
                canv.setFillColor(colors.HexColor("#1C2430"))
                canv.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

            # Top-right competition logo with clean white badge
            if logo_path is not None:
                try:
                    logo_size = 76
                    lx = PAGE_W - MARGIN_X - logo_size - 8
                    ly = PAGE_H - MARGIN_TOP - logo_size - 4
                    canv.setFillColor(colors.white)
                    canv.roundRect(lx - 4, ly - 4, logo_size + 8, logo_size + 8, 4, fill=1, stroke=0)
                    canv.drawImage(
                        str(logo_path),
                        lx,
                        ly,
                        width=logo_size,
                        height=logo_size,
                        preserveAspectRatio=True,
                        mask="auto",
                    )
                except Exception:
                    pass

            # Presentation-only translucent white backdrop behind cover metadata & summary table
            if backdrop_mode == "readable_card":
                canv.setFillColor(colors.Color(1, 1, 1, alpha=0.87))
                canv.setStrokeColor(colors.Color(0.85, 0.88, 0.92, alpha=0.95))
                canv.setLineWidth(0.8)
                # Top-left metadata card
                canv.roundRect(MARGIN_X + 6, PAGE_H - 122, 430, 92, 6, fill=1, stroke=1)
                # Center executive summary card
                canv.roundRect(MARGIN_X + 70, 88, PAGE_W - 2 * (MARGIN_X + 70), 340, 6, fill=1, stroke=1)

            canv.restoreState()

        def _draw_detail_header(canv, doc):
            # Subtle top-right BOM title & revision header above detail table
            canv.saveState()
            canv.setFont(FONT_ITALIC, 7.5)
            canv.setFillColor(colors.HexColor("#4B5563"))
            header_right = f"{bom.title} ({bom.revision_label}) — Currency: {bom.currency}"
            canv.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 14, header_right)
            canv.restoreState()

        doc = BaseDocTemplate(
            buffer,
            pagesize=(PAGE_W, PAGE_H),
            leftMargin=MARGIN_X,
            rightMargin=MARGIN_X,
            topMargin=MARGIN_TOP,
            bottomMargin=MARGIN_BOTTOM,
            title=f"{bom.title} ({bom.revision_label})",
            author=str(meta.get("team_name") or "ENP Racing Team"),
        )

        cover_frame = Frame(
            MARGIN_X + 14,
            40,
            USABLE_W - 28,
            PAGE_H - 68,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="cover_frame",
        )
        detail_frame = Frame(
            MARGIN_X,
            MARGIN_BOTTOM,
            USABLE_W,
            PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="detail_frame",
        )
        doc.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame], onPage=_draw_cover_bg),
                PageTemplate(id="Detail", frames=[detail_frame], onPage=_draw_detail_header),
            ]
        )

        story = []
        story.extend(self._build_cover_story(bom, sections, backdrop_mode))
        story.append(NextPageTemplate("Detail"))
        story.append(PageBreak())
        story.extend(self._build_detail_story(bom, sections))

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: NumberedDetailCanvas(
                *args, skip_first_page=True, **kwargs
            ),
        )
        return buffer.getvalue()

    def _build_cover_story(self, bom: BomDocument, sections, backdrop_mode: str) -> list:
        meta = bom.metadata or {}
        car_number = str(meta.get("car_number") or "—")
        university = str(meta.get("university") or "National polytechnic school of Algiers")
        team_name = str(meta.get("team_name") or "Enp Racing Team")

        meta_label = ParagraphStyle(
            "CoverMetaLabel",
            fontName=FONT_BOLD,
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#111827"),
        )
        meta_val = ParagraphStyle(
            "CoverMetaVal",
            fontName=FONT_REGULAR,
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#111827"),
        )
        tbl_hdr = ParagraphStyle(
            "CoverTblHdr",
            fontName=FONT_BOLD,
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#111827"),
        )
        tbl_hdr_r = ParagraphStyle("CoverTblHdrR", parent=tbl_hdr, alignment=TA_RIGHT)
        tbl_cell = ParagraphStyle(
            "CoverTblCell",
            fontName=FONT_REGULAR,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#111827"),
        )
        tbl_cell_r = ParagraphStyle("CoverTblCellR", parent=tbl_cell, alignment=TA_RIGHT)
        tbl_total = ParagraphStyle(
            "CoverTblTotal",
            fontName=FONT_BOLD,
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#111827"),
        )
        tbl_total_r = ParagraphStyle("CoverTblTotalR", parent=tbl_total, alignment=TA_RIGHT)

        meta_rows = [
            [Paragraph("Car Number", meta_label), Paragraph(safe_xml(car_number), meta_val)],
            [Paragraph("University", meta_label), Paragraph(safe_xml(university), meta_val)],
            [Paragraph("Team Name", meta_label), Paragraph(safe_xml(team_name), meta_val)],
            [
                Paragraph("Document", meta_label),
                Paragraph(
                    safe_xml(f"{bom.title} ({bom.revision_label}, {bom.currency})"),
                    meta_val,
                ),
            ],
        ]
        meta_table = Table(meta_rows, colWidths=[105, 305], hAlign="LEFT")
        meta_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )

        # Centered 9-System Summary Table
        summary_rows = [
            [
                Paragraph("System", tbl_hdr),
                Paragraph(f"Cost ({safe_xml(bom.currency)})", tbl_hdr_r),
                Paragraph("Carbon Footprint (Kg CO2e)", tbl_hdr_r),
            ]
        ]
        for sec in sections:
            summary_rows.append(
                [
                    Paragraph(safe_xml(sec.name), tbl_cell),
                    Paragraph(fmt_decimal(sec.total_cost, 6, dash_if_zero=True), tbl_cell_r),
                    Paragraph(fmt_decimal(sec.total_carbon_kg, 6, dash_if_zero=True), tbl_cell_r),
                ]
            )
        summary_rows.append(
            [
                Paragraph("GRAND TOTAL", tbl_total),
                Paragraph(fmt_decimal(bom.total_cost, 6, dash_if_zero=False), tbl_total_r),
                Paragraph(fmt_decimal(bom.total_carbon_kg, 6, dash_if_zero=False), tbl_total_r),
            ]
        )

        summary_table = Table(summary_rows, colWidths=[270, 165, 175], hAlign="CENTER")
        summary_style = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor("#111827")),
            ("LINEBELOW", (0, 1), (-1, -2), 0.4, colors.HexColor("#CBD5E1")),
            ("LINEABOVE", (0, -1), (-1, -1), 1.2, colors.HexColor("#111827")),
            ("LINEBELOW", (0, -1), (-1, -1), 1.4, colors.HexColor("#111827")),
        ]
        if backdrop_mode == "readable_card":
            summary_style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")))
            summary_style.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F1F5F9")))
        summary_table.setStyle(TableStyle(summary_style))

        return [
            Spacer(1, 6),
            meta_table,
            Spacer(1, 74),
            summary_table,
        ]

    def _build_detail_story(self, bom: BomDocument, sections) -> list:
        hdr_style = ParagraphStyle(
            "DetailHdr",
            fontName=FONT_BOLD,
            fontSize=7.2,
            leading=9,
            textColor=colors.HexColor("#111827"),
            alignment=TA_LEFT,
        )
        hdr_center = ParagraphStyle("DetailHdrC", parent=hdr_style, alignment=TA_CENTER)
        hdr_right = ParagraphStyle("DetailHdrR", parent=hdr_style, alignment=TA_RIGHT)

        sec_style = ParagraphStyle(
            "SecTitle",
            fontName=FONT_BOLD,
            fontSize=8.5,
            leading=10.5,
            textColor=colors.HexColor("#111827"),
        )
        sec_num = ParagraphStyle("SecNum", parent=sec_style, alignment=TA_RIGHT)

        asm_style = ParagraphStyle(
            "AsmTitle",
            fontName=FONT_BOLD,
            fontSize=7.8,
            leading=9.5,
            textColor=colors.HexColor("#111827"),
        )
        asm_num = ParagraphStyle("AsmNum", parent=asm_style, alignment=TA_RIGHT)

        cell_style = ParagraphStyle(
            "Cell",
            fontName=FONT_REGULAR,
            fontSize=6.8,
            leading=8.5,
            textColor=colors.HexColor("#111827"),
        )
        cell_bold = ParagraphStyle("CellBold", parent=cell_style, fontName=FONT_BOLD)
        cell_center = ParagraphStyle("CellC", parent=cell_style, alignment=TA_CENTER)
        cell_right = ParagraphStyle("CellR", parent=cell_style, alignment=TA_RIGHT)
        cell_id = ParagraphStyle("CellID", parent=cell_style, fontSize=6.4, wordWrap="CJK")

        rows = [
            [
                Paragraph("System", hdr_style),
                Paragraph("Assembly", hdr_style),
                Paragraph("Part", hdr_style),
                Paragraph("M/B", hdr_center),
                Paragraph("P/M/F/T", hdr_style),
                Paragraph("Comments", hdr_style),
                Paragraph("Qty", hdr_right),
                Paragraph("Cost<br/>(per piece)", hdr_right),
                Paragraph("Cost Comments", hdr_style),
                Paragraph("Carbon Footprint<br/>(Kg CO2e)", hdr_right),
                Paragraph("Carbon Comments", hdr_style),
                Paragraph("ID", hdr_style),
            ]
        ]

        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E5E7EB")),
            ("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.HexColor("#111827")),
            ("LINEBELOW", (0, 0), (-1, 0), 1.0, colors.HexColor("#111827")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D1D5DB")),
        ]

        row_idx = 1
        has_any_assembly = False

        for sec in sections:
            # Level 1 System header row
            rows.append(
                [
                    Paragraph(safe_xml(sec.name.upper()), sec_style),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    Paragraph(fmt_decimal(sec.total_cost, 2), sec_num),
                    "",
                    Paragraph(fmt_decimal(sec.total_carbon_kg, 6, blank_if_zero=True), sec_num),
                    "",
                    "",
                ]
            )
            style_cmds.extend(
                [
                    ("SPAN", (0, row_idx), (6, row_idx)),
                    ("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#F3F4F6")),
                    ("LINEABOVE", (0, row_idx), (-1, row_idx), 0.9, colors.HexColor("#111827")),
                    ("LINEBELOW", (0, row_idx), (-1, row_idx), 0.7, colors.HexColor("#374151")),
                    ("TOPPADDING", (0, row_idx), (-1, row_idx), 4),
                    ("BOTTOMPADDING", (0, row_idx), (-1, row_idx), 4),
                ]
            )
            row_idx += 1

            sec_banner_color = hex_to_color(sec.color_hex)

            for asm in sec.assemblies.all():
                has_any_assembly = True
                # Level 2 Assembly colored banner row
                rows.append(
                    [
                        Paragraph(safe_xml(sec.code), asm_style),
                        Paragraph(safe_xml(asm.name), asm_style),
                        "",
                        "",
                        "",
                        "",
                        "",
                        Paragraph(fmt_decimal(asm.total_cost, 2), asm_num),
                        "",
                        Paragraph(fmt_decimal(asm.total_carbon_kg, 6, blank_if_zero=True), asm_num),
                        "",
                        "",
                    ]
                )
                style_cmds.extend(
                    [
                        ("SPAN", (1, row_idx), (6, row_idx)),
                        ("BACKGROUND", (0, row_idx), (-1, row_idx), sec_banner_color),
                        ("LINEABOVE", (0, row_idx), (-1, row_idx), 0.6, colors.HexColor("#374151")),
                        ("LINEBELOW", (0, row_idx), (-1, row_idx), 0.6, colors.HexColor("#374151")),
                    ]
                )
                row_idx += 1

                for line in asm.lines.all():
                    # Level 3 Part row (Bought shows unit_cost; Made keeps col 7 blank so children detail it)
                    if line.make_or_buy == MakeOrBuy.BOUGHT:
                        line_cost_str = fmt_decimal(line.unit_cost, 2) if line.unit_cost is not None else ""
                        line_carbon_str = (
                            fmt_decimal(line.unit_carbon_kg, 6)
                            if line.unit_carbon_kg is not None
                            else ""
                        )
                    else:
                        line_cost_str = ""
                        line_carbon_str = ""

                    rows.append(
                        [
                            "",
                            "",
                            Paragraph(safe_xml(line.name), cell_bold if line.make_or_buy == MakeOrBuy.MADE else cell_style),
                            Paragraph(safe_xml(line.make_or_buy), cell_center),
                            "",
                            Paragraph(safe_xml(line.comments), cell_style),
                            Paragraph(fmt_qty(line.quantity), cell_right),
                            Paragraph(line_cost_str, cell_right),
                            Paragraph(safe_xml(line.cost_comments), cell_style),
                            Paragraph(line_carbon_str, cell_right),
                            Paragraph(safe_xml(line.carbon_comments), cell_style),
                            Paragraph(safe_xml(line.line_code), cell_id),
                        ]
                    )
                    row_idx += 1

                    # Level 4 P/M/F/T breakdown rows under Made ('m') parts
                    for ci in line.cost_items.all():
                        pmft_label = f"<b>{safe_xml(ci.item_type)}</b>&nbsp;&nbsp;{safe_xml(ci.name)}"
                        ci_cost_str = fmt_decimal(ci.unit_cost, 2) if ci.unit_cost is not None else ""
                        ci_carbon_str = (
                            fmt_decimal(ci.unit_carbon_kg, 6)
                            if ci.unit_carbon_kg is not None
                            else ""
                        )
                        rows.append(
                            [
                                "",
                                "",
                                "",
                                "",
                                Paragraph(pmft_label, cell_style),
                                Paragraph(safe_xml(ci.comments), cell_style),
                                Paragraph(fmt_qty(ci.quantity), cell_right),
                                Paragraph(ci_cost_str, cell_right),
                                Paragraph(safe_xml(ci.cost_comments), cell_style),
                                Paragraph(ci_carbon_str, cell_right),
                                Paragraph(safe_xml(ci.carbon_comments), cell_style),
                                Paragraph(safe_xml(ci.item_code), cell_id),
                            ]
                        )
                        style_cmds.append(
                            ("BACKGROUND", (4, row_idx), (-1, row_idx), colors.HexColor("#FAFAFA"))
                        )
                        row_idx += 1

        if not has_any_assembly:
            rows.append(
                [
                    Paragraph("No assemblies or parts have been added to this BOM yet.", cell_style),
                    "", "", "", "", "", "", "", "", "", "", "",
                ]
            )
            style_cmds.append(("SPAN", (0, row_idx), (-1, row_idx)))

        table = LongTable(rows, colWidths=DETAIL_COL_WIDTHS, repeatRows=1, splitByRow=1)
        table.setStyle(TableStyle(style_cmds))
        return [table]
