"""ReportLab PDF renderer for SME business intelligence reports."""

import html
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY


def _escape(text: str) -> str:
    """Escape <, >, & so ReportLab's Paragraph parser doesn't choke on LLM output."""
    return html.escape(text or "", quote=False)


SECTION_TITLES = {
    "executive_summary": "1. Executive Summary",
    "company_overview": "2. Company Overview",
    "financial_analysis": "3. Financial Analysis",
    "reputation_and_reviews": "4. Reputation & Reviews",
    "competitive_landscape": "5. Competitive Landscape",
    "red_flags_and_risks": "6. Red Flags & Risks",
    "online_visibility": "7. Online Visibility & GEO Score",
    "recommendations": "8. Recommendations",
}

SECTION_ORDER = list(SECTION_TITLES.keys())

# Colours
RED_BG = colors.HexColor("#FFEBEE")
WHITE_BG = colors.white
ACCENT_BLUE = colors.HexColor("#1565C0")
ACCENT_RED = colors.HexColor("#C62828")
LIGHT_GREY = colors.HexColor("#F5F5F5")
MID_GREY = colors.HexColor("#BDBDBD")
DARK_GREY = colors.HexColor("#424242")


def _build_styles():
    """Return a dict of named ParagraphStyles."""
    base = getSampleStyleSheet()

    styles = {}

    styles["title"] = ParagraphStyle(
        "ReportTitle",
        parent=base["Title"],
        fontSize=28,
        leading=34,
        textColor=ACCENT_BLUE,
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    styles["subtitle"] = ParagraphStyle(
        "ReportSubtitle",
        parent=base["Normal"],
        fontSize=14,
        leading=18,
        textColor=DARK_GREY,
        alignment=TA_CENTER,
        spaceAfter=6,
    )
    styles["meta"] = ParagraphStyle(
        "ReportMeta",
        parent=base["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.grey,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    styles["section_heading"] = ParagraphStyle(
        "SectionHeading",
        parent=base["Heading1"],
        fontSize=14,
        leading=18,
        textColor=ACCENT_BLUE,
        spaceBefore=16,
        spaceAfter=6,
        borderPad=4,
    )
    styles["section_heading_red"] = ParagraphStyle(
        "SectionHeadingRed",
        parent=base["Heading1"],
        fontSize=14,
        leading=18,
        textColor=ACCENT_RED,
        spaceBefore=16,
        spaceAfter=6,
        borderPad=4,
    )
    styles["body"] = ParagraphStyle(
        "ReportBody",
        parent=base["Normal"],
        fontSize=10,
        leading=15,
        textColor=DARK_GREY,
        alignment=TA_JUSTIFY,
        spaceAfter=8,
    )
    styles["citation_heading"] = ParagraphStyle(
        "CitationHeading",
        parent=base["Heading2"],
        fontSize=12,
        leading=16,
        textColor=ACCENT_BLUE,
        spaceBefore=12,
        spaceAfter=6,
    )
    styles["citation_item"] = ParagraphStyle(
        "CitationItem",
        parent=base["Normal"],
        fontSize=9,
        leading=13,
        textColor=DARK_GREY,
        leftIndent=12,
        spaceAfter=4,
    )
    styles["placeholder"] = ParagraphStyle(
        "Placeholder",
        parent=base["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.grey,
        alignment=TA_LEFT,
        spaceAfter=8,
    )

    return styles


def _page_number_footer(canvas, doc):
    """Draw page number in footer on every page."""
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    page_num_text = f"Page {doc.page}"
    canvas.drawCentredString(A4[0] / 2, 1.5 * cm, page_num_text)
    canvas.restoreState()


def _title_page(report_data: dict, styles: dict) -> list:
    """Build the title page flowables."""
    company_name = report_data.get("company_name", "Unknown Company")
    ssm_number = report_data.get("ssm_number")
    generated_at = report_data.get("generated_at", "")

    # Format date for display
    display_date = generated_at[:10] if generated_at else "N/A"

    story = []
    story.append(Spacer(1, 4 * cm))
    story.append(Paragraph(_escape(company_name), styles["title"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("Business Intelligence Report", styles["subtitle"]))
    story.append(Spacer(1, 1 * cm))
    story.append(HRFlowable(width="60%", thickness=2, color=ACCENT_BLUE, spaceAfter=12))

    meta_lines = [f"Generated: {_escape(display_date)}"]
    if ssm_number:
        meta_lines.append(f"SSM Registration: {_escape(str(ssm_number))}")

    for line in meta_lines:
        story.append(Paragraph(line, styles["meta"]))

    story.append(Spacer(1, 1 * cm))

    legend_data = [
        ["Background Colour", "Meaning"],
        ["White", "Standard section"],
        ["Red", "Red Flags & Risks section — always highlighted"],
    ]
    legend_table = Table(legend_data, colWidths=[5 * cm, 10 * cm])
    legend_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 2), (-1, 2), RED_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, MID_GREY),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(legend_table)
    story.append(PageBreak())
    return story


def _build_section(key: str, title: str, content: str, styles: dict) -> list:
    """
    Build a section as a multi-row Table.

    Each row holds one flowable (heading, divider, paragraph). ReportLab can
    split a multi-row table across pages at row boundaries — a single-cell
    Table cannot, which previously crashed on any section taller than one
    page. Background colour and border still apply uniformly across rows.
    """
    is_red_flags = key == "red_flags_and_risks"

    if is_red_flags:
        bg_color = RED_BG
        heading_style = styles["section_heading_red"]
    else:
        bg_color = WHITE_BG
        heading_style = styles["section_heading"]

    text = content if content else "No data available for this section."
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [text]

    p_style = styles["placeholder"] if not content else styles["body"]

    rows = [
        [Paragraph(_escape(title), heading_style)],
        [HRFlowable(
            width="100%",
            thickness=0.5,
            color=ACCENT_RED if is_red_flags else ACCENT_BLUE,
            spaceAfter=6,
        )],
    ]
    for para in paragraphs:
        clean = _escape(para.replace("\n", " "))
        rows.append([Paragraph(clean, p_style)])

    table = Table(rows, colWidths=[16.5 * cm], splitByRow=1)
    last = len(rows) - 1
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_color),
        ("BOX", (0, 0), (-1, -1), 0.5, MID_GREY),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        # Tight inter-row padding — Paragraph styles already carry spaceAfter.
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        # Extra space at very top and very bottom of the section block.
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, last), (-1, last), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return [table, Spacer(1, 0.4 * cm)]


def _citations_section(citations: list, styles: dict) -> list:
    """Build the citations section flowables."""
    story = []
    story.append(Paragraph("References & Citations", styles["citation_heading"]))
    story.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT_BLUE, spaceAfter=6))

    if not citations:
        story.append(Paragraph("No citations recorded.", styles["placeholder"]))
        return story

    for cite in citations:
        cid = cite.get("id", "?")
        title = cite.get("title", "") or "Untitled"
        url = cite.get("url", "")
        quote = cite.get("quote", "")

        # Escape each field individually so we can still use literal <br/> separators.
        lines = [f"[{_escape(str(cid))}] {_escape(title)}"]
        if url:
            lines.append(f"URL: {_escape(url)}")
        if quote:
            snippet = quote[:200] + ("…" if len(quote) > 200 else "")
            lines.append(f'"{_escape(snippet)}"')

        story.append(Paragraph("<br/>".join(lines), styles["citation_item"]))

    return story


def render_pdf(report_data: dict, output_path: Path) -> None:
    """Render the business intelligence report to a PDF file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=2.5 * cm,
        leftMargin=2.5 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )

    styles = _build_styles()
    story = []

    # Title page
    story.extend(_title_page(report_data, styles))

    # Content sections
    report_sections = report_data.get("report_sections", {}) or {}

    for key in SECTION_ORDER:
        title = SECTION_TITLES[key]
        content = report_sections.get(key, "")
        story.extend(_build_section(key, title, content, styles))

    # Citations
    story.append(PageBreak())
    citations = report_data.get("citations", []) or []
    story.extend(_citations_section(citations, styles))

    doc.build(story, onFirstPage=_page_number_footer, onLaterPages=_page_number_footer)
