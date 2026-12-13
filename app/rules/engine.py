"""Runs R01..R18 in order and attaches title, basis and points from config."""

from __future__ import annotations

import importlib

from app.rules.base import Context, RuleResult, Status, Text

RULE_IDS = [f"R{i:02d}" for i in range(1, 19)]


def run(ctx: Context) -> list[RuleResult]:
    out = []
    for rid in RULE_IDS:
        rc = ctx.cfg["rules"][rid]
        mod = importlib.import_module(f"app.rules.{rid.lower()}")
        try:
            f = mod.check(ctx)
        except Exception as e:  # a crashed rule never passes silently
            from app.rules.base import Finding

            f = Finding(Status.FAIL, f"Помилка правила: {e!r}. Ручна перевірка.", f"Rule error: {e!r}. Manual review.")
        pts = ctx.cfg["status_points"].get(f.status.value, 0) * rc.get("weight", 1.0)
        if f.status == Status.STOP:
            pts = ctx.cfg["status_points"]["STOP"]
        out.append(RuleResult(
            id=rid, title=Text(uk=rc["title_uk"], en=rc["title_en"]), status=f.status,
            basis=Text(uk=rc["basis"]["uk"], en=rc["basis"]["en"]), basis_verified=rc["basis"].get("verified", False),
            message=Text(uk=f.uk, en=f.en), evidence=f.evidence, documents=f.documents, points=pts,
            risk_floor=f.risk_floor, notes=f.notes, criteria=f.criteria, stop_actions=f.stop_actions))
    return out
