"""Unified State Register (ЄДР) client. The demo uses a local snapshot;
production plugs in an official data access agreement behind the same interface."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from app.config import REFERENCE_DIR


class EdrClient(Protocol):
    name: str

    def get(self, edrpou: str) -> dict | None: ...


class MockEdrClient:
    name = "edr-mock"

    def __init__(self, path: Path | None = None):
        self.path = path or REFERENCE_DIR / "edr_mock.json"
        self._data: dict = json.loads(self.path.read_text("utf-8"))

    @property
    def version(self) -> str:
        dates = {r.get("as_of") for r in self._data.values()}
        return f"snapshot:{max(d for d in dates if d)}"

    def get(self, edrpou: str) -> dict | None:
        return self._data.get(edrpou)


class OfficialEdrClient:  # pragma: no cover - production placeholder
    """Production: request the register under the bank's data-access agreement,
    store the raw response and its timestamp in the case file."""

    name = "edr-official"

    def get(self, edrpou: str) -> dict | None:
        raise NotImplementedError("Configure official EDR access (see docs/MEMO.md)")
