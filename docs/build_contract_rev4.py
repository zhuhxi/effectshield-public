"""从可编辑Markdown生成Rev4合同和配套计划；不读取实验数据。"""

from html import escape
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "effectshield" / "docs"
OUTPUT = ROOT / "output" / "pdf"
INK = colors.HexColor("#172633")
BLUE = colors.HexColor("#203C56")


def markup(text):
    """只支持本文需要的加粗和行内代码；先转义以避免HTML歧义。"""
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`([^`]+)`", r'<font face="Courier" size="8.5">\1</font>', text)


def make_footer(label):
    """页码和版本固定显示；不将未签署稿件标记为已批准。"""
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#BDC9D3"))
        canvas.line(36, 29, A4[0] - 36, 29)
        canvas.setFont("Helvetica", 7.3)
        canvas.setFillColor(colors.HexColor("#53697C"))
        canvas.drawString(36, 18, label)
        canvas.drawRightString(A4[0] - 36, 18, str(doc.page))
        canvas.restoreState()
    return footer


def render(source_name, output_name, is_contract, *, revision="4", submission=False):
    """合同为一页；计划按证据、验证方法、指标与责任分为三页。"""
    source = DOCS / source_name
    source_text = source.read_text(encoding="utf-8")
    if any(char in source_text for char in "\u2010\u2011\u2012\u2013\u2014"):
        raise ValueError(f"请先规范化破折号/连字符: {source}")

    body = ParagraphStyle(
        "Body", fontName="Times-Roman", fontSize=10.6,
        leading=12.6 if is_contract else 13.4,
        spaceAfter=4.5 if is_contract else 6,
        textColor=INK, allowWidows=0, allowOrphans=0,
    )
    title = ParagraphStyle(
        "Title", fontName="Helvetica-Bold", fontSize=16,
        leading=19, spaceAfter=5 if is_contract else 10, textColor=BLUE,
    )
    subtitle = ParagraphStyle(
        "Subtitle", parent=body, fontName="Helvetica",
        fontSize=10.1, leading=12.1, spaceAfter=5,
    )
    metadata = ParagraphStyle(
        "Metadata", parent=body, fontName="Helvetica",
        fontSize=8.4, leading=10, spaceAfter=7,
    )
    heading = ParagraphStyle(
        "Heading", fontName="Helvetica-Bold", fontSize=11.2,
        leading=14, textColor=BLUE, spaceBefore=5, spaceAfter=6,
        keepWithNext=True,
    )

    paragraphs = source_text.strip().split("\n\n")
    story = []
    for i, paragraph in enumerate(paragraphs):
        # 计划按逻辑单元分页，避免末页只剩少量职责文字。
        if not is_contract and paragraph.startswith(("## 3.", "## 5.")):
            story.append(PageBreak())
        if paragraph.startswith("# "):
            text, style = paragraph[2:], title
        elif paragraph.startswith("## "):
            text, style = paragraph[3:], heading
        elif is_contract and i == 1:
            text, style = paragraph, subtitle
        elif is_contract and i == 2:
            text, style = paragraph, metadata
        else:
            text, style = paragraph, body
        story.append(Paragraph(markup(text), style))

    OUTPUT.mkdir(parents=True, exist_ok=True)
    output = OUTPUT / output_name
    label = (
        f"EffectShield-Codex | Research Contract | Revision {revision} | For instructor agreement"
        if is_contract else
        f"EffectShield-Codex | Verification Plan | Revision {revision} | Planned work, not completed evidence"
    )
    if submission:
        # 提交版不显示内部修订编号，也不暗示教师已经批准。
        label = "COSC 723 | Project 1 | EffectShield-Codex"
    document_title = ("COSC 723 Research Contract" if is_contract else "EffectShield-Codex Verification Plan")
    document_title += " - EffectShield-Codex" if submission else f" - Revision {revision}"
    document = SimpleDocTemplate(
        str(output), pagesize=A4, leftMargin=36 if is_contract else 42,
        rightMargin=36 if is_contract else 42,
        topMargin=30 if is_contract else 35, bottomMargin=39,
        title=document_title,
        author="Haoxiang Yang; Yongming Zhang; Hongxi Zhu",
    )
    footer = make_footer(label)
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    pages = len(PdfReader(output).pages)
    if is_contract and pages != 1:
        raise AssertionError(f"合同必须为一页，当前为{pages}页；应删减正文而非盲目缩小字号。")
    print(f"{output}: {pages} page(s), {len(source_text.split())} source words")


if __name__ == "__main__":
    render("research-contract-rev4.md", "effectshield_research_contract_rev4.pdf", True)
    render("contract-validation-plan-rev4.md", "effectshield_validation_plan_rev4.pdf", False)
