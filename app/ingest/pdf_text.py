"""Read the text layer of a PDF; fall back to OCR when there is none."""

from __future__ import annotations

from pathlib import Path

import pdfplumber

from app.ingest.document import Line, LogicalLine, ParsedDocument

CONTINUATION_INDENT = 12.0  # pt deeper than the left margin => wrapped continuation
FOOTER_MARKERS = ("СИНТЕТИЧНИЙ ДОКУМЕНТ",)


def _is_scan_page(page) -> bool:
    if not page.images:
        return False
    area = page.width * page.height
    img_area = sum((i["x1"] - i["x0"]) * (i["bottom"] - i["top"]) for i in page.images)
    return img_area > 0.8 * area


def merge_logical(lines: list[Line]) -> list[LogicalLine]:
    out: list[LogicalLine] = []
    by_page: dict[int, list[Line]] = {}
    for ln in lines:
        by_page.setdefault(ln.page, []).append(ln)
    for page, plines in by_page.items():
        margin = min(l.x0 for l in plines)
        for ln in plines:
            if out and out[-1].page == page and ln.x0 - margin >= CONTINUATION_INDENT:
                prev = out[-1]
                prev.text = f"{prev.text} {ln.text.strip()}"
                prev.parts.append(ln)
            else:
                out.append(LogicalLine(page=page, no=ln.no, text=ln.text.strip(), parts=[ln]))
    return out


def parse_pdf(path: str | Path) -> ParsedDocument:
    lines: list[Line] = []
    scan_pages = 0
    sizes = []
    with pdfplumber.open(str(path)) as pdf:
        n = len(pdf.pages)
        for pi, page in enumerate(pdf.pages, start=1):
            sizes.append((float(page.width), float(page.height)))
            if _is_scan_page(page):
                scan_pages += 1
            no = 0
            for tl in page.extract_text_lines(return_chars=False):
                text = tl["text"]
                if any(m in text for m in FOOTER_MARKERS):
                    continue
                no += 1
                lines.append(Line(page=pi, no=no, text=text, x0=tl["x0"], top=tl["top"],
                                  x1=tl["x1"], bottom=tl["bottom"]))
    ocr_used = False
    if not lines:
        from app.ingest.ocr import ocr_pdf  # optional dependency

        lines = ocr_pdf(path)
        ocr_used = True
        scan_pages = n
    return ParsedDocument(pages=n, lines=lines, logical=merge_logical(lines),
                          is_scan=scan_pages > 0, ocr_used=ocr_used, page_sizes=sizes)
