"""Stage 6: PEP details and former PEPs (Annex 9), executive body (Annex 2 p. 26), foreign powers of
attorney (Annex 2 pp. 22–23), extract freshness as secondary to the register (R01)."""

from datetime import date
from pathlib import Path

from app.enrich.screening import Hit
from app.extract.schema import Person, Questionnaire, Representative
from app.pipeline import run_check
from app.rules import r05, r10, r15
from app.rules.base import Status
from app.rules.r10 import months_before
from tests.helpers import EV, ctx, profile

ROOT = Path(__file__).resolve().parents[1]


def pep(left=None, category="domestic"):
    return Hit(subject="S", subject_role="kbv", list_name="pep", entry_id="P1", entry_name="E", matched_variant="E",
               score=100, category=category, position="заступник міністра", left_office=left)


def test_current_pep_needs_approval_and_source_of_wealth():
    f = r10.check(ctx(pep_hits=[pep()]))
    assert f.status == Status.WARN and "заступник міністра" in f.uk
    assert "дозволу керівника банку" in f.notes[0].uk and "статків" in f.documents[0].uk


def test_former_pep_within_12_months_is_still_pep():
    assert r10.check(ctx(pep_hits=[pep(left=date(2026, 8, 15))])).status == Status.WARN


def test_former_pep_over_12_months_is_criterion_only():
    f = r10.check(ctx(pep_hits=[pep(left=date(2025, 3, 31))]))
    assert f.status == Status.PASS and not f.documents and "понад 12 міс." in f.criteria[0].uk


def test_months_before_handles_month_ends():
    assert months_before(date(2026, 12, 9), 12) == date(2025, 12, 9)
    assert months_before(date(2024, 2, 29), 12) == date(2023, 2, 28)


def test_collegial_executive_body_needs_members():
    p = profile(head=Person(name="X", role="голова правління", evidence=EV))
    f = r05.check(ctx(p))
    assert f.status == Status.WARN and "дод. 2 п. 26" in f.documents[0].uk


def test_single_person_body_passes():
    assert "одноосібний" in r05.check(ctx()).uk


def test_foreign_power_of_attorney_needs_legalization():
    rep = Representative(name="R", issued_abroad=True, legalized=False, notarized_translation=False)
    f = r15.check(ctx(questionnaire=Questionnaire(representative=rep)))
    assert f.status == Status.WARN and "легалізація / апостиль" in f.uk and "переклад" in f.uk


def test_electronically_verified_powers_need_no_paper():
    rep = Representative(name="R", issued_abroad=True, verified_electronically=True)
    f = r15.check(ctx(questionnaire=Questionnaire(representative=rep)))
    assert f.status == Status.PASS and not f.documents and "перевірено електронно" in f.uk


def test_domestic_power_of_attorney_is_requested():
    f = r15.check(ctx(questionnaire=Questionnaire(representative=Representative(name="R"))))
    assert f.status == Status.PASS and "довіреність" in f.documents[0].uk.lower()


def test_pep_who_is_founder_and_ubo_is_screened(expected):
    e = expected["09_pep_collegial"]
    q = Questionnaire.model_validate_json((ROOT / "samples" / "09_pep_collegial.questionnaire.json").read_text("utf-8"))
    r = run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]), questionnaire=q, extractor="parser")
    assert {h.subject for h in r.pep_hits} == {"ГРИЦАЙ ОЛЕКСАНДРА ВІКТОРІВНА", "РОМАНЮК ІГОР СТЕПАНОВИЧ"}
    by = {x.id: x for x in r.rules}
    assert by["R10"].status == Status.WARN and by["R15"].status == Status.WARN and by["R05"].status == Status.WARN
    a = {i.no: i.value for i in r.anketa}
    assert "колегіальний" in a["19"] and "представник: ШЕВЧУК" in a["18"] and "дата дозволу" in a["23"]
