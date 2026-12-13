"""Typed contract between extraction (LLM or parser) and the rules.

Every fact carries Evidence: the page and the verbatim fragment it came from.
A value without evidence is treated as missing (ADR-0003).
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Evidence(BaseModel):
    page: int = Field(description="1-based page number")
    text: str = Field(description="verbatim fragment of the document")
    line: int | None = Field(default=None, description="1-based line on the page")
    source: str = Field(default="extract", description="extract | registry | questionnaire")


class Sourced(BaseModel, Generic[T]):
    value: T | None = None
    evidence: Evidence | None = None

    @property
    def present(self) -> bool:
        return self.value not in (None, "", []) and self.evidence is not None


class LegalStatus(str, Enum):
    registered = "registered"
    terminating = "terminating"  # в стані припинення
    terminated = "terminated"  # припинено
    unknown = "unknown"


class Kved(BaseModel):
    code: str
    name: str
    primary: bool = False
    evidence: Evidence | None = None


class Person(BaseModel):
    name: str
    role: str | None = None
    since: date | None = None
    evidence: Evidence | None = None
    birth_date: Sourced[date] = Sourced()  # only if the extract states it (Annex 19 I.5(2): age)
    address: Sourced[str] = Sourced()      # place of residence/registration, if stated


class Change(BaseModel):
    """One entry of the registry's change history (Annex 19 I.5(2): repeated changes)."""

    date: date
    kind: str = Field(description="head | kbv | name | founders | address | other")
    note: str = ""
    evidence: Evidence | None = None


class Founder(BaseModel):
    name: str
    kind: str = Field(description="person | legal")
    code: str | None = Field(default=None, description="EDRPOU or foreign registration number")
    country: str | None = Field(default=None, description="ISO-3166 alpha-2")
    share_pct: float | None = None
    contribution_uah: float | None = None
    evidence: Evidence | None = None


class Beneficiary(BaseModel):
    name: str
    citizenship: str | None = Field(default=None, description="ISO-3166 alpha-2")
    influence: str | None = Field(default=None, description="direct | indirect | other")
    share_pct: float | None = None
    evidence: Evidence | None = None


class CompanyProfile(BaseModel):
    # document requisites
    extract_number: Sourced[str] = Sourced()
    extract_datetime: Sourced[datetime] = Sourced()
    verification_code: Sourced[str] = Sourced()
    # identification
    full_name: Sourced[str] = Sourced()
    short_name: Sourced[str] = Sourced()
    legal_form: Sourced[str] = Sourced()
    edrpou: Sourced[str] = Sourced()
    # status
    status: Sourced[LegalStatus] = Sourced()
    termination_info: Sourced[str] = Sourced()
    bankruptcy_info: Sourced[str] = Sourced()
    # registration
    registration_date: Sourced[date] = Sourced()
    registration_record: Sourced[str] = Sourced()
    last_change_date: Sourced[date] = Sourced()
    last_change_note: Sourced[str] = Sourced()
    # address and activity
    address: Sourced[str] = Sourced()
    kved: list[Kved] = []
    # management
    head: Person | None = None
    signatories: list[Person] = []
    authority_limits: Sourced[str] = Sourced()
    # ownership
    founders: list[Founder] = []
    capital_uah: Sourced[float] = Sourced()
    beneficiaries: list[Beneficiary] = []
    kbv_absence_reason: Sourced[str] = Sourced()
    ownership_structure_note: Sourced[str] = Sourced()
    # other
    change_history: list[Change] = []

    branches: Sourced[str] = Sourced()
    tax_registration: Sourced[str] = Sourced()


class OwnershipLink(BaseModel):
    """One edge of the ownership structure the client submitted (Reg. 65, Annex 4 p. 2(1); Annex 22)."""

    owner: str
    kind: str = Field(default="person", description="person | legal")
    code: str | None = Field(default=None, description="EDRPOU or foreign registration number")
    country: str | None = Field(default=None, description="ISO-3166 alpha-2")
    owned: str | None = Field(default=None, description="empty: the client itself; else the name or code of a legal owner")
    share_pct: float


class DeclaredUbo(BaseModel):
    name: str
    share_pct: float | None = None
    citizenship: str | None = None
    nature: str | None = Field(default=None, description="direct | indirect | other")


class ClientOwnership(BaseModel):
    """Ownership structure and UBOs as stated by the client, to be checked against the register."""

    received_on: date | None = None  # starts the 5-working-day check (Annex 4 p. 2-1)
    links: list[OwnershipLink] = []
    beneficiaries: list[DeclaredUbo] = []
    kbv_absence_reason: str | None = None


class Representative(BaseModel):
    """Client representative acting under a power of attorney (Reg. 65, Annex 2 pp. 22–23)."""

    name: str
    document: str = "довіреність"
    issued_abroad: bool = False
    legalized: bool | None = None              # apostille / consular legalization (Annex 2 p. 22)
    notarized_translation: bool | None = None  # notarized translation into Ukrainian
    verified_electronically: bool = False      # powers checked via the e-services verification subsystem by QES (p. 23)


class Questionnaire(BaseModel):
    """Client questionnaire (анкета): what the client states before business relations.

    Identification fields are checked against the extract (R16); the purpose and nature
    of the relationship (Reg. 65, Annex 1 pp. 5, 5-1) by R18; together with the extract
    they make the draft questionnaire of Annex 23.
    """

    full_name: str | None = None
    edrpou: str | None = None
    address: str | None = None
    head_name: str | None = None
    beneficiaries: list[str] = []
    ownership: ClientOwnership | None = None
    # Annex 23 / Annex 1 p. 5: purpose and nature of the business relationship
    activity_description: str | None = None      # п. 27 зміст/суть діяльності; дод. 1 п. 5 пп. 1
    employees: int | None = None                 # п. 5
    phones: list[str] = []                       # п. 9
    email: str | None = None                     # п. 11
    parent_group: str | None = None              # п. 24 материнська компанія / група
    services: list[str] = []                     # п. 28 послуги банку; дод. 1 п. 5 пп. 3
    other_bank_accounts: list[str] = []          # п. 30
    sources_of_funds: str | None = None          # п. 31
    max_monthly_turnover_uah: float | None = None  # п. 31-1; дод. 1 п. 5 пп. 4
    annual_revenue_uah: float | None = None      # дод. 1 п. 5-1: фінансова спроможність
    public_procurement: bool | None = None       # дод. 19 розд. I п. 3 пп. 5
    representative: Representative | None = None  # п. 18; дод. 2 п. 22–23
