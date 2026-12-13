"""Raw extraction: strings + verbatim quotes, produced by either extractor.

`ground()` turns it into a typed CompanyProfile. A value is kept only if its
quote is found in the document and (for text fields) the value occurs inside
the quote. Everything else is reported as ungrounded and treated as missing.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.extract.schema import (
    Beneficiary,
    Change,
    CompanyProfile,
    Evidence,
    Founder,
    Kved,
    Person,
    Sourced,
)
from app.ingest.document import ParsedDocument, norm_ws
from app.validate import normalize as N


class RawField(BaseModel):
    value: str
    quote: str


class RawPerson(BaseModel):
    name: str
    role: str
    since: str
    quote: str
    birth_date: str = ""
    birth_date_quote: str = ""
    address: str = ""
    address_quote: str = ""


class RawChange(BaseModel):
    date: str
    kind: str  # head | kbv | name | founders | address | other
    note: str
    quote: str


class RawKved(BaseModel):
    code: str
    name: str
    primary: bool
    quote: str


class RawFounder(BaseModel):
    name: str
    kind: str  # person | legal
    code: str
    country: str
    share_pct: str
    contribution_uah: str
    quote: str


class RawBeneficiary(BaseModel):
    name: str
    citizenship: str
    influence: str
    share_pct: str
    quote: str


SCALARS = [
    "extract_number", "extract_datetime", "verification_code",
    "full_name", "short_name", "legal_form", "edrpou", "address",
    "status", "termination_info", "bankruptcy_info",
    "registration_date", "registration_record", "last_change_date", "last_change_note",
    "authority_limits", "capital_uah",
    "kbv_absence_reason", "ownership_structure_note", "branches", "tax_registration",
]


class RawExtraction(BaseModel):
    extract_number: RawField
    extract_datetime: RawField
    verification_code: RawField
    full_name: RawField
    short_name: RawField
    legal_form: RawField
    edrpou: RawField
    address: RawField
    status: RawField
    termination_info: RawField
    bankruptcy_info: RawField
    registration_date: RawField
    registration_record: RawField
    last_change_date: RawField
    last_change_note: RawField
    authority_limits: RawField
    capital_uah: RawField
    kbv_absence_reason: RawField
    ownership_structure_note: RawField
    branches: RawField
    tax_registration: RawField
    head: RawPerson
    kved: list[RawKved]
    signatories: list[RawPerson]
    founders: list[RawFounder]
    beneficiaries: list[RawBeneficiary]
    change_history: list[RawChange] = []


def empty_field() -> RawField:
    return RawField(value="", quote="")


def strict_json_schema() -> dict[str, Any]:
    """JSON schema for structured outputs: every object closed, every key required."""
    schema = RawExtraction.model_json_schema()

    def fix(node: Any) -> None:
        if isinstance(node, dict):
            node.pop("title", None)
            node.pop("default", None)
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"].keys())
            for v in node.values():
                fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)

    fix(schema)
    return schema


# ---------------------------------------------------------------- grounding

class GroundingReport(BaseModel):
    grounded: int = 0
    ungrounded: list[str] = []


def _ev(doc: ParsedDocument, quote: str, value: str | None, rep: GroundingReport, field: str,
        check_value: bool = True) -> Evidence | None:
    if not quote.strip():
        return None
    ll = doc.find(quote)
    if ll is None:
        rep.ungrounded.append(f"{field}: quote not found in document")
        return None
    if check_value and value and norm_ws(value) not in norm_ws(ll.text):
        rep.ungrounded.append(f"{field}: value not inside its quote")
        return None
    rep.grounded += 1
    return Evidence(page=ll.page, line=ll.no, text=ll.text)


def ground(raw: RawExtraction, doc: ParsedDocument) -> tuple[CompanyProfile, GroundingReport]:
    rep = GroundingReport()
    p = CompanyProfile()

    def s(field: str, conv=lambda v: v, check_value: bool = True) -> Sourced:
        rf: RawField = getattr(raw, field)
        if not rf.value.strip():
            return Sourced()
        ev = _ev(doc, rf.quote, rf.value, rep, field, check_value)
        if ev is None:
            return Sourced()
        val = conv(rf.value)
        return Sourced(value=val, evidence=ev) if val not in (None, "") else Sourced()

    p.extract_number = s("extract_number", str.strip)
    p.extract_datetime = s("extract_datetime", N.parse_datetime)
    p.verification_code = s("verification_code", str.strip)
    p.full_name = s("full_name", N.norm_name)
    p.short_name = s("short_name", N.norm_name)
    p.legal_form = s("legal_form", N.norm_name)
    p.edrpou = s("edrpou", lambda v: "".join(ch for ch in v if ch.isdigit()))
    p.address = s("address", str.strip)
    p.status = s("status", N.legal_status)
    p.termination_info = s("termination_info", str.strip)
    p.bankruptcy_info = s("bankruptcy_info", str.strip)
    p.registration_date = s("registration_date", N.parse_date)
    p.registration_record = s("registration_record", str.strip)
    p.last_change_date = s("last_change_date", N.parse_date)
    p.last_change_note = s("last_change_note", str.strip)
    p.authority_limits = s("authority_limits", str.strip)
    p.capital_uah = s("capital_uah", N.parse_number, check_value=False)
    p.kbv_absence_reason = s("kbv_absence_reason", str.strip)
    p.ownership_structure_note = s("ownership_structure_note", str.strip)
    p.branches = s("branches", str.strip)
    p.tax_registration = s("tax_registration", str.strip)

    if raw.head.name.strip():
        ev = _ev(doc, raw.head.quote, raw.head.name, rep, "head")
        if ev:
            p.head = Person(name=N.norm_name(raw.head.name), role=raw.head.role or None,
                            since=N.parse_date(raw.head.since), evidence=ev)
            if raw.head.birth_date.strip():
                bev = _ev(doc, raw.head.birth_date_quote, raw.head.birth_date, rep, "head.birth_date")
                bd = N.parse_date(raw.head.birth_date)
                if bev and bd:
                    p.head.birth_date = Sourced(value=bd, evidence=bev)
            if raw.head.address.strip():
                aev = _ev(doc, raw.head.address_quote, raw.head.address, rep, "head.address")
                if aev:
                    p.head.address = Sourced(value=raw.head.address.strip(), evidence=aev)

    for i, k in enumerate(raw.kved):
        ev = _ev(doc, k.quote, k.code, rep, f"kved[{i}]")
        if ev:
            p.kved.append(Kved(code=k.code.strip(), name=k.name.strip(), primary=k.primary, evidence=ev))
    for i, sg in enumerate(raw.signatories):
        ev = _ev(doc, sg.quote, sg.name, rep, f"signatories[{i}]")
        if ev:
            p.signatories.append(Person(name=N.norm_name(sg.name), role=sg.role or None, evidence=ev))
    for i, f in enumerate(raw.founders):
        ev = _ev(doc, f.quote, f.name, rep, f"founders[{i}]")
        if ev:
            p.founders.append(Founder(
                name=N.norm_name(f.name), kind="legal" if f.kind.strip() == "legal" else "person",
                code=f.code.strip() or None, country=N.country_iso(f.country),
                share_pct=N.parse_number(f.share_pct), contribution_uah=N.parse_number(f.contribution_uah),
                evidence=ev))
    for i, b in enumerate(raw.beneficiaries):
        ev = _ev(doc, b.quote, b.name, rep, f"beneficiaries[{i}]")
        if ev:
            p.beneficiaries.append(Beneficiary(
                name=N.norm_name(b.name), citizenship=N.country_iso(b.citizenship),
                influence=N.influence(b.influence), share_pct=N.parse_number(b.share_pct), evidence=ev))
    kinds = {"head", "kbv", "name", "founders", "address"}
    for i, c in enumerate(raw.change_history):
        ev = _ev(doc, c.quote, c.date, rep, f"change_history[{i}]")
        d = N.parse_date(c.date)
        if ev and d:
            k = c.kind.strip().lower()
            p.change_history.append(Change(date=d, kind=k if k in kinds else "other", note=c.note.strip(), evidence=ev))
    return p, rep
