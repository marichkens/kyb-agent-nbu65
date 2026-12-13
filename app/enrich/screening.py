"""Fuzzy name screening against sanctions and PEP lists (local snapshots)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel
from rapidfuzz import fuzz

from app.config import REFERENCE_DIR
from app.enrich.translit import name_key


class Hit(BaseModel):
    subject: str  # who we screened (as in the extract)
    subject_role: str  # company | head | founder | kbv | signatory
    list_name: str
    entry_id: str
    entry_name: str
    matched_variant: str
    score: float
    full_name_match: bool = False  # subject has at least as many name tokens as the entry
    details: str = ""
    category: str = ""            # PEP: domestic | foreign | international | family | associate
    position: str = ""            # PEP: the public function
    left_office: date | None = None  # PEP: former PEP — date the person left the post


def _score(a: str, b: str) -> float:
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb:
        return 0.0
    # token_sort handles word order (surname first vs. given name first)
    s = fuzz.token_sort_ratio(ka, kb)
    # two-token aliases (e.g. "Surname Name") against three-token full names
    ta, tb = ka.split(), kb.split()
    if min(len(ta), len(tb)) >= 2 and len(ta) != len(tb):
        short, long_ = (ta, tb) if len(ta) < len(tb) else (tb, ta)
        s = max(s, 0.95 * fuzz.token_sort_ratio(" ".join(short), " ".join(long_[: len(short)])))
    return float(s)


class Screener:
    def __init__(self, path: Path, list_label: str):
        data = json.loads(path.read_text("utf-8"))
        self.version: str = data.get("version", "unknown")
        self.label = list_label
        self.entries: list[dict] = data["entries"]

    def screen(self, subject: str, role: str, min_score: float) -> list[Hit]:
        hits = []
        for e in self.entries:
            variants = [e["name"], *e.get("aliases", [])]
            best = max(((v, _score(subject, v)) for v in variants), key=lambda x: x[1])
            if best[1] >= min_score:
                hits.append(Hit(subject=subject, subject_role=role, list_name=e.get("list", self.label),
                                entry_id=e["id"], entry_name=e["name"], matched_variant=best[0],
                                score=round(best[1], 1),
                                full_name_match=len(name_key(subject).split()) >= len(name_key(e["name"]).split()),
                                details=e.get("details", ""), category=e.get("category", ""),
                                position=e.get("position", ""), left_office=e.get("left_office")))
        return sorted(hits, key=lambda h: -h.score)


def sanctions() -> Screener:
    return Screener(REFERENCE_DIR / "sanctions_test.json", "sanctions")


def pep() -> Screener:
    return Screener(REFERENCE_DIR / "pep_test.json", "pep")
