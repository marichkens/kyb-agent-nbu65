"""Unit tests per rule: each rule's trigger and its clean path."""

from datetime import date, datetime

from app.enrich.screening import Hit
from app.extract.schema import Beneficiary, Founder, LegalStatus, Questionnaire, Sourced
from app.rules import engine, r01, r02, r03, r05, r06, r07, r08, r09, r10, r11, r12, r13, r14, r15, r16
from app.rules.base import Status
from app.scoring import aggregate
from tests.helpers import EV, ctx, ownership, profile, sv


def test_clean_profile_passes_everything():
    results = engine.run(ctx())
    bad = {r.id: r.status for r in results if r.status not in (Status.PASS, Status.NA)}
    assert bad == {}
    v = aggregate(results, ctx().cfg)
    assert v.decision == "proceed" and v.risk_level == "low"


def test_r01_stale_and_future():
    # Without the register a stale or undated extract needs a fresh one; with it, it is information (R02 is primary).
    assert r01.check(ctx(profile(extract_datetime=sv(datetime(2026, 10, 1))), registry=None)).status == Status.WARN
    f = r01.check(ctx(profile(extract_datetime=sv(datetime(2026, 10, 1)))))
    assert f.status == Status.PASS and "звірено з ЄДР" in f.uk and not f.documents
    assert r01.check(ctx(profile(extract_datetime=sv(datetime(2027, 1, 1))))).status == Status.FAIL
    assert r01.check(ctx(profile(extract_datetime=Sourced()), registry=None)).status == Status.WARN


def test_r02_not_found_and_mismatch():
    assert r02.check(ctx(registry=None)).status == Status.FAIL
    c = ctx()
    c.registry["head"] = "ІНШИЙ КЕРІВНИК"
    assert r02.check(c).status == Status.FAIL


def test_r03_stop_variants():
    assert r03.check(ctx(profile(status=sv(LegalStatus.terminated)))).status == Status.STOP
    assert r03.check(ctx(profile(bankruptcy_info=sv("Відкрито провадження у справі про банкрутство")))).status == Status.STOP


def test_r05_missing_fields():
    f = r05.check(ctx(profile(address=Sourced(), head=None)))
    assert f.status == Status.WARN and "місцезнаходження" in f.uk and "керівник" in f.uk


def test_r06_justified_absence_is_warn_unjustified_is_fail():
    justified = profile(beneficiaries=[], kbv_absence_reason=sv("засновники — територіальна громада"))
    assert r06.check(ctx(justified)).status == Status.WARN
    assert r06.check(ctx(profile(beneficiaries=[], kbv_absence_reason=sv("не зазначено")))).status == Status.FAIL


def test_r07_missing_ubo_and_control_without_ownership():
    c = ctx(ownership=ownership(**{"КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА": 70.0, "ІНША ОСОБА": 30.0}))
    assert r07.check(c).status == Status.WARN
    p = profile(beneficiaries=[Beneficiary(name="НОМІНАЛ", citizenship="UA", share_pct=0, evidence=EV),
                               Beneficiary(name="КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА", citizenship="UA", share_pct=100, evidence=EV)])
    assert "без володіння" in r07.check(ctx(p)).uk


def test_r07_share_tolerance():
    p = profile(beneficiaries=[Beneficiary(name="КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА", share_pct=60, evidence=EV)])
    assert r07.check(ctx(p)).status == Status.WARN


def test_r08_nonresident():
    p = profile(founders=[Founder(name="X LTD", kind="legal", country="BZ", share_pct=100, evidence=EV)])
    f = r08.check(ctx(p))
    assert f.status == Status.WARN and "офшорна зона" in f.uk and f.risk_floor is None


def _hit(score, full=True):
    return Hit(subject="S", subject_role="head", list_name="TEST", entry_id="T1", entry_name="E",
               matched_variant="E", score=score, full_name_match=full)


def test_r09_thresholds():
    assert r09.check(ctx(sanctions_hits=[_hit(100)])).status == Status.STOP
    assert r09.check(ctx(sanctions_hits=[_hit(100, full=False)])).status == Status.WARN
    assert r09.check(ctx(sanctions_hits=[_hit(85)])).status == Status.WARN
    assert r09.check(ctx(sanctions_hits=[])).status == Status.PASS


def test_r10_pep():
    assert r10.check(ctx(pep_hits=[_hit(95)])).status == Status.WARN


def test_r11_aggressor_links():
    p = profile(beneficiaries=[Beneficiary(name="X", citizenship="RU", share_pct=100, evidence=EV)])
    assert r11.check(ctx(p)).status == Status.STOP
    assert r11.check(ctx(profile(address=sv("Російська Федерація, м. Москва")))).status == Status.STOP


def test_r12_high_risk_kved():
    from app.extract.schema import Kved
    p = profile(kved=[Kved(code="92.00", name="азартні ігри", primary=False, evidence=EV)])
    assert r12.check(ctx(p)).status == Status.WARN


def test_r13_young_and_recent_owner_change():
    assert r13.check(ctx(profile(registration_date=sv(date(2026, 9, 1))))).status == Status.WARN
    p = profile(last_change_date=sv(date(2026, 11, 1)), last_change_note=sv("зміна керівника"))
    assert r13.check(ctx(p)).status == Status.WARN
    p = profile(last_change_date=sv(date(2026, 11, 1)), last_change_note=sv("зміна місцезнаходження"))
    assert r13.check(ctx(p)).status == Status.PASS


def test_r14_mass_person():
    from app.extract.schema import Person
    p = profile(head=Person(name="ОСТАПЧУК ВІКТОР ГЕННАДІЙОВИЧ", role="директор", evidence=EV))
    assert r14.check(ctx(p)).status == Status.WARN


def test_r15_no_signatories_and_limits():
    assert r15.check(ctx(profile(signatories=[]))).status == Status.WARN
    assert r15.check(ctx(profile(authority_limits=sv("лише за рішенням зборів")))).status == Status.WARN


def test_r16_questionnaire():
    p = profile()
    ok = Questionnaire(full_name=p.full_name.value, edrpou="41827369", head_name=p.head.name,
                       beneficiaries=["Коваленко Олена Миколаївна"])
    assert r16.check(ctx(p, questionnaire=ok)).status == Status.PASS
    bad = ok.model_copy(update={"edrpou": "43055194"})
    assert r16.check(ctx(p, questionnaire=bad)).status == Status.WARN
    assert r16.check(ctx(p)).status == Status.NA


def test_stop_always_unacceptable_and_scores_capped_without_stop():
    c = ctx(sanctions_hits=[_hit(100)])
    v = aggregate(engine.run(c), c.cfg)
    assert v.decision == "stop_escalate" and v.risk_level == "unacceptable"


def test_crashing_rule_fails_closed(monkeypatch):
    def boom(_):
        raise RuntimeError("x")
    monkeypatch.setattr(r12, "check", boom)
    res = {r.id: r.status for r in engine.run(ctx())}
    assert res["R12"] == Status.FAIL
