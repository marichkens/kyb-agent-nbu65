"""R14 shell-company criteria (Reg. 65, Annex 19 I.5; Annex 1 pp. 6-8) and the risk floor."""

from datetime import date

from app.extract.schema import Beneficiary, Change, Founder, Kved, Person, Sourced
from app.rules import engine, r14
from app.rules.base import Status
from app.scoring import aggregate
from tests.helpers import EV, ctx, ownership, profile, sv

KOV = "КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА"
MASS_ADDR = "04070, м. Київ, вул. Лугова, буд. 17, офіс 3"


def owner_director(share=100.0, **kw):
    """The UBO is also the director and the only signatory."""
    return profile(head=Person(name=KOV, role="директор", since=date(2020, 1, 1), evidence=EV),
                   signatories=[Person(name=KOV, role="керівник", evidence=EV)],
                   beneficiaries=[Beneficiary(name=KOV, citizenship="UA", share_pct=share, evidence=EV)], **kw)


def test_clean_profile_has_no_criteria():
    f = r14.check(ctx())
    assert f.status == Status.PASS and f.risk_floor is None


def test_owner_director_alone_is_weak_and_passes():
    f = r14.check(ctx(owner_director()))
    assert f.status == Status.PASS and "Окремо не є підставою" in f.uk


def test_single_strong_criterion_warns_with_annex1_documents():
    f = r14.check(ctx(profile(address=sv(MASS_ADDR))))
    assert f.status == Status.WARN and f.risk_floor is None
    docs = [d.uk for d in f.documents]
    assert any("аудит" in d for d in docs) and any("масової реєстрації" in d for d in docs)


def test_business_centre_is_not_a_mass_address():
    f = r14.check(ctx(profile(address=sv("01001, м. Київ, вул. Хрещатик, буд. 100, офіс 512"))))
    assert f.status == Status.PASS


def test_two_criteria_raise_risk_floor_to_high_and_add_note():
    c = ctx(owner_director(address=sv(MASS_ADDR)))
    f = r14.check(c)
    assert f.status == Status.WARN and f.risk_floor == "high" and f.notes
    v = aggregate(engine.run(c), c.cfg)
    assert v.risk_level == "high" and v.decision == "request_docs"
    assert any("неприйнятно високий" in n.uk for n in v.notes)


def test_limited_powers_of_majority_owner_director():
    p = owner_director(share=80, authority_limits=sv("Правочини понад 100 000 грн — за рішенням загальних зборів"))
    f = r14.check(ctx(p))
    assert "обмежено статутом" in f.uk and f.risk_floor == "high"  # with kbv_is_officer: 2 criteria


def test_offshore_founder():
    p = profile(founders=[Founder(name="ALBA LTD", kind="legal", country="VG", share_pct=100, evidence=EV)])
    assert "офшорній зоні" in r14.check(ctx(p)).uk


def test_director_age_and_occupied_territory_only_when_stated():
    head = Person(name="ІВАНОВ ІВАН", since=date(2020, 1, 1), evidence=EV,
                  birth_date=sv(date(2008, 3, 1)), address=sv("м. Севастополь, вул. Морська, 1"))
    f = r14.check(ctx(profile(head=head)))
    assert "вік керівника 18" in f.uk and "окупованій" in f.uk and f.risk_floor == "high"
    no_data = Person(name="ІВАНОВ ІВАН", since=date(2020, 1, 1), evidence=EV, birth_date=Sourced(), address=Sourced())
    assert r14.check(ctx(profile(head=no_data))).status == Status.PASS


def test_repeated_changes_within_lookback():
    hist = [Change(date=date(2026, 3, 1), kind="head", evidence=EV), Change(date=date(2025, 9, 1), kind="head", evidence=EV),
            Change(date=date(2019, 1, 1), kind="head", evidence=EV)]
    f = r14.check(ctx(profile(change_history=hist)))
    assert f.status == Status.WARN and "2 зміни керівника" in f.uk


def test_transparent_holding_is_exempt():
    p = owner_director(address=sv(MASS_ADDR), kved=[Kved(code="64.20", name="холдинг", primary=True, evidence=EV)])
    f = r14.check(ctx(p, ownership=ownership(**{KOV: 100.0})))
    assert f.status == Status.PASS and "дод. 1 п. 7" in f.uk


def test_floor_never_lowers_and_stop_still_wins():
    c = ctx(owner_director(address=sv(MASS_ADDR)), sanctions_hits=[])
    res = engine.run(c)
    for r in res:
        if r.id == "R03":
            r.status, r.points = Status.STOP, 100
    v = aggregate(res, c.cfg)
    assert v.risk_level == "unacceptable" and v.decision == "stop_escalate"
