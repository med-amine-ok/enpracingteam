"""
Shared ReportLab PDF utilities, UTF-8 font registration, formatting helpers,
and pluggable BaseBomPdfRenderer interface for apps.bom.
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from apps.bom.models import BomDocument, BomExportRenderer

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
DEFAULT_FS_COVER_PATH = IMAGES_DIR / "fs_default_cover.jpg"
DEFAULT_FS_LOGO_PATH = IMAGES_DIR / "fs_default_logo.png"

FONT_REGULAR = "BomSans"
FONT_BOLD = "BomSans-Bold"
FONT_ITALIC = "BomSans-Italic"
FONT_BOLD_ITALIC = "BomSans-BoldItalic"

_FONTS_REGISTERED = False


def register_bom_fonts() -> None:
    """
    Register ReportLab's built-in Bitstream Vera Sans TTF family once per process.
    Provides full UTF-8 coverage (€, Ø, ×, °, ², £, French accents) across Windows,
    macOS, and Linux with zero native OS font dependencies.
    """
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    rl_fonts_dir = Path(os.path.dirname(reportlab.__file__)) / "fonts"
    pdfmetrics.registerFont(TTFont(FONT_REGULAR, str(rl_fonts_dir / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(rl_fonts_dir / "VeraBd.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_ITALIC, str(rl_fonts_dir / "VeraIt.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD_ITALIC, str(rl_fonts_dir / "VeraBI.ttf")))
    registerFontFamily(
        FONT_REGULAR,
        normal=FONT_REGULAR,
        bold=FONT_BOLD,
        italic=FONT_ITALIC,
        boldItalic=FONT_BOLD_ITALIC,
    )
    _FONTS_REGISTERED = True


def safe_xml(text: str | None) -> str:
    """Escape text safely for ReportLab Paragraph XML markup."""
    if not text:
        return ""
    return escape(str(text)).replace("\n", "<br/>")


def fmt_decimal(value: Decimal | None, places: int = 2, *, blank_if_zero: bool = False, dash_if_zero: bool = False) -> str:
    """Format a Decimal with thousands separators and HALF_UP rounding strictly at export time."""
    if value is None:
        return "-" if dash_if_zero else ""
    if value == 0:
        if dash_if_zero:
            return "-"
        if blank_if_zero:
            return ""
    q = Decimal("1") if places == 0 else Decimal("0." + "0" * (places - 1) + "1")
    rounded = value.quantize(q, rounding=ROUND_HALF_UP)
    return f"{rounded:,.{places}f}"


def fmt_qty(value: Decimal | None) -> str:
    """Format quantities cleanly (2 decimals normally, up to 4 if significant non-zero digits exist)."""
    if value is None:
        return ""
    rounded_2 = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if value == rounded_2:
        return f"{rounded_2:,.2f}"
    text = f"{value.normalize():f}"
    return text


def hex_to_color(hex_str: str, fallback: str = "#7FA6D6") -> colors.Color:
    try:
        return colors.HexColor(hex_str or fallback)
    except Exception:
        return colors.HexColor(fallback)


class NumberedDetailCanvas(canvas.Canvas):
    """
    Two-pass ReportLab Canvas that:
      - Keeps physical Page 1 (Cover Page) unnumbered when `skip_first_page=True`.
      - Prints bold-italic `Page {p - 1} of {total - 1}` bottom-left on physical pages 2..N,
        matching BillOfMaterials-r1.pdf (`Page 1 of 13` .. `Page 13 of 13`) identically.
    """

    def __init__(self, *args, skip_first_page: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._skip_first_page = skip_first_page

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        detail_total = max(0, total_pages - 1) if self._skip_first_page else total_pages
        for page_index, state in enumerate(self._saved_page_states, start=1):
            self.__dict__.update(state)
            if not (self._skip_first_page and page_index == 1):
                detail_num = page_index - 1 if self._skip_first_page else page_index
                self._draw_page_footer(detail_num, detail_total)
            super().showPage()
        super().save()

    def _draw_page_footer(self, page_num: int, total_num: int):
        self.saveState()
        self.setFont(FONT_BOLD_ITALIC, 8.5)
        self.setFillColor(colors.HexColor("#111111"))
        self.drawString(20, 14, f"Page {page_num} of {total_num}")
        self.restoreState()


class BaseBomPdfRenderer(ABC):
    """Pluggable interface for BOM PDF renderers."""

    @abstractmethod
    def render(self, bom: BomDocument, *, cover_backdrop: str | None = None) -> bytes:
        """Render a prefetched BomDocument into PDF bytes."""

    def get_filename(self, bom: BomDocument) -> str:
        return f"BillOfMaterials-{bom.revision_label}.pdf"


def get_pdf_renderer(bom: BomDocument) -> BaseBomPdfRenderer:
    """Resolve the appropriate renderer for `bom.template.export_renderer`."""
    from apps.bom.exporters.fs_cost_pdf import FsCostBomPdfRenderer
    from apps.bom.exporters.generic_pdf import GenericBomPdfRenderer

    if bom.template.export_renderer == BomExportRenderer.FS_COST_PDF:
        return FsCostBomPdfRenderer()
    return GenericBomPdfRenderer()
