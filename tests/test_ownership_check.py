"""Client-submitted ownership structure vs the register (Reg. 65, Annex 4 pp. 2(1), 2-1, 3, 6; Annex 6 p. 4(1))."""

from datetime import date
from pathlib import Path

from app.extract.schema import ClientOwnership, DeclaredUbo, OwnershipLink, Questionnaire
from app.ownership.compare import add_working_days, compare
from app.ownership.graph import build_declared
from app.pipeline import run_check
from app.rules import r06, r07
from app.rules.base import Status
from app.scoring import Verdict, add_edd_notes
from tests.helpers import ctx, ownership, profile, sv

ROOT = Path(__file__).resolve().parents[1]
KOV = "КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА"
AS_OF = date(2026, 12, 9)


def structure(links, ubos, received=date(2026, 12, 7)):
    return ClientOwnership(received_on=received, links=[OwnershipLink(**x) for x in links],
                           beneficiaries=[DeclaredUbo(**x) for x in ubos])


def check_with(cs, p=None, reg=None):
    p = p or profile()
    reg = reg or ownership()
    client = build_declared(cs, "ТОВ")
    cmp = compare(cs, client, reg, p, ctx().th, AS_OF)
    return cmp, ctx(p, ownership=reg, client_ownership=client, ownership_check=cmp)


def test_working_days_skip_weekends():
    assert add_working_days(date(2026, 12, 7), 5) == date(2026, 12, 14)  # Mon -> next Mon
    assert add_working_days(date(2026, 12, 11), 1) == date(2026, 12, 14)  # Fri -> Mon


def test_declared_graph_computes_indirect_shares_and_undisclosed_holdings():
    cs = structure([{"owner": "HOLD", "kind": "legal", "code": "1", "share_pct": 100},
                    {"owner": "А", "owned": "1", "share_pct": 60},
                    {"owner": "OFF LTD", "kind": "legal", "code": "2", "owned": "1", "share_pct": 40}], [])
    g = build_declared(cs, "ТОВ")
    assert {o.name: o.effective_pct for o in g.owners} == {"А": 60.0}
    assert [u["name"] for u in g.unresolved] == ["OFF LTD"]


def test_matching_structure_passes_and_records_check_date():
    cmp, c = check_with(structure([{"owner": KOV, "share_pct": 100}], [{"name": KOV, "share_pct": 100}]))
    assert cmp.discrepancies == [] and cmp.deadline == date(2026, 12, 14)
    f = r07.check(c)
    assert f.status == Status.PASS and "09.12.2026" in f.uk and not f.documents


def test_missing_ubo_and_share_mismatch_are_discrepancies_with_note():
    cs = structure([{"owner": KOV, "share_pct": 90}], [])
    cmp, c = check_with(cs)
    kinds = {d.kind for d in cmp.discrepancies}
    assert {"founder_share", "kbv", "effective_share"} <= kinds
    f = r07.check(c)
    assert f.status == Status.WARN and f.notes and "дод. 23 п. 21–22" in f.notes[0].uk


def test_client_discloses_beyond_registry_requires_foreign_extracts():
    reg = ownership()
    reg.unresolved = [{"name": "ARVELIA LTD", "country": "CY"}]
    reg.owners = []
    cs = structure([{"owner": "ARVELIA LTD", "kind": "legal", "code": "HE1", "country": "CY", "share_pct": 100},
                    {"owner": "NIKOLAOU ANDREAS", "owned": "HE1", "share_pct": 100}],
                   [{"name": "NIKOLAOU ANDREAS", "share_pct": 100}])
    p = profile(beneficiaries=[], founders=[])
    cmp, c = check_with(cs, p, reg)
    assert cmp.disclosed_beyond_registry == ["NIKOLAOU ANDREAS"]
    f = r07.check(c)
    assert any("іноземних реєстрів" in d.uk for d in f.documents)


def test_without_client_structure_r07_requests_it():
    f = r07.check(ctx())
    assert f.status == Status.PASS and "не отримано" in f.uk
    assert any("дод. 22" in d.uk for d in f.documents)


def test_r06_listed_issuer_absence():
    f = r06.check(ctx(profile(beneficiaries=[], kbv_absence_reason=sv("дочірнє підприємство публічного емітента"))))
    assert f.status == Status.WARN and "дод. 4 п. 6" in f.uk and "лістингу" in f.documents[0].uk


def test_edd_note_lists_minor_owners_only_for_high_risk():
    own = ownership(**{"А": 80.0, "Б": 15.0, "В": 2.0})
    v = Verdict(score=0, risk_level="high", risk_label={"uk": "", "en": ""}, decision="request_docs",
                decision_label={"uk": "", "en": ""}, counts={}, documents=[], manual_review=False)
    add_edd_notes(v, own, ctx().th)
    assert len(v.notes) == 1 and "Б 15.00%" in v.notes[0].uk and "В 2" not in v.notes[0].uk
    v.notes, v.risk_level = [], "medium"
    add_edd_notes(v, own, ctx().th)
    assert v.notes == []


def _run(case, expected):
    e = expected[case]
    q = Questionnaire.model_validate_json((ROOT / "samples" / f"{case}.questionnaire.json").read_text("utf-8"))
    return run_check(ROOT / "samples" / e["file"], as_of=date.fromisoformat(e["as_of"]), questionnaire=q,
                     extractor="parser")


def test_e2e_clean_structure_matches(expected):
    r = _run("01_clean", expected)
    assert r.ownership_check.discrepancies == [] and r.verdict.decision == "proceed"


def test_e2e_complex_client_hides_third_participant(expected):
    r = _run("02_complex_ownership", expected)
    assert [d.subject for d in r.ownership_check.discrepancies] == ["САВЧУК ОЛЕГ ВІКТОРОВИЧ"]
    assert any("09.12.2026" in n.uk for n in r.verdict.notes)


def test_e2e_nonresident_client_discloses_ubo(expected):
    r = _run("03_nonresident", expected)
    assert r.ownership_check.disclosed_beyond_registry == ["NIKOLAOU ANDREAS"]
    assert r.verdict.risk_level == "high"
