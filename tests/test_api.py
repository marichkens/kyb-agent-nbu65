from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]


def _client():
    import importlib

    import app.api as api
    importlib.reload(api)  # pick up the per-test data dir
    return TestClient(api.app)


def test_full_flow():
    c = _client()
    with open(ROOT / "samples" / "04_sanctions_hit.pdf", "rb") as f:
        r = c.post("/checks", files={"file": ("04.pdf", f, "application/pdf")}, data={"as_of": "2026-12-09"})
    assert r.status_code == 200 and r.json()["decision"] == "stop_escalate"
    cid = r.json()["id"]
    assert c.get(f"/checks/{cid}").json()["verdict"]["risk_level"] == "unacceptable"
    html = c.get(f"/checks/{cid}/report?lang=en")
    assert html.status_code == 200 and "Match with an NSDC sanctions list" in html.text and "Inform the SUO by" in html.text
    pdf = c.get(f"/checks/{cid}/report?lang=uk&format=pdf")
    assert pdf.content.startswith(b"%PDF")
    assert c.post(f"/checks/{cid}/decision", json={"officer": "t", "decision": "escalate"}).status_code == 200
    assert c.get("/checks").json()[0]["id"] == cid


def test_rejects_non_pdf_and_bad_questionnaire():
    c = _client()
    assert c.post("/checks", files={"file": ("x.txt", b"hello", "text/plain")}).status_code == 415
    with open(ROOT / "samples" / "01_clean.pdf", "rb") as f:
        r = c.post("/checks", files={"file": ("01.pdf", f, "application/pdf")}, data={"questionnaire": "{bad"})
    assert r.status_code == 422
