"""End-to-end on the nine synthetic extracts: expected outcomes are fixed in samples/expected.json."""

from datetime import date
from pathlib import Path

import pytest

from app.extract.schema import Questionnaire
from app.pipeline import run_check
from app.rules.base import Status

ROOT = Path(__file__).resolve().parents[1]
CASES = ["01_clean", "02_complex_ownership", "03_nonresident", "04_sanctions_hit", "05_terminating", "06_scan_ocr_error",
         "07_shell_indicators", "08_terrorist_list", "09_pep_collegial"]


@pytest.mark.parametrize("case_id", CASES)
def test_case(case_id, expected):
    e = expected[case_id]
    r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]), extractor="parser")
    flagged = {x.id: x.status.value for x in r.rules if x.status not in (Status.PASS, Status.NA)}
    assert flagged == e["statuses"]
    assert r.verdict.decision == e["decision"]
    assert r.verdict.risk_level == e["risk_level"]
    assert not r.grounding.ungrounded
    assert [s.step for s in r.audit] == list(range(1, 10))


def test_every_flag_has_evidence_or_explanation(expected):
    e = expected["03_nonresident"]
    r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]))
    for x in r.rules:
        assert x.message.uk and x.message.en
    assert any(x.evidence for x in r.rules if x.status != Status.PASS)


def test_complex_ownership_shares(expected):
    e = expected["02_complex_ownership"]
    r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]))
    assert {o.name: o.effective_pct for o in r.ownership.owners} == {
        "БОНДАР СЕРГІЙ ІВАНОВИЧ": 40.0, "ТКАЧЕНКО МАРІЯ ПЕТРІВНА": 35.0, "САВЧУК ОЛЕГ ВІКТОРОВИЧ": 25.0}


def test_scan_detected(expected):
    e = expected["06_scan_ocr_error"]
    r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]))
    assert r.input.is_scan and "OCR" in next(x for x in r.rules if x.id == "R04").message.uk


def test_questionnaire_match(expected):
    e = expected["01_clean"]
    q = Questionnaire.model_validate_json((ROOT / "samples" / "01_clean.questionnaire.json").read_text("utf-8"))
    r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]), questionnaire=q)
    assert next(x for x in r.rules if x.id == "R16").status == Status.PASS


def test_result_is_reproducible(expected):
    e = expected["02_complex_ownership"]
    a = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]))
    b = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]))
    assert a.rules == b.rules and a.versions == b.versions
