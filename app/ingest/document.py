"""In-memory representation of a parsed PDF: physical lines with coordinates,
merged into logical lines (wrapped continuations joined)."""

from __future__ import annotations

import re

from pydantic import BaseModel


class Line(BaseModel):
    page: int  # 1-based
    no: int  # 1-based physical line on the page
    text: str
    x0: float
    top: float
    x1: float
    bottom: float


class LogicalLine(BaseModel):
    page: int
    no: int  # first physical line
    text: str
    parts: list[Line]

    @property
    def bboxes(self) -> list[tuple[float, float, float, float]]:
        return [(p.x0, p.top, p.x1, p.bottom) for p in self.parts]


class ParsedDocument(BaseModel):
    pages: int
    lines: list[Line]
    logical: list[LogicalLine]
    is_scan: bool = False
    ocr_used: bool = False
    page_sizes: list[tuple[float, float]] = []

    @property
    def full_text(self) -> str:
        return "\n".join(f"[p{l.page}:{l.no}] {l.text}" for l in self.logical)

    def find(self, quote: str) -> LogicalLine | None:
        """Locate a verbatim quote (whitespace-insensitive) in the logical lines."""
        q = norm_ws(quote)
        if not q:
            return None
        for ll in self.logical:
            if q in norm_ws(ll.text):
                return ll
        return None


_WS = re.compile(r"\s+")


def norm_ws(s: str) -> str:
    return _WS.sub(" ", s).strip().casefold()
