"""Audit trail: every pipeline step is logged with timing and versions, so a
check can be reproduced. SQLite in the demo; WORM storage in production."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from app.config import DATA_DIR


class StepRecord(BaseModel):
    step: int
    name: str
    started_at: str
    duration_ms: int
    ok: bool
    summary: str


class AuditLog:
    def __init__(self) -> None:
        self.steps: list[StepRecord] = []

    @contextmanager
    def step(self, no: int, name: str):
        started = datetime.now(UTC).isoformat(timespec="seconds")
        t0 = time.perf_counter()
        holder = {"summary": ""}
        try:
            yield holder
            ok = True
        except Exception as e:
            holder["summary"] = f"error: {e}"
            ok = False
            raise
        finally:
            self.steps.append(StepRecord(step=no, name=name, started_at=started,
                                         duration_ms=int((time.perf_counter() - t0) * 1000),
                                         ok=ok, summary=holder["summary"]))


SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  file_name TEXT,
  file_sha256 TEXT,
  edrpou TEXT,
  decision TEXT,
  risk_level TEXT,
  result_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
  check_id TEXT NOT NULL,
  step INTEGER NOT NULL,
  name TEXT NOT NULL,
  started_at TEXT,
  duration_ms INTEGER,
  ok INTEGER,
  summary TEXT
);
CREATE TABLE IF NOT EXISTS decisions (
  check_id TEXT NOT NULL,
  decided_at TEXT NOT NULL,
  officer TEXT NOT NULL,
  decision TEXT NOT NULL,
  comment TEXT
);
"""


class Store:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or Path(os.environ.get("KYB_DATA_DIR", DATA_DIR)) / "kyb.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def save(self, result) -> None:
        with self._conn() as c:
            c.execute("INSERT OR REPLACE INTO checks VALUES (?,?,?,?,?,?,?,?)", (
                result.id, result.created_at, result.input.file_name, result.input.sha256,
                result.profile.edrpou.value, result.verdict.decision, result.verdict.risk_level,
                result.model_dump_json()))
            c.executemany("INSERT INTO audit VALUES (?,?,?,?,?,?,?)", [
                (result.id, s.step, s.name, s.started_at, s.duration_ms, int(s.ok), s.summary) for s in result.audit])

    def get(self, check_id: str) -> dict | None:
        with self._conn() as c:
            row = c.execute("SELECT result_json FROM checks WHERE id=?", (check_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def record_decision(self, check_id: str, officer: str, decision: str, comment: str = "") -> None:
        with self._conn() as c:
            c.execute("INSERT INTO decisions VALUES (?,?,?,?,?)", (
                check_id, datetime.now(UTC).isoformat(timespec="seconds"), officer, decision, comment))

    def list(self, limit: int = 50) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT id, created_at, file_name, edrpou, decision, risk_level FROM checks "
                             "ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(zip(("id", "created_at", "file_name", "edrpou", "decision", "risk_level"), r)) for r in rows]
