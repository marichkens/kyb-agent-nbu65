"""Purpose and nature of the relationship (R18; Annex 1 pp. 5, 5-1), related criteria, draft questionnaire
(Annex 23) and the next update date (Annex 1 p. 13)."""

from datetime import date
from pathlib import Path

from app.extract.schema import Questionnaire
from app.pipeline import run_check
from app.rules import r12, r14, r18
from app.rules.base import Status
from app.scoring import Verdict, set_next_review
from tests.helpers import ctx

ROOT = Path(__file__).resolve().parents[1]
FULL = dict(activity_description="Оптова торгівля зерном", services=["розрахунковий рахунок"],
            sources_of_funds="виручка", max_monthly_turnover_uah=1_000_000, annual_revenue_uah=20_000_000, employees=10)


def test_r18_needs_questionnaire():
    f = r18.check(ctx())
    assert f.status == Status.NA and "дод. 1 п. 5" in f.documents[0].uk


def test_r18_complete_and_plausible_passes():
    assert r18.check(ctx(questionnaire=Questionnaire(**FULL))).status == Status.PASS


def test_r18_missing_fields():
    f = r18.check(ctx(questionnaire=Questionnaire(**{**FULL, "sources_of_funds": None, "services": []})))
    assert f.status == Status.WARN and "джерела надходження коштів" in f.uk and "послуги банку" in f.uk


def test_r18_volume_out_of_proportion_to_revenue():
    f = r18.check(ctx(questionnaire=Questionnaire(**{**FULL, "max_monthly_turnover_uah": 10_000_000})))
    assert f.status == Status.WARN and "6.0 раза" in f.uk and "дод. 1 п. 5-1" in f.documents[-1].uk


def test_r18_large_volume_without_revenue_asks_for_evidence():
    q = Questionnaire(**{**FULL, "annual_revenue_uah": None, "max_monthly_turnover_uah": 8_000_000})
    assert "без даних про дохід" in r18.check(ctx(questionnaire=q)).uk
    q = Questionnaire(**{**FULL, "annual_revenue_uah": None, "max_monthly_turnover_uah": 500_000})
    assert r18.check(ctx(questionnaire=q)).status == Status.PASS


def test_public_procurement_flag_is_an_annex19_criterion():
    f = r12.check(ctx(questionnaire=Questionnaire(**FULL, public_procurement=True)))
    assert f.status == Status.WARN and "державних закупівлях" in f.uk


def test_no_staff_with_large_volume_is_a_shell_criterion():
    f = r14.check(ctx(questionnaire=Questionnaire(**{**FULL, "employees": 0, "max_monthly_turnover_uah": 2_000_000})))
    assert f.status == Status.WARN and "немає працівників" in f.uk


def test_next_review_by_risk_level():
    th = ctx().th
    v = Verdict(score=0, risk_level="high", risk_label={"uk": "", "en": ""}, decision="request_docs",
                decision_label={"uk": "", "en": ""}, counts={}, documents=[], manual_review=False)
    for level, expected in [("high", date(2027, 12, 9)), ("medium", date(2029, 12, 9)), ("low", date(2031, 12, 9))]:
        v.risk_level = level
        set_next_review(v, date(2026, 12, 9), th)
        assert v.next_review == expected
    v.risk_level, v.next_review = "unacceptable", None
    set_next_review(v, date(2026, 12, 9), th)
    assert v.next_review is None


def _run(case, expected):
    e = expected[case]
    q = Questionnaire.model_validate_json((ROOT / "samples" / f"{case}.questionnaire.json").read_text("utf-8"))
    return run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]), questionnaire=q,
                     extractor="parser")


def test_anketa_draft_has_all_annex23_items_with_sources(expected):
    r = _run("01_clean", expected)
    nos = [a.no for a in r.anketa]
    assert nos == [str(i) for i in range(1, 32)] + ["31-1", "32", "33", "34"]
    by = {a.no: a for a in r.anketa}
    assert by["6"].source == "extract" and by["6"].evidence is not None and by["6"].value == "41827369"
    assert by["27"].source == "questionnaire" and by["31-1"].value.startswith("3 000 000")
    assert by["3"].source == "officer" and by["3"].value is None
    assert "розбіжностей з ЄДР немає" in by["21"].value
    assert r.verdict.next_review == date(2031, 12, 9)


def test_e2e_shell_case_with_questionnaire(expected):
    r = _run("07_shell_indicators", expected)
    flagged = {x.id for x in r.rules if x.status == Status.WARN}
    assert {"R12", "R14", "R18"} <= flagged
    assert r.verdict.risk_level == "high" and r.verdict.next_review == date(2027, 12, 9)
