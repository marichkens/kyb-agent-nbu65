"""OCR fallback for image-only PDFs (Tesseract, Ukrainian). Installed in the
Docker image; optional locally."""

from __future__ import annotations

from pathlib import Path

from app.ingest.document import Line


class OcrUnavailable(RuntimeError):
    pass


def ocr_pdf(path: str | Path, dpi: int = 300, lang: str = "ukr+eng") -> list[Line]:
    try:
        import pymupdf
        import pytesseract
        from PIL import Image
    except ImportError as e:  # pragma: no cover
        raise OcrUnavailable("Install pytesseract, Pillow and tesseract-ocr-ukr for scanned PDFs") from e

    out: list[Line] = []
    doc = pymupdf.open(str(path))
    for pi, page in enumerate(doc, start=1):
        pix = page.get_pixmap(dpi=dpi)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
        scale = 72.0 / dpi
        rows: dict[tuple, list[int]] = {}
        for i, word in enumerate(data["text"]):
            if word.strip():
                rows.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(i)
        for no, (_, idx) in enumerate(sorted(rows.items(), key=lambda kv: min(data["top"][i] for i in kv[1])), 1):
            x0 = min(data["left"][i] for i in idx) * scale
            top = min(data["top"][i] for i in idx) * scale
            x1 = max(data["left"][i] + data["width"][i] for i in idx) * scale
            bottom = max(data["top"][i] + data["height"][i] for i in idx) * scale
            out.append(Line(page=pi, no=no, text=" ".join(data["text"][i] for i in idx),
                            x0=x0, top=top, x1=x1, bottom=bottom))
    return out
