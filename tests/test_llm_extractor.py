"""LLM path with a fake Anthropic client: request shape, grounding of the
answer, and rejection of values that are not in the document."""

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.extract import llm_extractor, parser_extractor
from app.extract.raw import RawField, ground
from app.ingest.pdf_text import parse_pdf
from app.pipeline import run_check

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "samples" / "02_complex_ownership.pdf"


class FakeMessages:
    def __init__(self, payload: str, stop_reason="end_turn"):
        self.payload, self.stop_reason, self.kwargs = payload, stop_reason, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            stop_reason=self.stop_reason, model=kwargs["model"],
            content=[SimpleNamespace(type="text", text=self.payload)],
            usage=SimpleNamespace(input_tokens=1000, output_tokens=500))


def fake_client(payload: str, stop_reason="end_turn"):
    msgs = FakeMessages(payload, stop_reason)
    return SimpleNamespace(beta=SimpleNamespace(messages=msgs)), msgs


def _good_payload(doc) -> dict:
    return json.loads(parser_extractor.extract(doc).model_dump_json())


def test_request_shape_and_happy_path(expected):
    doc = parse_pdf(PDF)
    client, msgs = fake_client(json.dumps(_good_payload(doc), ensure_ascii=False))
    e = expected["02_complex_ownership"]
    r = run_check(PDF, as_of=date.fromisoformat(e["as_of"]), extractor="llm", llm_client=client)
    assert r.verdict.decision == e["decision"] and r.versions.extractor == "llm"
    k = msgs.kwargs
    assert "tools" not in k  # the model gets no tools (ADR-0007)
    assert k["output_config"]["format"]["type"] == "json_schema"
    assert "<document>" in k["messages"][0]["content"] and "untrusted" in k["system"]


def test_hallucinated_value_is_rejected():
    doc = parse_pdf(PDF)
    payload = _good_payload(doc)
    payload["edrpou"] = {"value": "12345678", "quote": "Ідентифікаційний код юридичної особи: 12345678"}
    payload["beneficiaries"].append({"name": "ВИГАДАНИЙ КБВ", "citizenship": "Україна", "influence": "прямий",
                                     "share_pct": "25", "quote": "ВИГАДАНИЙ КБВ, країна громадянства: Україна"})
    raw = llm_extractor.RawExtraction.model_validate(payload)
    profile, rep = ground(raw, doc)
    assert profile.edrpou.value is None
    assert "ВИГАДАНИЙ КБВ" not in {b.name for b in profile.beneficiaries}
    assert len(rep.ungrounded) == 2


def test_value_must_be_inside_its_quote():
    doc = parse_pdf(PDF)
    raw = parser_extractor.extract(doc)
    raw.edrpou = RawField(value="99999999", quote=raw.edrpou.quote)  # real quote, wrong value
    profile, rep = ground(raw, doc)
    assert profile.edrpou.value is None and rep.ungrounded


def test_refusal_and_bad_json_raise():
    doc = parse_pdf(PDF)
    client, _ = fake_client("{}", stop_reason="refusal")
    with pytest.raises(llm_extractor.ExtractionError):
        llm_extractor.extract(doc, client=client)
    client, _ = fake_client("not json")
    with pytest.raises(llm_extractor.ExtractionError):
        llm_extractor.extract(doc, client=client)
