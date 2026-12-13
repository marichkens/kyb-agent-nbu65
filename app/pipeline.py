"""Fixed-order pipeline (no agent framework, no model-driven planning).

 1 ingest      PDF -> text lines with coordinates (OCR fallback)
 2 quality     scan / OCR flags
 3 extract     LLM (Claude) or deterministic parser -> raw strings + quotes
 4 ground      quotes located in the document; types normalised; EDRPOU checksum
 5 enrich      register lookup (mock), sanctions and PEP screening
 6 ownership   ownership graph, effective shares
 7 rules       R01..R16
 8 scoring     risk level, preliminary decision, documents to request
 9 report      result object + audit trail (rendered to HTML/PDF on demand)

The model runs only in step 3 and has no tools.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from pydantic import BaseModel

from app import __version__
from app.audit import AuditLog, StepRecord
from app.config import reference, reference_versions, rules_config
from app.enrich import screening
from app.enrich.edr_client import EdrClient, MockEdrClient
from app.extract import llm_extractor, parser_extractor
from app.extract.raw import GroundingReport, ground
from app.extract.schema import CompanyProfile, Questionnaire
from app.ingest.pdf_text import parse_pdf
from app.ownership.compare import OwnershipComparison, compare
from app.ownership.graph import OwnershipResult, build, build_declared, root_name
from app.report import anketa as anketa_mod
from app.rules import engine
from app.rules.base import Context, RuleResult
from app.scoring import Verdict, add_edd_notes, aggregate, set_next_review, set_stop_deadlines
from app.validate.edrpou import is_valid


class InputInfo(BaseModel):
    file_name: str
    sha256: str
    pages: int
    is_scan: bool
    ocr_used: bool


class Versions(BaseModel):
    app: str
    ruleset: str
    extractor: str
    model: str | None = None
    prompt: str | None = None
    registry: str
    sanctions_list: str
    pep_list: str
    reference_files: dict[str, str]


class CheckResult(BaseModel):
    id: str
    created_at: str
    as_of: date
    input: InputInfo
    profile: CompanyProfile
    grounding: GroundingReport
    ownership: OwnershipResult
    client_ownership: OwnershipResult | None = None
    ownership_check: OwnershipComparison | None = None
    sanctions_hits: list[screening.Hit]
    pep_hits: list[screening.Hit]
    rules: list[RuleResult]
    verdict: Verdict
    versions: Versions
    llm_usage: dict | None = None
    audit: list[StepRecord]
    anketa: list[anketa_mod.AnketaItem] = []  # draft questionnaire, Annex 23


def choose_extractor(mode: str | None = None) -> str:
    mode = (mode or os.environ.get("KYB_EXTRACTOR", "auto")).lower()
    if mode == "auto":
        return "llm" if llm_extractor.available() else "parser"
    if mode not in ("llm", "parser"):
        raise ValueError(f"unknown extractor {mode!r}")
    return mode


def _screen_subjects(p: CompanyProfile) -> list[tuple[str, str]]:
    subj = []
    if p.full_name.value:
        subj.append((p.full_name.value, "company"))
    if p.head:
        subj.append((p.head.name, "head"))
    subj += [(f.name, "founder") for f in p.founders]
    subj += [(b.name, "kbv") for b in p.beneficiaries]
    subj += [(s.name, "signatory") for s in p.signatories]
    seen, out = set(), []
    for name, role in subj:
        if name not in seen:
            seen.add(name)
            out.append((name, role))
    return out


def run_check(pdf_path: str | Path, *, as_of: date | None = None, questionnaire: Questionnaire | None = None,
              extractor: str | None = None, edr: EdrClient | None = None, file_name: str | None = None,
              llm_client=None) -> CheckResult:
    pdf_path = Path(pdf_path)
    as_of = as_of or date.today()
    cfg = rules_config()
    edr = edr or MockEdrClient()
    log = AuditLog()
    mode = choose_extractor(extractor)
    llm_meta = None

    with log.step(1, "ingest") as s:
        sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        doc = parse_pdf(pdf_path)
        s["summary"] = f"{doc.pages} page(s), {len(doc.logical)} logical lines, sha256 {sha[:12]}"
    with log.step(2, "quality") as s:
        s["summary"] = ("scan with text layer" if doc.is_scan and not doc.ocr_used else
                        "scan, OCR applied" if doc.ocr_used else "native text PDF")
    with log.step(3, "extract") as s:
        if mode == "llm":
            raw, llm_meta = llm_extractor.extract(doc, client=llm_client)
            s["summary"] = f"LLM {llm_meta['model']} prompt {llm_meta['prompt_version']}"
        else:
            raw = parser_extractor.extract(doc)
            s["summary"] = "deterministic parser"
    with log.step(4, "ground") as s:
        profile, grounding = ground(raw, doc)
        s["summary"] = (f"{grounding.grounded} facts grounded, {len(grounding.ungrounded)} rejected; "
                        f"EDRPOU checksum {'ok' if is_valid(profile.edrpou.value) else 'FAILED'}")
    with log.step(5, "enrich") as s:
        registry = edr.get(profile.edrpou.value) if profile.edrpou.value else None
        sanc, pep = screening.sanctions(), screening.pep()
        th = cfg["thresholds"]
        subjects = _screen_subjects(profile)
        s_hits = [h for n, r in subjects for h in sanc.screen(n, r, th["sanctions_partial_score"])]
        # PEP: the head and every UBO, even if the UBO is also a founder (the sanctions list dedupes by name).
        pep_subjects = list(dict.fromkeys(([(profile.head.name, "head")] if profile.head else [])
                                          + [(b.name, "kbv") for b in profile.beneficiaries]))
        p_hits = [h for n, r in pep_subjects for h in pep.screen(n, r, th["pep_match_score"])]
        s["summary"] = (f"register {'found' if registry else 'NOT found'}; {len(subjects)} names screened; "
                        f"{len(s_hits)} sanctions / {len(p_hits)} PEP hits")
    with log.step(6, "ownership") as s:
        own = build(profile, edr)
        s["summary"] = f"{len(own.owners)} natural persons, {own.coverage_pct}% traced, {len(own.unresolved)} unresolved"
        client_own = own_check = None
        if questionnaire and questionnaire.ownership:
            client_own = build_declared(questionnaire.ownership, root_name(profile))
            own_check = compare(questionnaire.ownership, client_own, own, profile, cfg["thresholds"], as_of)
            s["summary"] += f"; client structure: {len(own_check.discrepancies)} discrepancies with the register"
    with log.step(7, "rules") as s:
        ctx = Context(profile=profile, as_of=as_of, cfg=cfg, registry=registry, registry_source=edr.name,
                      ownership=own, sanctions_hits=s_hits, pep_hits=p_hits, questionnaire=questionnaire,
                      reference={"countries": reference("countries.yaml"), "kved": reference("kved_high_risk.yaml"),
                                 "mass": reference("mass_registration.yaml")},
                      is_scan=doc.is_scan, client_ownership=client_own, ownership_check=own_check)
        results = engine.run(ctx)
        s["summary"] = " ".join(f"{r.id}:{r.status.value}" for r in results)
    with log.step(8, "scoring") as s:
        verdict = aggregate(results, cfg)
        add_edd_notes(verdict, own, cfg["thresholds"])
        set_next_review(verdict, as_of, cfg["thresholds"])
        set_stop_deadlines(verdict, as_of)
        s["summary"] = f"score {verdict.score}, risk {verdict.risk_level}, decision {verdict.decision}"
    with log.step(9, "report") as s:
        versions = Versions(
            app=__version__, ruleset=f"{cfg['ruleset']['id']}@{cfg['ruleset']['version']}",
            extractor=mode, model=(llm_meta or {}).get("model"), prompt=(llm_meta or {}).get("prompt_version"),
            registry=getattr(edr, "version", edr.name), sanctions_list=sanc.version, pep_list=pep.version,
            reference_files=reference_versions())
        anketa = anketa_mod.build(profile, questionnaire, verdict, own_check, p_hits, as_of, registry is not None)
        s["summary"] = (f"result assembled; questionnaire draft: "
                        f"{sum(1 for a in anketa if a.source != 'officer')}/{len(anketa)} items filled")
    return CheckResult(
        id=uuid.uuid4().hex[:12], created_at=datetime.now(UTC).isoformat(timespec="seconds"), as_of=as_of,
        input=InputInfo(file_name=file_name or pdf_path.name, sha256=sha, pages=doc.pages,
                        is_scan=doc.is_scan, ocr_used=doc.ocr_used),
        profile=profile, grounding=grounding, ownership=own, client_ownership=client_own,
        ownership_check=own_check, sanctions_hits=s_hits, pep_hits=p_hits,
        rules=results, verdict=verdict, anketa=anketa, versions=versions, llm_usage=llm_meta, audit=log.steps)
