"""Risk aggregation: points -> level; statuses -> preliminary decision."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.rules.base import RuleResult, Status, StopAction, Text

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


class RiskCriterion(BaseModel):
    rule: str
    text: Text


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
    criteria: list[RiskCriterion] = []  # risk criteria on the check date (Reg. 65 sec. IV p. 66)
    next_review: date | None = None     # next update of client data (Annex 1 p. 13)
    stop_actions: list[StopAction] = []  # what the bank must do on each STOP (Annexes 12, 14)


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
    # On a STOP the bank does not continue onboarding and must not tip the client off
    # (Annex 14 p. 1: freezing "without prior notice"), so no documents are requested.
    for r in results if not counts["STOP"] else []:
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
                   criteria=[RiskCriterion(rule=r.id, text=c) for r in results for c in r.criteria],
                   stop_actions=[a for r in results for a in r.stop_actions],
                   manual_review=bool(counts["FAIL"]) or decision == "stop_escalate")


def add_edd_notes(verdict: Verdict, ownership, th: dict) -> None:
    """Enhanced due diligence (Reg. 65, Annex 6 p. 4(1)): with high risk, also identify persons with
    decisive influence through less than the UBO threshold. The agent lists who holds what; whether
    they exercise decisive influence is for the officer to establish."""
    if verdict.risk_level not in ("high", "unacceptable"):
        return
    thr, floor = th["kbv_threshold_pct"], th.get("edd_min_share_pct", 0)
    minor = [o for o in ownership.owners if floor <= o.effective_pct < thr and o.effective_pct > 0]
    if minor:
        lst = ", ".join(f"{o.name} {o.effective_pct:.2f}%" for o in minor)
        verdict.notes.append(Text(
            uk=f"Високий ризик: з'ясувати, чи мають вирішальний вплив особи з часткою менше {thr}% "
               f"(дод. 6 п. 4 пп. 1): {lst}.",
            en=f"High risk: establish whether persons holding less than {thr}% exercise decisive influence "
               f"(Annex 6 p. 4(1)): {lst}."))


def set_next_review(verdict: Verdict, as_of: date, th: dict) -> None:
    """Annex 1 p. 13: at least yearly for high risk, every 3 years for medium, every 5 otherwise.
    No date for unacceptable risk: business relations are not established."""
    years = th.get("review_years", {}).get(verdict.risk_level)
    if years:
        try:
            verdict.next_review = as_of.replace(year=as_of.year + years)
        except ValueError:  # 29 February
            verdict.next_review = as_of.replace(year=as_of.year + years, day=28)


def set_stop_deadlines(verdict: Verdict, as_of: date) -> None:
    """Reminder of when the SUO must be informed (Annex 12 pp. 3, 5; Annex 14). The agent sends nothing."""
    from app.ownership.compare import add_working_days

    for a in verdict.stop_actions:
        if a.deadline_kind == "immediately":
            a.deadline = as_of
        elif a.deadline_kind == "next_working_day":
            a.deadline = add_working_days(as_of, 1)
