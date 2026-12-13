"""Minimal Markdown -> PDF for docs/MEMO.md (headings, paragraphs, lists, tables, code).

    python scripts/md2pdf.py docs/MEMO.md docs/MEMO.pdf
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import ListFlowable, ListItem, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402

from app.fonts import register_reportlab_family  # noqa: E402

register_reportlab_family("Body")
INK, MUTED, LINE = colors.HexColor("#1d2330"), colors.HexColor("#5b6474"), colors.HexColor("#dfe3ea")
S = {
    "h1": ParagraphStyle("h1", fontName="Body", fontSize=18, leading=23, spaceAfter=6, textColor=INK),
    "h2": ParagraphStyle("h2", fontName="Body", fontSize=13.5, leading=18, spaceBefore=12, spaceAfter=5, textColor=INK),
    "h3": ParagraphStyle("h3", fontName="Body", fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=3, textColor=INK),
    "p": ParagraphStyle("p", fontName="Body", fontSize=10, leading=14, spaceAfter=5, textColor=INK),
    "sub": ParagraphStyle("sub", fontName="Body", fontSize=9.5, leading=13, leftIndent=10, spaceAfter=2, textColor=INK),
    "cell": ParagraphStyle("cell", fontName="Body", fontSize=8.5, leading=11, textColor=INK),
    "code": ParagraphStyle("code", fontName="Body", fontSize=8, leading=10, textColor=INK, backColor=colors.HexColor("#f4f5f7")),
}


def inline(text: str) -> str:
    t = escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r'<font color="#7a3e9d">\1</font>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", t)
    return t


def table(rows: list[str], width: float):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [r for r in cells if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
    ncol = len(cells[0])
    data = [[Paragraph(("<b>%s</b>" if i == 0 else "%s") % inline(c), S["cell"]) for c in r[:ncol]] for i, r in enumerate(cells)]
    t = Table(data, colWidths=[width / ncol] * ncol, repeatRows=1)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f3f6")),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def convert(src: Path, dst: Path) -> None:
    lines = src.read_text("utf-8").splitlines()
    doc = SimpleDocTemplate(str(dst), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=lines[0].lstrip("# ").strip())
    width = A4[0] - 36 * mm
    story, i = [], 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            story.append(Preformatted("\n".join(lines[i + 1:j]), S["code"]))
            i = j + 1
            continue
        if ln.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            story += [table(lines[i:j], width), Spacer(1, 6)]
            i = j
            continue
        m = re.match(r"^(#{1,3})\s+(.*)", ln)
        if m:
            story.append(Paragraph(inline(m[2]), S[f"h{len(m[1])}"]))
        elif re.match(r"^(\d+\.|-)\s+", ln):
            items, numbered = [], ln[0].isdigit()
            while i < len(lines) and re.match(r"^\s*(\d+\.|-)\s+", lines[i]):
                nested = lines[i][:1].isspace()
                text = re.sub(r"^\[[ xX]\]\s+", "", re.sub(r"^\s*(\d+\.|-)\s+", "", lines[i]))
                if nested and items:
                    items[-1].append(Paragraph("– " + inline(text), S["sub"]))
                else:
                    items.append([Paragraph(inline(text), S["p"])])
                i += 1
            items = [ListItem(f, leftIndent=12) for f in items]
            story.append(ListFlowable(items, bulletType="1" if numbered else "bullet", start="1" if numbered else "•",
                                      bulletFontName="Body", bulletFontSize=9, leftIndent=14))
            continue
        elif ln.strip() == "---":
            story.append(Spacer(1, 4))
        elif ln.strip():
            story.append(Paragraph(inline(ln), S["p"]))
        i += 1

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("Body", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 9 * mm, f"kyb-agent-nbu65 · {src.stem}")
        canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, str(d.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    convert(Path(sys.argv[1]), Path(sys.argv[2]))
