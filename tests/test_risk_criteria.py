"""Annex 19 risk criteria: activity (R12), geography (R08), legal form and structure (R17); p. 60 floors; p. 66 list."""

from app.extract.schema import Beneficiary, ClientOwnership, Founder, Kved, OwnershipLink, Questionnaire
from app.ownership.graph import build_declared
from app.rules import engine, r08, r12, r17
from app.rules.base import Status
from app.scoring import aggregate
from tests.helpers import EV, ctx, profile, sv


def kved(code, name="x", primary=True):
    return Kved(code=code, name=name, primary=primary, evidence=EV)


def test_r12_warn_category_with_basis():
    f = r12.check(ctx(profile(kved=[kved("92.00")])))
    assert f.status == Status.WARN and "азартні ігри" in f.uk and "дод. 19 розд. I п. 3 пп. 4" in f.criteria[0].uk


def test_r12_info_category_is_recorded_without_points():
    f = r12.check(ctx(profile(kved=[kved("62.01", "Комп'ютерне програмування")])))
    assert f.status == Status.PASS and f.criteria and "важко документально" in f.criteria[0].uk


def test_r12_virtual_assets_by_keyword_forces_high_risk():
    c = ctx(profile(kved=[kved("66.19", "Послуги, пов'язані з обігом віртуальних активів")]))
    f = r12.check(c)
    assert f.status == Status.WARN and f.risk_floor == "high" and "віртуальними активами" in f.uk
    assert aggregate(engine.run(c), c.cfg).risk_level == "high"  # p. 60(1), regardless of points
    assert any("Ліцензії" in d.uk for d in f.documents)


def test_r12_npo_by_legal_form_but_not_condominium():
    npo = profile(legal_form=sv("ГРОМАДСЬКА ОРГАНІЗАЦІЯ"), kved=[kved("01.11")])
    assert "неприбуткова" in r12.check(ctx(npo)).uk
    osbb = profile(legal_form=sv("ОБ'ЄДНАННЯ СПІВВЛАСНИКІВ БАГАТОКВАРТИРНОГО БУДИНКУ"), kved=[kved("01.11")])
    assert r12.check(ctx(osbb)).status == Status.PASS


def test_r08_lists_and_fatf_black_floor():
    p = profile(founders=[Founder(name="X", kind="legal", country="KP", share_pct=100, evidence=EV)])
    f = r08.check(ctx(p))
    assert f.risk_floor == "high" and "чорний список FATF" in f.uk and "перелік Єврокомісії" in f.uk
    assert any("розд. IV п. 60 пп. 4" in c.uk for c in f.criteria)


def test_r08_counts_non_residents_from_client_structure():
    q = Questionnaire(ownership=ClientOwnership(links=[OwnershipLink(owner="ALBA LTD", kind="legal", country="SC",
                                                                     share_pct=100)]))
    f = r08.check(ctx(questionnaire=q))
    assert f.status == Status.WARN and "за даними клієнта ALBA LTD" in f.uk


def test_r17_markers():
    p = profile(ownership_structure_note=sv("Частка 30% належить довірчому власнику (trust) в інтересах родини"))
    f = r17.check(ctx(p))
    assert f.status == Status.WARN and "трастові" in f.uk
    p = profile(founders=[Founder(name="NOMINEE SERVICES LTD", kind="legal", country="CY", share_pct=100, evidence=EV)])
    assert "номінального" in r17.check(ctx(p)).uk


def test_r17_unusually_complex_client_structure():
    cs = ClientOwnership(links=[
        OwnershipLink(owner="A", kind="legal", code="1", share_pct=100),
        OwnershipLink(owner="B", kind="legal", code="2", owned="1", share_pct=100),
        OwnershipLink(owner="C", kind="legal", code="3", owned="2", share_pct=100),
        OwnershipLink(owner="ПЕТРЕНКО", owned="3", share_pct=100)])
    c = ctx(client_ownership=build_declared(cs, 'ТОВ "ТЕСТ"'))
    f = r17.check(c)
    assert f.status == Status.WARN and "3 рівні" in f.uk and "дод. 6 п. 4 пп. 3" in f.documents[0].uk


def test_new_client_and_criteria_list_in_verdict():
    c = ctx(profile(kved=[kved("92.00")], beneficiaries=[Beneficiary(name="КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА",
                                                                       citizenship="UA", share_pct=100, evidence=EV)]))
    v = aggregate(engine.run(c), c.cfg)
    rules = [x.rule for x in v.criteria]
    assert "R12" in rules and "R17" in rules
    assert any("новий клієнт" in x.text.uk for x in v.criteria)


def test_clean_profile_only_records_new_client():
    v = aggregate(engine.run(ctx()), ctx().cfg)
    assert [x.rule for x in v.criteria] == ["R17"] and v.decision == "proceed"
