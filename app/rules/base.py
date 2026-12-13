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


class StopAction(BaseModel):
    """What the bank must do on a STOP (Reg. 65, Annexes 12, 14). The legal ground comes from the
    config, set by financial monitoring; the agent never formulates it."""

    kind: str
    title: Text
    action: Text
    basis: str
    law_ref: str | None = None      # exact part/point of Art. 15 of Law 361-IX; None = to be set by financial monitoring
    deadline_kind: str | None = None  # immediately | next_working_day | None
    deadline: date | None = None      # set by the pipeline from the check date
    subject: str | None = None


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
    stop_actions: list[StopAction] = []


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
    stop_actions: list[StopAction] = field(default_factory=list)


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


def stop_action(ctx: Context, kind: str, subject: str | None = None) -> StopAction:
    a = ctx.cfg["stop_actions"][kind]
    return StopAction(kind=kind, title=Text(uk=a["title_uk"], en=a["title_en"]),
                      action=Text(uk=a["action_uk"], en=a["action_en"]), basis=a["basis"],
                      law_ref=(a.get("law_ref") or "").strip() or None, deadline_kind=a.get("deadline"), subject=subject)
