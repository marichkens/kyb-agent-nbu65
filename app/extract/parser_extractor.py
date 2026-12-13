"""Deterministic extractor for the numbered EDR extract layout.

Used offline (no API key), in CI and as the baseline in the extraction eval.
It knows the section headings of the extract; free-text judgement is left to
the LLM extractor.
"""

from __future__ import annotations

import re

from app.extract.raw import (
    RawBeneficiary,
    RawExtraction,
    RawField,
    RawFounder,
    RawKved,
    RawPerson,
    empty_field,
)
from app.ingest.document import ParsedDocument

SECTION = re.compile(r"^(\d{1,2})\.\s+(.*)$")
KVED = re.compile(r"^(\d{2}\.\d{2})\s+(.+?)(\s*\(основний\))?$")
SIGNATORY = re.compile(r"^(.+?)\s+-\s+(.+)$")
HEAD = re.compile(r"^Керівник:\s*(?P<name>[^,]+),\s*(?P<role>[^,]+)(?:,\s*дата призначення\s*(?P<since>[\d.]+))?")
FOUNDER = re.compile(
    r"^(?P<name>.+?),\s*(?:(?:код|реєстраційний номер)\s+(?P<code>[^,]+),\s*)?"
    r"країна (?:резидентства|громадянства):\s*(?P<country>[^,]+),\s*частка\s*(?P<share>[\d.,]+)\s*%"
    r"(?:,\s*розмір внеску\s*(?P<amount>[\d\s,.]+)\s*грн)?"
)
KBV = re.compile(
    r"^(?P<name>.+?),\s*країна громадянства:\s*(?P<cit>[^,]+),\s*тип бенефіціарного володіння:\s*"
    r"(?P<inf>[^,]+),\s*відсоток частки\s*(?P<share>[\d.,]+)\s*%"
)
DATE_RX = re.compile(r"\d{2}\.\d{2}\.\d{4}")

SCALAR_SECTIONS = {
    1: "full_name", 2: "short_name", 3: "legal_form", 4: "edrpou", 5: "address",
    11: "capital_uah", 14: "status", 15: "termination_info", 16: "bankruptcy_info",
    17: "branches", 18: "tax_registration",
}


def _after_colon(text: str) -> str:
    return text.split(":", 1)[1].strip() if ":" in text else ""


def extract(doc: ParsedDocument) -> RawExtraction:
    f: dict = {k: empty_field() for k in RawExtraction.model_fields if k not in
               ("head", "kved", "signatories", "founders", "beneficiaries", "change_history")}
    head = RawPerson(name="", role="", since="", quote="")
    kved, signatories, founders, kbv = [], [], [], []
    section = 0

    for ll in doc.logical:
        t = ll.text.strip()
        q = ll.text
        if t.startswith("Номер виписки:"):
            f["extract_number"] = RawField(value=_after_colon(t), quote=q)
            continue
        if t.startswith("Дата та час формування:"):
            f["extract_datetime"] = RawField(value=_after_colon(t), quote=q)
            continue
        if t.startswith("Код для перевірки:"):
            f["verification_code"] = RawField(value=_after_colon(t), quote=q)
            continue

        m = SECTION.match(t)
        if m:
            section, body = int(m[1]), m[2]
            if section in SCALAR_SECTIONS:
                val = _after_colon(body)
                if section == 11:
                    val = val.replace("грн", "").strip()
                f[SCALAR_SECTIONS[section]] = RawField(value=val, quote=q)
            elif section == 7:
                hm = HEAD.match(body)
                if hm:
                    head = RawPerson(name=hm["name"].strip(), role=hm["role"].strip(),
                                     since=hm["since"] or "", quote=q)
            elif section == 12:
                val = _after_colon(body)
                d = DATE_RX.search(val)
                f["registration_date"] = RawField(value=d[0] if d else "", quote=q)
                rec = val.split(",", 1)[1].strip() if "," in val else ""
                f["registration_record"] = RawField(value=rec, quote=q)
            elif section == 13:
                val = _after_colon(body)
                d = DATE_RX.search(val)
                f["last_change_date"] = RawField(value=d[0] if d else "", quote=q)
                note = val.split(",", 1)[1].strip() if "," in val else ""
                f["last_change_note"] = RawField(value=note, quote=q)
            continue

        # list items inside a section
        if section == 6 and (km := KVED.match(t)):
            kved.append(RawKved(code=km[1], name=km[2].strip(), primary=bool(km[3]), quote=q))
        elif section == 8:
            if t.startswith("Обмеження повноважень:"):
                f["authority_limits"] = RawField(value=_after_colon(t), quote=q)
            elif sm := SIGNATORY.match(t):
                signatories.append(RawPerson(name=sm[1].strip(), role=sm[2].strip(), since="", quote=q))
        elif section == 9 and (fm := FOUNDER.match(t)):
            name = fm["name"].strip()
            legal = bool(fm["code"]) or any(w in name.upper() for w in ("ТОВАРИСТВО", "LTD", "LIMITED", "GMBH", "ПІДПРИЄМСТВО", "LLC"))
            founders.append(RawFounder(
                name=name, kind="legal" if legal else "person", code=(fm["code"] or "").strip(),
                country=fm["country"].strip(), share_pct=fm["share"], contribution_uah=(fm["amount"] or "").strip(),
                quote=q))
        elif section == 10:
            if km := KBV.match(t):
                kbv.append(RawBeneficiary(name=km["name"].strip(), citizenship=km["cit"].strip(),
                                          influence=km["inf"].strip(), share_pct=km["share"], quote=q))
            elif t.startswith("Причина відсутності:"):
                f["kbv_absence_reason"] = RawField(value=_after_colon(t), quote=q)
            elif t.startswith("Структура власності:"):
                f["ownership_structure_note"] = RawField(value=_after_colon(t), quote=q)

    return RawExtraction(**f, head=head, kved=kved, signatories=signatories,
                         founders=founders, beneficiaries=kbv)
