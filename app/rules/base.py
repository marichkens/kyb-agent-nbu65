"""Rule contract. Rules are deterministic Python functions; the LLM never
sets a status (ADR-0001)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

from pydantic import BaseModel

from app.enrich.screening import Hit
from app.extract.schema import CompanyProfile, Evidence, Questionnaire
from app.ownership.compare import OwnershipComparison
from app.ownership.graph import OwnershipResult


class Status(str, Enum):
    PASS = "PASS"
    NA = "N/A"
    WARN = "WARN"
    FAIL = "FAIL"
    STOP = "STOP"


SEVERITY = {Status.PASS: 0, Status.NA: 0, Status.WARN: 1, Status.FAIL: 2, Status.STOP: 3}


class Text(BaseModel):
    uk: str
    en: str


class RuleResult(BaseModel):
    id: str
    title: Text
    status: Status
    basis: Text
    basis_verified: bool
    message: Text
    evidence: list[Evidence] = []
    documents: list[Text] = []  # documents to request from the client
    points: float = 0.0
    risk_floor: str | None = None  # minimum risk level this finding imposes (low|medium|high)
    notes: list[Text] = []         # what the officer must know about the consequences
    criteria: list[Text] = []      # risk criteria found (Reg. 65 sec. IV p. 66), with or without points


@dataclass
class Finding:
    """What a rule returns; the engine adds title/basis/points from config."""

    status: Status
    uk: str
    en: str
    evidence: list[Evidence] = field(default_factory=list)
    documents: list[Text] = field(default_factory=list)
    risk_floor: str | None = None
    notes: list[Text] = field(default_factory=list)
    criteria: list[Text] = field(default_factory=list)


@dataclass
class Context:
    profile: CompanyProfile
    as_of: date
    cfg: dict
    registry: dict | None
    registry_source: str
    ownership: OwnershipResult
    sanctions_hits: list[Hit]
    pep_hits: list[Hit]
    questionnaire: Questionnaire | None
    reference: dict  # countries, kved, mass registration
    is_scan: bool = False
    client_ownership: OwnershipResult | None = None    # graph of the structure the client submitted
    ownership_check: OwnershipComparison | None = None  # client vs register (Annex 4 p. 2-1)

    @property
    def th(self) -> dict:
        return self.cfg["thresholds"]


def doc(uk: str, en: str) -> Text:
    return Text(uk=uk, en=en)


def evs(*items) -> list[Evidence]:
    return [e for e in items if e is not None]
