"""Build docs/kyb-flow.html: the interactive flow page, with rules and sample results embedded.

Runs every sample through the pipeline (parser extractor, with the questionnaire when there is one)
and fills docs/flow/template.html. Usage: python scripts/build_flow_page.py
"""

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import rules_config  # noqa: E402
from app.extract.schema import Questionnaire  # noqa: E402
from app.pipeline import run_check  # noqa: E402


def main() -> None:
    cfg = rules_config()
    rules = {k: {"title": v["title_uk"], "weight": v.get("weight", 1.0), "basis": v["basis"]["uk"]}
             for k, v in cfg["rules"].items()}
    expected = json.loads((ROOT / "samples" / "expected.json").read_text("utf-8"))
    cases = []
    for cid, e in expected.items():
        qp = ROOT / "samples" / f"{cid}.questionnaire.json"
        q = Questionnaire.model_validate_json(qp.read_text("utf-8")) if qp.exists() else None
        r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]), questionnaire=q,
                      extractor="parser")
        v = r.verdict
        cases.append({
            "id": cid, "title": e["title"], "q": q is not None, "decision": v.decision,
            "decision_label": v.decision_label.uk, "risk": v.risk_level, "risk_label": v.risk_label.uk,
            "score": v.score, "next_review": v.next_review.isoformat() if v.next_review else None,
            "rules": {x.id: {"s": x.status.value, "m": x.message.uk} for x in r.rules},
            "notes": [n.uk for n in v.notes],
            "stop": [{"t": a.title.uk, "a": a.action.uk, "d": a.deadline.isoformat() if a.deadline else None}
                     for a in v.stop_actions],
            "docs": [d.uk for d in v.documents], "criteria": [c.text.uk for c in v.criteria],
        })
    data = {"rules": rules, "cases": cases, "th": cfg["thresholds"], "points": cfg["status_points"],
            "levels": cfg["risk_levels"]}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (ROOT / "docs" / "flow" / "template.html").read_text("utf-8").replace("__DATA__", blob)
    out = ROOT / "docs" / "kyb-flow.html"
    out.write_text(html, "utf-8")
    print(f"{out.relative_to(ROOT)}: {len(cases)} cases, {len(rules)} rules")


if __name__ == "__main__":
    main()
