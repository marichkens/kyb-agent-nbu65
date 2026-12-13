"""Risk aggregation: points -> level; statuses -> preliminary decision."""

from __future__ import annotations

from pydantic import BaseModel

from app.rules.base import RuleResult, Status, Text

DECISIONS = {
    "proceed": Text(uk="Можна продовжувати", en="Proceed"),
    "request_docs": Text(uk="Потрібні документи / пояснення", en="Documents / explanations required"),
    "stop_escalate": Text(uk="Стоп — ескалація до фінмоніторингу", en="Stop — escalate to financial monitoring"),
}
ORDER = ["low", "medium", "high", "unacceptable"]
LEVELS = {
    "low": Text(uk="низький", en="low"),
    "medium": Text(uk="середній", en="medium"),
    "high": Text(uk="високий", en="high"),
    "unacceptable": Text(uk="неприйнятно високий", en="unacceptably high"),
}


class Verdict(BaseModel):
    score: float
    risk_level: str
    risk_label: Text
    decision: str
    decision_label: Text
    counts: dict[str, int]
    documents: list[Text]
    manual_review: bool
    notes: list[Text] = []


def aggregate(results: list[RuleResult], cfg: dict) -> Verdict:
    score = round(sum(r.points for r in results), 1)
    counts = {s.value: sum(1 for r in results if r.status == s) for s in Status}
    if counts["STOP"]:
        level = "unacceptable"
    else:
        level = next(l["level"] for l in cfg["risk_levels"] if score <= l["max_score"])
        if level == "unacceptable":
            level = "high"  # only a STOP rule may make risk unacceptable
        # Mandatory minimum levels (Reg. 65 sec. IV p. 60): a rule may raise the level, never lower it.
        # "unacceptable" without STOP is the officer's call (Annex 1 p. 8), never the agent's.
        for r in results:
            if r.risk_floor in ORDER[:3] and ORDER.index(r.risk_floor) > ORDER.index(level):
                level = r.risk_floor
    if counts["STOP"]:
        decision = "stop_escalate"
    elif counts["FAIL"] or counts["WARN"]:
        decision = "request_docs"
    else:
        decision = "proceed"
    seen, docs = set(), []
    for r in results:
        for d in r.documents:
            if d.uk not in seen:
                seen.add(d.uk)
                docs.append(d)
    notes, seen_n = [], set()
    for r in results:
        for n in r.notes:
            if n.uk not in seen_n:
                seen_n.add(n.uk)
                notes.append(n)
    return Verdict(score=score, risk_level=level, risk_label=LEVELS[level], decision=decision,
                   decision_label=DECISIONS[decision], counts=counts, documents=docs, notes=notes,
                   manual_review=bool(counts["FAIL"]) or decision == "stop_escalate")
