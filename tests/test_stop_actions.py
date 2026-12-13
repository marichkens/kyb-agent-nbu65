"""STOP cases: the procedure by list kind (Annex 14 vs sanctions), the legal ground from the config
(Annex 12 p. 8), and the reminder of when to inform the SUO (Annex 12 pp. 3, 5)."""

from datetime import date

from app.enrich.screening import Hit
from app.extract.schema import Founder, LegalStatus
from app.rules import engine, r03, r09, r11
from app.rules.base import Status
from app.scoring import aggregate, set_stop_deadlines
from tests.helpers import EV, ctx, profile, sv


def hit(list_name, score=100.0, full=True, subject="S"):
    return Hit(subject=subject, subject_role="kbv", list_name=list_name, entry_id="T1", entry_name="E",
               matched_variant="E", score=score, full_name_match=full)


def test_terrorist_list_match_requires_freezing():
    f = r09.check(ctx(sanctions_hits=[hit("TEST-TERROR")]))
    assert f.status == Status.STOP and f.stop_actions[0].kind == "terrorist_list"
    assert "заморозити активи" in f.stop_actions[0].action.uk and "дод. 21" in f.stop_actions[0].action.uk


def test_each_list_kind_gets_its_own_action_terrorist_first():
    f = r09.check(ctx(sanctions_hits=[hit("TEST-EU", subject="A"), hit("TEST-NSDC", subject="B"),
                                      hit("TEST-TERROR", subject="C")]))
    assert [a.kind for a in f.stop_actions] == ["terrorist_list", "sanctions_nsdc", "sanctions_foreign"]


def test_unknown_list_falls_back_to_default_kind():
    assert r09.check(ctx(sanctions_hits=[hit("SOME-NEW-LIST")])).stop_actions[0].kind == "sanctions_foreign"


def test_partial_terrorist_match_warns_with_annex14_note():
    f = r09.check(ctx(sanctions_hits=[hit("TEST-TERROR", score=85, full=False)]))
    assert f.status == Status.WARN and "дод. 14 п. 2 пп. 3" in f.notes[0].uk


def test_legal_ground_is_never_invented():
    c = ctx(sanctions_hits=[hit("TEST-NSDC")])
    assert r09.check(c).stop_actions[0].law_ref is None
    c.cfg = {**c.cfg, "stop_actions": {**c.cfg["stop_actions"],
                                       "sanctions_nsdc": {**c.cfg["stop_actions"]["sanctions_nsdc"], "law_ref": "ст. 15 ч. X"}}}
    assert r09.check(c).stop_actions[0].law_ref == "ст. 15 ч. X"


def test_r03_and_r11_carry_actions():
    assert r03.check(ctx(profile(status=sv(LegalStatus.terminated)))).stop_actions[0].kind == "terminated"
    p = profile(founders=[Founder(name="X", kind="legal", country="RU", share_pct=100, evidence=EV)])
    assert r11.check(ctx(p)).stop_actions[0].kind == "aggressor"


def test_deadlines_immediately_and_next_working_day_over_weekend():
    c = ctx(sanctions_hits=[hit("TEST-TERROR", subject="A"), hit("TEST-EU", subject="B")])
    v = aggregate(engine.run(c), c.cfg)
    friday = date(2026, 12, 11)
    set_stop_deadlines(v, friday)
    by = {a.kind: a.deadline for a in v.stop_actions}
    assert by == {"terrorist_list": friday, "sanctions_foreign": date(2026, 12, 14)}
    assert v.decision == "stop_escalate" and v.risk_level == "unacceptable"


def test_terminated_has_no_suo_deadline():
    c = ctx(profile(status=sv(LegalStatus.terminated)))
    v = aggregate(engine.run(c), c.cfg)
    set_stop_deadlines(v, date(2026, 12, 9))
    assert v.stop_actions[0].deadline is None


def test_no_client_documents_on_stop():
    c = ctx(sanctions_hits=[hit("TEST-TERROR")])
    assert aggregate(engine.run(c), c.cfg).documents == []
