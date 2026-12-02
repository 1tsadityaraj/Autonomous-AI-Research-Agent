"""Academic ReportLab Platypus styles, Unicode-safe font registration, and page templates."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Frame, PageTemplate, Paragraph
from reportlab.platypus.doctemplate import BaseDocTemplate

NAVY = colors.HexColor("#0F172A")
ACCENT = colors.HexColor("#1D4ED8")
SLATE = colors.HexColor("#475569")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
SURFACE = colors.HexColor("#F8FAFC")
SUCCESS = colors.HexColor("#047857")
WARNING = colors.HexColor("#B45309")
DANGER = colors.HexColor("#B91C1C")

_FONTS_INITIALIZED = False
_BASE_FONT = "Helvetica"
_BOLD_FONT = "Helvetica-Bold"
_ITALIC_FONT = "Helvetica-Oblique"


def ensure_unicode_fonts() -> tuple[str, str, str]:
    """Register Unicode-capable TTF fonts when present on the host, falling back safely."""
    global _FONTS_INITIALIZED, _BASE_FONT, _BOLD_FONT, _ITALIC_FONT
    if _FONTS_INITIALIZED:
        return _BASE_FONT, _BOLD_FONT, _ITALIC_FONT

    candidates = [
        (
            "DejaVuSans",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        ),
        (
            "ArialUnicode",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Italic.ttf",
        ),
    ]
    for family, reg, bold, ital in candidates:
        if Path(reg).exists() and Path(bold).exists():
            try:
                pdfmetrics.registerFont(TTFont(f"{family}", reg))
                pdfmetrics.registerFont(TTFont(f"{family}-Bold", bold))
                ital_font = f"{family}-Italic" if Path(ital).exists() else f"{family}"
                if Path(ital).exists():
                    pdfmetrics.registerFont(TTFont(ital_font, ital))
                pdfmetrics.registerFontFamily(
                    family,
                    normal=f"{family}",
                    bold=f"{family}-Bold",
                    italic=ital_font,
                    boldItalic=f"{family}-Bold",
                )
                _BASE_FONT = f"{family}"
                _BOLD_FONT = f"{family}-Bold"
                _ITALIC_FONT = ital_font
                break
            except Exception:
                continue

    _FONTS_INITIALIZED = True
    return _BASE_FONT, _BOLD_FONT, _ITALIC_FONT


def build_academic_styles() -> StyleSheet1:
    """Create consistent academic typography stylesheet."""
    base_font, bold_font, italic_font = ensure_unicode_fonts()
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="CoverBranding",
            fontName=bold_font,
            fontSize=10,
            leading=14,
            textColor=ACCENT,
            spaceAfter=18,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            fontName=bold_font,
            fontSize=24,
            leading=30,
            textColor=NAVY,
            spaceAfter=10,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverSubtitle",
            fontName=italic_font,
            fontSize=12.5,
            leading=18,
            textColor=SLATE,
            spaceAfter=22,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverMeta",
            fontName=base_font,
            fontSize=10,
            leading=15,
            textColor=NAVY,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicH1",
            fontName=bold_font,
            fontSize=15,
            leading=20,
            textColor=ACCENT,
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicH2",
            fontName=bold_font,
            fontSize=11.5,
            leading=16,
            textColor=NAVY,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicBody",
            fontName=base_font,
            fontSize=10,
            leading=14.5,
            textColor=NAVY,
            spaceAfter=8,
            alignment=TA_JUSTIFY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicBullet",
            fontName=base_font,
            fontSize=9.8,
            leading=14,
            textColor=NAVY,
            leftIndent=16,
            bulletIndent=6,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicTableHeader",
            fontName=bold_font,
            fontSize=8.8,
            leading=12,
            textColor=colors.white,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicTableCell",
            fontName=base_font,
            fontSize=8.6,
            leading=12,
            textColor=NAVY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicCaption",
            fontName=italic_font,
            fontSize=8.5,
            leading=11,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceBefore=4,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AcademicReference",
            fontName=base_font,
            fontSize=8.8,
            leading=12.5,
            textColor=SLATE,
            leftIndent=20,
            firstLineIndent=-20,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TOCHeading1",
            fontName=bold_font,
            fontSize=10.5,
            leading=15,
            textColor=NAVY,
            leftIndent=0,
            spaceBefore=3,
            spaceAfter=2,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TOCHeading2",
            fontName=base_font,
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE,
            leftIndent=16,
            spaceAfter=2,
        )
    )
    return styles


class AcademicDocTemplate(BaseDocTemplate):
    """ReportLab multi-pass DocTemplate supporting CoverPage, running headers/footers, and clickable TOC."""

    def __init__(self, filename: object, *, report_title: str, status_label: str, **kwargs: object) -> None:
        super().__init__(filename, pagesize=LETTER, **kwargs)
        self._report_title = report_title[:70] + ("..." if len(report_title) > 70 else "")
        self._status_label = status_label
        self._bookmark_counter = 0

        margin_x = 0.8 * inch
        frame = Frame(
            margin_x,
            0.85 * inch,
            LETTER[0] - 2 * margin_x,
            LETTER[1] - 1.65 * inch,
            id="main_frame",
        )
        cover_frame = Frame(
            margin_x,
            0.85 * inch,
            LETTER[0] - 2 * margin_x,
            LETTER[1] - 1.55 * inch,
            id="cover_frame",
        )
        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame], onPage=self._draw_cover_chrome),
                PageTemplate(id="Body", frames=[frame], onPage=self._draw_body_chrome),
            ]
        )

    @staticmethod
    def _draw_cover_chrome(canvas: object, doc: object) -> None:
        base_font, _, _ = ensure_unicode_fonts()
        canvas.saveState()  # type: ignore[attr-defined]
        canvas.setStrokeColor(ACCENT)  # type: ignore[attr-defined]
        canvas.setLineWidth(3)  # type: ignore[attr-defined]
        canvas.line(0.8 * inch, LETTER[1] - 0.65 * inch, LETTER[0] - 0.8 * inch, LETTER[1] - 0.65 * inch)  # type: ignore[attr-defined]
        canvas.setFont(base_font, 8.5)  # type: ignore[attr-defined]
        canvas.setFillColor(MUTED)  # type: ignore[attr-defined]
        canvas.drawString(0.8 * inch, 0.55 * inch, "Generated by Autonomous AI Research Agent")  # type: ignore[attr-defined]
        canvas.restoreState()  # type: ignore[attr-defined]

    def _draw_body_chrome(self, canvas: object, doc: object) -> None:
        base_font, _, _ = ensure_unicode_fonts()
        canvas.saveState()  # type: ignore[attr-defined]
        # Header
        canvas.setFont(base_font, 8)  # type: ignore[attr-defined]
        canvas.setFillColor(MUTED)  # type: ignore[attr-defined]
        canvas.drawString(0.8 * inch, LETTER[1] - 0.55 * inch, self._report_title)  # type: ignore[attr-defined]
        canvas.drawRightString(LETTER[0] - 0.8 * inch, LETTER[1] - 0.55 * inch, f"Status: {self._status_label}")  # type: ignore[attr-defined]
        canvas.setStrokeColor(BORDER)  # type: ignore[attr-defined]
        canvas.setLineWidth(0.5)  # type: ignore[attr-defined]
        canvas.line(0.8 * inch, LETTER[1] - 0.65 * inch, LETTER[0] - 0.8 * inch, LETTER[1] - 0.65 * inch)  # type: ignore[attr-defined]

        # Footer
        canvas.line(0.8 * inch, 0.65 * inch, LETTER[0] - 0.8 * inch, 0.65 * inch)  # type: ignore[attr-defined]
        canvas.drawString(0.8 * inch, 0.45 * inch, "Autonomous AI Research Agent — Evidence-Verified Report")  # type: ignore[attr-defined]
        canvas.drawRightString(LETTER[0] - 0.8 * inch, 0.45 * inch, f"Page {doc.page}")  # type: ignore[attr-defined,union-attr]
        canvas.restoreState()  # type: ignore[attr-defined]

    def handle_documentBegin(self) -> None:
        """Reset per-pass bookmark counter so multiBuild TOC entries converge cleanly."""
        self._bookmark_counter = 0
        super().handle_documentBegin()

    def afterFlowable(self, flowable: object) -> None:
        """Register TOC entries, PDF bookmarks, and outline entries for section headings."""
        if isinstance(flowable, Paragraph):
            style_name = flowable.style.name
            if style_name in {"AcademicH1", "AcademicH2"}:
                level = 0 if style_name == "AcademicH1" else 1
                text = flowable.getPlainText()
                self._bookmark_counter += 1
                key = f"sec_{self._bookmark_counter}"
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(text, key, level=level, closed=False)
                self.notify("TOCEntry", (level, text, self.page, key))
