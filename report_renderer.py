"""
report_renderer.py
Renders the DDR JSON into a professional PDF report with images.
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, HRFlowable, PageBreak, KeepTogether
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from datetime import datetime
import os


# ─── Color Palette ────────────────────────────────────────────────────────────
DARK_BLUE   = colors.HexColor("#1A2B4A")
MED_BLUE    = colors.HexColor("#2E5FA3")
LIGHT_BLUE  = colors.HexColor("#EAF1FB")
ACCENT      = colors.HexColor("#E87722")
RED         = colors.HexColor("#C0392B")
ORANGE      = colors.HexColor("#E67E22")
GREEN       = colors.HexColor("#27AE60")
GREY_TEXT   = colors.HexColor("#555555")
LIGHT_GREY  = colors.HexColor("#F5F5F5")
WHITE       = colors.white


def severity_color(level: str):
    level = level.lower()
    if "high"   in level: return RED
    if "medium" in level: return ORANGE
    if "low"    in level: return GREEN
    return GREY_TEXT


def priority_color(priority: str):
    p = priority.lower()
    if "immediate" in p: return RED
    if "short"     in p: return ORANGE
    return GREEN


def build_styles():
    base = getSampleStyleSheet()
    styles = {}

    styles["title"] = ParagraphStyle(
        "DDRTitle", parent=base["Normal"],
        fontSize=26, textColor=WHITE, fontName="Helvetica-Bold",
        alignment=TA_CENTER, spaceAfter=4
    )
    styles["subtitle"] = ParagraphStyle(
        "DDRSubtitle", parent=base["Normal"],
        fontSize=11, textColor=colors.HexColor("#BBCCEE"),
        alignment=TA_CENTER, spaceAfter=2
    )
    styles["section_header"] = ParagraphStyle(
        "SectionHeader", parent=base["Normal"],
        fontSize=13, textColor=WHITE, fontName="Helvetica-Bold",
        alignment=TA_LEFT, spaceAfter=6, spaceBefore=4,
        leftIndent=0
    )
    styles["area_header"] = ParagraphStyle(
        "AreaHeader", parent=base["Normal"],
        fontSize=11, textColor=DARK_BLUE, fontName="Helvetica-Bold",
        spaceAfter=4, spaceBefore=8
    )
    styles["body"] = ParagraphStyle(
        "DDRBody", parent=base["Normal"],
        fontSize=9.5, textColor=GREY_TEXT,
        leading=14, spaceAfter=4, alignment=TA_JUSTIFY
    )
    styles["bullet"] = ParagraphStyle(
        "DDRBullet", parent=base["Normal"],
        fontSize=9.5, textColor=GREY_TEXT,
        leading=14, leftIndent=14, spaceAfter=3,
        bulletIndent=4
    )
    styles["caption"] = ParagraphStyle(
        "Caption", parent=base["Normal"],
        fontSize=8, textColor=GREY_TEXT,
        alignment=TA_CENTER, spaceAfter=6, fontName="Helvetica-Oblique"
    )
    styles["label"] = ParagraphStyle(
        "Label", parent=base["Normal"],
        fontSize=9, textColor=MED_BLUE, fontName="Helvetica-Bold",
        spaceAfter=2
    )
    styles["note"] = ParagraphStyle(
        "Note", parent=base["Normal"],
        fontSize=9, textColor=GREY_TEXT, fontName="Helvetica-Oblique",
        leading=13, spaceAfter=3, leftIndent=8
    )
    return styles


def section_table(title: str, styles: dict):
    """Blue header bar for each section."""
    data = [[Paragraph(f"  {title}", styles["section_header"])]]
    t = Table(data, colWidths=[17 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DARK_BLUE),
        ("ROWPADDING", (0, 0), (-1, -1), 7),
        ("BOX", (0, 0), (-1, -1), 0.5, MED_BLUE),
    ]))
    return t


def render_image_block(image_path: str, caption: str, styles: dict, max_w=14, max_h=9):
    """Return image + caption flowables, or a placeholder if image missing."""
    elements = []
    if image_path and os.path.exists(image_path):
        try:
            img = RLImage(image_path)
            iw, ih = img.imageWidth, img.imageHeight
            scale = min((max_w * cm) / iw, (max_h * cm) / ih, 1.0)
            img.drawWidth  = iw * scale
            img.drawHeight = ih * scale
            elements.append(img)
            elements.append(Paragraph(caption, styles["caption"]))
        except Exception as e:
            elements.append(Paragraph(f"[Image load error: {e}]", styles["note"]))
    else:
        elements.append(Paragraph("📷  Image Not Available", styles["note"]))
    elements.append(Spacer(1, 6))
    return elements


def render_ddr_pdf(ddr: dict, image_map: dict, output_path: str,
                   report_title: str = "Detailed Diagnostic Report (DDR)"):
    """
    Render the full DDR PDF.

    Args:
        ddr        : merged DDR dict from llm_engine
        image_map  : combined {IMG_X: metadata} from both documents
        output_path: where to save the PDF
        report_title: title shown on cover
    """
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm,  bottomMargin=2*cm
    )
    styles = build_styles()
    story  = []

    # ── Cover Header ────────────────────────────────────────────────────────
    cover_data = [[
        Paragraph(report_title, styles["title"]),
        Paragraph(f"Generated on {datetime.now().strftime('%B %d, %Y')}", styles["subtitle"]),
        Paragraph("Confidential – Prepared for Client Review", styles["subtitle"]),
    ]]
    cover_table = Table([[cover_data[0][0]], [cover_data[0][1]], [cover_data[0][2]]],
                        colWidths=[17*cm])
    cover_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0), (-1,-1), DARK_BLUE),
        ("ROWPADDING",   (0,0), (-1,-1), 10),
        ("BOTTOMPADDING",(0,2), (-1,2),  16),
        ("TOPPADDING",   (0,0), (-1,0),  20),
    ]))
    story.append(cover_table)
    story.append(Spacer(1, 18))

    # ── 1. Property Issue Summary ────────────────────────────────────────────
    story.append(section_table("1.  Property Issue Summary", styles))
    story.append(Spacer(1, 6))
    summary = ddr.get("property_issue_summary", "Not Available")
    story.append(Paragraph(summary, styles["body"]))
    story.append(Spacer(1, 14))

    # ── 2. Area-wise Observations ────────────────────────────────────────────
    story.append(section_table("2.  Area-wise Observations", styles))
    story.append(Spacer(1, 6))

    areas = ddr.get("area_wise_observations", [])
    if not areas:
        story.append(Paragraph("Not Available", styles["body"]))
    else:
        for area in areas:
            area_name = area.get("area", "Unknown Area")
            elements = [Paragraph(f"▸  {area_name}", styles["area_header"])]

            observations = area.get("observations", [])
            for obs in observations:
                elements.append(Paragraph(f"• {obs}", styles["bullet"]))

            thermal = area.get("thermal_data", "Not Available")
            elements.append(Spacer(1, 4))
            elements.append(Paragraph(f"<b>Thermal Data:</b>  {thermal}", styles["label"]))

            # Images for this area
            img_refs = area.get("image_refs", [])
            for ref in img_refs:
                ref_clean = ref.strip()
                if ref_clean in image_map:
                    meta = image_map[ref_clean]
                    filepath = meta.get("file", "")
                    nearby  = meta.get("nearby_text", "")[:60]
                    caption = f"{ref_clean} — Page {meta.get('page_num','?')}, {meta.get('source_doc','')}.  {nearby}"
                    elements.extend(render_image_block(filepath, caption, styles))
                else:
                    elements.append(Paragraph(f"📷  {ref_clean} — Image Not Available", styles["note"]))

            elements.append(HRFlowable(width="100%", thickness=0.4, color=colors.HexColor("#DDDDDD")))
            elements.append(Spacer(1, 8))
            story.append(KeepTogether(elements))

    story.append(Spacer(1, 10))

    # ── 3. Probable Root Causes ──────────────────────────────────────────────
    story.append(section_table("3.  Probable Root Causes", styles))
    story.append(Spacer(1, 6))

    causes = ddr.get("probable_root_causes", [])
    if not causes:
        story.append(Paragraph("Not Available", styles["body"]))
    else:
        rows = [["Issue", "Probable Cause", "Supporting Evidence"]]
        for c in causes:
            rows.append([
                Paragraph(c.get("issue", "—"), styles["label"]),
                Paragraph(c.get("cause", "Not Available"), styles["body"]),
                Paragraph(c.get("supporting_evidence", "Not Available"), styles["note"]),
            ])
        t = Table(rows, colWidths=[4*cm, 7*cm, 6*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0),  DARK_BLUE),
            ("TEXTCOLOR",     (0,0), (-1,0),  WHITE),
            ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,0),  9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [WHITE, LIGHT_GREY]),
            ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#CCCCCC")),
            ("VALIGN",        (0,0), (-1,-1), "TOP"),
            ("ROWPADDING",    (0,0), (-1,-1), 6),
        ]))
        story.append(t)

    story.append(Spacer(1, 14))

    # ── 4. Severity Assessment ───────────────────────────────────────────────
    story.append(section_table("4.  Severity Assessment", styles))
    story.append(Spacer(1, 6))

    severity = ddr.get("severity_assessment", [])
    if not severity:
        story.append(Paragraph("Not Available", styles["body"]))
    else:
        rows = [["Issue", "Area", "Severity", "Reasoning"]]
        for s in severity:
            level = s.get("severity", "—")
            sev_para = Paragraph(
                f'<font color="{severity_color(level).hexval()}"><b>{level}</b></font>',
                styles["body"]
            )
            rows.append([
                Paragraph(s.get("issue", "—"), styles["label"]),
                Paragraph(s.get("area", "—"), styles["body"]),
                sev_para,
                Paragraph(s.get("reasoning", "Not Available"), styles["note"]),
            ])
        t = Table(rows, colWidths=[4.5*cm, 3.5*cm, 2.5*cm, 6.5*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0),  DARK_BLUE),
            ("TEXTCOLOR",     (0,0), (-1,0),  WHITE),
            ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,0),  9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [WHITE, LIGHT_GREY]),
            ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#CCCCCC")),
            ("VALIGN",        (0,0), (-1,-1), "TOP"),
            ("ROWPADDING",    (0,0), (-1,-1), 6),
        ]))
        story.append(t)

    story.append(Spacer(1, 14))

    # ── 5. Recommended Actions ───────────────────────────────────────────────
    story.append(section_table("5.  Recommended Actions", styles))
    story.append(Spacer(1, 6))

    actions = ddr.get("recommended_actions", [])
    if not actions:
        story.append(Paragraph("Not Available", styles["body"]))
    else:
        rows = [["Action", "Area", "Priority", "Urgency"]]
        for a in actions:
            pri = a.get("priority", "—")
            pri_para = Paragraph(
                f'<font color="{priority_color(pri).hexval()}"><b>{pri}</b></font>',
                styles["body"]
            )
            rows.append([
                Paragraph(a.get("action", "—"), styles["body"]),
                Paragraph(a.get("area", "—"), styles["body"]),
                pri_para,
                Paragraph(a.get("estimated_urgency", "—"), styles["note"]),
            ])
        t = Table(rows, colWidths=[7*cm, 3.5*cm, 3*cm, 3.5*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0),  DARK_BLUE),
            ("TEXTCOLOR",     (0,0), (-1,0),  WHITE),
            ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,0),  9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [WHITE, LIGHT_GREY]),
            ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#CCCCCC")),
            ("VALIGN",        (0,0), (-1,-1), "TOP"),
            ("ROWPADDING",    (0,0), (-1,-1), 6),
        ]))
        story.append(t)

    story.append(Spacer(1, 14))

    # ── 6. Additional Notes ──────────────────────────────────────────────────
    story.append(section_table("6.  Additional Notes", styles))
    story.append(Spacer(1, 6))

    notes = ddr.get("additional_notes", [])
    if not notes:
        story.append(Paragraph("Not Available", styles["body"]))
    else:
        for note in notes:
            story.append(Paragraph(f"• {note}", styles["bullet"]))

    story.append(Spacer(1, 14))

    # ── 7. Missing or Unclear Information ───────────────────────────────────
    story.append(section_table("7.  Missing or Unclear Information", styles))
    story.append(Spacer(1, 6))

    missing = ddr.get("missing_or_unclear_info", [])
    conflicts = ddr.get("conflicts_found", [])

    if not missing and not conflicts:
        story.append(Paragraph("No missing information identified.", styles["body"]))
    else:
        for m in missing:
            story.append(Paragraph(f"• {m}", styles["bullet"]))
        if conflicts:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>⚠ Conflicts Between Documents:</b>", styles["label"]))
            for c in conflicts:
                story.append(Paragraph(f"• {c}", styles["bullet"]))

    story.append(Spacer(1, 20))

    # ── Footer Note ──────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.6, color=MED_BLUE))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "This report is generated by an AI-assisted diagnostic system. "
        "All findings should be verified by a qualified professional before undertaking remedial work. "
        "© DDR Generator",
        styles["note"]
    ))

    doc.build(story)
    print(f"\n[Renderer] DDR PDF saved → {output_path}")
