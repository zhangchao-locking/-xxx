"""Formal PDF export with Chinese font support when available."""

from io import BytesIO
from typing import Any


def build_report_pdf(title: str, sections: dict[str, Any], content_html: str | None) -> bytes:
    try:
        from reportlab.lib.pagesizes import A4
    except ImportError:
        text = title + "\n"
        for k in ("clinical_info", "exam_info", "findings", "impression", "recommendation"):
            if sections.get(k):
                text += f"\n{k}:\n{sections[k]}\n"
        if content_html and not any(sections.get(k) for k in ("findings",)):
            text += content_html
        return text.encode("utf-8")

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    font = "Helvetica"
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont

        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        font = "STSong-Light"
    except Exception:
        pass

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "T", parent=styles["Heading1"], fontName=font, fontSize=16, spaceAfter=12
    )
    h_style = ParagraphStyle(
        "H", parent=styles["Heading2"], fontName=font, fontSize=12, spaceBefore=10, spaceAfter=6
    )
    body_style = ParagraphStyle("B", parent=styles["Normal"], fontName=font, fontSize=10, leading=14)

    story = []
    story.append(Paragraph(_esc(title or "影像诊断报告"), title_style))
    story.append(Spacer(1, 8))

    labels = [
        ("clinical_info", "临床信息"),
        ("exam_info", "检查信息"),
        ("findings", "影像所见"),
        ("impression", "诊断意见"),
        ("recommendation", "建议"),
    ]
    for key, label in labels:
        text = sections.get(key)
        if not text:
            continue
        story.append(Paragraph(_esc(label), h_style))
        for para in str(text).split("\n"):
            if para.strip():
                story.append(Paragraph(_esc(para.strip()), body_style))
        story.append(Spacer(1, 6))

    if not any(sections.get(k) for k, _ in labels) and content_html:
        story.append(Paragraph(_esc("正文"), h_style))
        plain = content_html.replace("<br/>", "\n").replace("<br>", "\n")
        for line in plain.replace("<", " ").replace(">", " ").split("\n"):
            if line.strip():
                story.append(Paragraph(_esc(line.strip()[:500]), body_style))

    doc.build(story)
    return buf.getvalue()


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")