"""Locate a TTF font with Cyrillic glyphs (DejaVu in Docker, Arial on macOS)."""

from __future__ import annotations

import os
from pathlib import Path

CANDIDATES = [
    os.environ.get("KYB_FONT", ""),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def find_font() -> Path:
    for c in CANDIDATES:
        if c and Path(c).is_file():
            return Path(c)
    raise FileNotFoundError("No Cyrillic TTF font found; set KYB_FONT=/path/to/font.ttf")


BOLD_CANDIDATES = [
    os.environ.get("KYB_FONT_BOLD", ""),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def register_reportlab_family(name: str = "Body") -> str:
    """Register a regular+bold TTF family in ReportLab so <b> works with Cyrillic."""
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if name in pdfmetrics.getRegisteredFontNames():
        return name
    pdfmetrics.registerFont(TTFont(name, str(find_font())))
    bold = next((Path(c) for c in BOLD_CANDIDATES if c and Path(c).is_file()), None)
    bold_name = f"{name}-Bold" if bold else name
    if bold:
        pdfmetrics.registerFont(TTFont(bold_name, str(bold)))
    addMapping(name, 0, 0, name)
    addMapping(name, 1, 0, bold_name)
    addMapping(name, 0, 1, name)
    addMapping(name, 1, 1, bold_name)
    return name
