"""Extraction eval: field-level accuracy against the ground truth in
samples/generator/cases.py.

    python -m tests.eval.run_eval                 # deterministic parser
    python -m tests.eval.run_eval --extractor llm  # Claude (needs credentials; costs tokens)

A field counts as correct only if the value matches AND it carries evidence.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from app.extract import llm_extractor, parser_extractor
from app.extract.raw import ground
from app.ingest.pdf_text import parse_pdf
from app.validate.normalize import legal_status, norm_name
from samples.generator.cases import CASES

ROOT = Path(__file__).resolve().parents[2]


def truth(case: dict, base: date) -> dict:
    return {
        "full_name": norm_name(case["full_name"]),
        "short_name": norm_name(case["short_name"]),
        "edrpou": case.get("ocr_edrpou") if case["scan"] else case["edrpou"],  # what the document says
        "address": case["address"],
        "status": legal_status(case["status"]),
        "registration_date": base - timedelta(days=case["reg_days_ago"]),
        "capital_uah": case["capital"],
        "head": norm_name(case["head"][0]),
        "kved": sorted(k[0] for k in case["kved"]),
        "kved_primary": next(k[0] for k in case["kved"] if k[2]),
        "founders": sorted((norm_name(f["name"]), f["share"]) for f in case["founders"]),
        "beneficiaries": sorted((norm_name(b["name"]), b["share"]) for b in case["kbv"]),
        "authority_limits": case["authority_limits"],
    }


def predicted(p) -> dict:
    def sv(f):
        return f.value if f.evidence else None
    return {
        "full_name": sv(p.full_name), "short_name": sv(p.short_name), "edrpou": sv(p.edrpou),
        "address": sv(p.address), "status": sv(p.status), "registration_date": sv(p.registration_date),
        "capital_uah": sv(p.capital_uah), "head": p.head.name if p.head else None,
        "kved": sorted(k.code for k in p.kved),
        "kved_primary": next((k.code for k in p.kved if k.primary), None),
        "founders": sorted((f.name, f.share_pct) for f in p.founders),
        "beneficiaries": sorted((b.name, b.share_pct) for b in p.beneficiaries),
        "authority_limits": sv(p.authority_limits),
    }


def run(extractor: str) -> dict:
    exp = json.loads((ROOT / "samples" / "expected.json").read_text("utf-8"))
    per_field: dict[str, list[bool]] = {}
    errors = []
    for case in CASES:
        base = date.fromisoformat(exp[case["id"]]["as_of"])
        doc = parse_pdf(ROOT / "samples" / f"{case['id']}.pdf")
        raw = parser_extractor.extract(doc) if extractor == "parser" else llm_extractor.extract(doc)[0]
        prof, _ = ground(raw, doc)
        t, pr = truth(case, base), predicted(prof)
        for k in t:
            ok = t[k] == pr[k]
            per_field.setdefault(k, []).append(ok)
            if not ok:
                errors.append({"case": case["id"], "field": k, "expected": str(t[k]), "got": str(pr[k])})
    acc = {k: sum(v) / len(v) for k, v in per_field.items()}
    total = sum(sum(v) for v in per_field.values()) / sum(len(v) for v in per_field.values())
    return {"extractor": extractor, "overall": round(total, 4), "per_field": acc, "errors": errors}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--extractor", choices=["parser", "llm"], default="parser")
    res = run(ap.parse_args().extractor)
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
