"""LLM extraction with Claude: text -> RawExtraction (strings + quotes).

The model has no tools. Output is constrained by a JSON schema (structured
outputs) and then grounded against the document by code (app.extract.raw.ground).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import anthropic

from app.extract.raw import RawExtraction, strict_json_schema
from app.ingest.document import ParsedDocument

PROMPT_VERSION = "extract_v1"
PROMPT = (Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md").read_text("utf-8")
MODEL = os.environ.get("KYB_LLM_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("KYB_LLM_EFFORT", "medium")


class ExtractionError(RuntimeError):
    pass


def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic(max_retries=3, timeout=180)


def extract(doc: ParsedDocument, client: anthropic.Anthropic | None = None) -> tuple[RawExtraction, dict]:
    client = client or _client()
    user = f"<document>\n{doc.full_text}\n</document>\n\nExtract the fields."
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=PROMPT,
            messages=[{"role": "user", "content": user}],
            thinking={"type": "adaptive"},
            output_config={
                "effort": EFFORT,
                "format": {"type": "json_schema", "schema": strict_json_schema()},
            },
            # On a policy decline, re-run on a fallback model chosen by the API.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.RateLimitError as e:
        raise ExtractionError(f"LLM rate limited: {e}") from e
    except anthropic.APIStatusError as e:
        raise ExtractionError(f"LLM API error {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise ExtractionError(f"LLM connection error: {e}") from e

    if response.stop_reason == "refusal":
        raise ExtractionError("LLM declined the request; route the case to manual review")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("LLM output truncated (max_tokens)")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise ExtractionError("LLM returned no text block")
    try:
        raw = RawExtraction.model_validate(json.loads(text))
    except Exception as e:  # schema mismatch is a hard failure, not a guess
        raise ExtractionError(f"LLM output failed schema validation: {e}") from e

    meta = {
        "model": response.model,
        "prompt_version": PROMPT_VERSION,
        "effort": EFFORT,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
    }
    return raw, meta


def available() -> bool:
    """True if an Anthropic credential is configured in the environment."""
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("ANTHROPIC_PROFILE"))
