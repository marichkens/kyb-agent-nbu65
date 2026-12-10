"""Builders for rule unit tests."""

from __future__ import annotations

from datetime import date, datetime

from app.config import reference, rules_config
from app.extract.schema import (
    Beneficiary,
    CompanyProfile,
    Evidence,
    Founder,
    Kved,
    LegalStatus,
    Person,
    Sourced,
)
from app.ownership.graph import EffectiveOwner, OwnershipResult
from app.rules.base import Context

EV = Evidence(page=1, line=1, text="test")


def sv(v):
    return Sourced(value=v, evidence=EV)


def profile(**kw) -> CompanyProfile:
    base = dict(
        extract_datetime=sv(datetime(2026, 12, 1, 10, 0)),
        full_name=sv('ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ "ТЕСТ"'),
        short_name=sv('ТОВ "ТЕСТ"'),
        legal_form=sv("ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ"),
        edrpou=sv("41827369"),
        address=sv("36011, м. Полтава, вул. Квіткова, буд. 1"),
        status=sv(LegalStatus.registered),
        termination_info=sv("відсутні"),
        bankruptcy_info=sv("відсутні"),
        registration_date=sv(date(2020, 1, 1)),
        last_change_date=sv(date(2023, 1, 1)),
        last_change_note=sv("зміна місцезнаходження"),
        authority_limits=sv("відсутні"),
        head=Person(name="МЕЛЬНИК АНДРІЙ ВАСИЛЬОВИЧ", role="директор", since=date(2020, 1, 1), evidence=EV),
        signatories=[Person(name="МЕЛЬНИК АНДРІЙ ВАСИЛЬОВИЧ", role="керівник", evidence=EV)],
        founders=[Founder(name="КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА", kind="person", country="UA", share_pct=100, evidence=EV)],
        beneficiaries=[Beneficiary(name="КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА", citizenship="UA", influence="direct",
                                   share_pct=100, evidence=EV)],
        kved=[Kved(code="01.11", name="x", primary=True, evidence=EV)],
    )
    base.update(kw)
    return CompanyProfile(**base)


def ownership(**owners: float) -> OwnershipResult:
    o = owners or {"КОВАЛЕНКО ОЛЕНА МИКОЛАЇВНА": 100.0}
    return OwnershipResult(owners=[EffectiveOwner(name=k, effective_pct=v, paths=[[k, "T"]]) for k, v in o.items()],
                           unresolved=[], edges=[], coverage_pct=sum(o.values()))


def ctx(p: CompanyProfile | None = None, **kw) -> Context:
    p = p or profile()
    base = dict(
        profile=p, as_of=date(2026, 12, 9), cfg=rules_config(),
        registry={"full_name": p.full_name.value, "status": "зареєстровано", "head": p.head.name if p.head else None,
                  "address": p.address.value, "kbv": [b.name for b in p.beneficiaries]},
        registry_source="test", ownership=ownership(), sanctions_hits=[], pep_hits=[], questionnaire=None,
        reference={"countries": reference("countries.yaml"), "kved": reference("kved_high_risk.yaml"),
                   "mass": reference("mass_registration.yaml")},
    )
    base.update(kw)
    return Context(**base)
