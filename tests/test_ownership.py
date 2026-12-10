from app.extract.schema import Founder
from app.ownership.graph import build
from tests.helpers import EV, profile


class FakeEdr:
    name = "fake"

    def __init__(self, data):
        self.data = data

    def get(self, code):
        return self.data.get(code)


def test_two_level_chain_and_multiple_paths():
    # target <- A (60%) <- P1 100% ; target <- B (40%) <- P1 50%, P2 50%  => P1 = 80%, P2 = 20%
    edr = FakeEdr({
        "11111111": {"founders": [{"name": "P1", "kind": "person", "share": 100}]},
        "22222222": {"founders": [{"name": "P1", "kind": "person", "share": 50},
                                  {"name": "P2", "kind": "person", "share": 50}]},
    })
    p = profile(founders=[Founder(name="A", kind="legal", code="11111111", country="UA", share_pct=60, evidence=EV),
                          Founder(name="B", kind="legal", code="22222222", country="UA", share_pct=40, evidence=EV)])
    r = build(p, edr)
    got = {o.name: o.effective_pct for o in r.owners}
    assert got == {"P1": 80.0, "P2": 20.0} and r.coverage_pct == 100.0 and not r.unresolved


def test_cycle_does_not_loop():
    edr = FakeEdr({"11111111": {"founders": [{"name": "B", "kind": "legal", "code": "22222222", "share": 100}]},
                   "22222222": {"founders": [{"name": "A", "kind": "legal", "code": "11111111", "share": 100}]}})
    p = profile(founders=[Founder(name="A", kind="legal", code="11111111", country="UA", share_pct=100, evidence=EV)])
    r = build(p, edr)
    assert r.owners == [] and r.unresolved
