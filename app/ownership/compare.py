"""Client-submitted ownership structure vs the register (Reg. 65, Annex 4 p. 2-1).

The bank obtains the ownership structure from the client (Annex 4 p. 2(1)),
checks it against the register within five working days of receipt and records
the discrepancies, with the date they were found, in the client questionnaire
(Annex 23 pp. 21-22). The register alone is not enough (Annex 4 p. 4); what the
client discloses beyond the register must be verified from other sources
(Annex 4 p. 3).
"""

from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel

from app.extract.schema import ClientOwnership, CompanyProfile
from app.ownership.graph import OwnershipResult
from app.validate.normalize import norm_name

WORKING_DAYS_TO_CHECK = 5


class Discrepancy(BaseModel):
    kind: str  # founder | founder_share | kbv | effective_share
    subject: str
    uk: str
    en: str


class OwnershipComparison(BaseModel):
    received_on: date | None
    detected_on: date
    deadline: date | None  # received_on + 5 working days
    discrepancies: list[Discrepancy]
    disclosed_beyond_registry: list[str]  # owners the register could not resolve but the client named
    client_kbv: list[str] = []  # UBOs as declared by the client


def add_working_days(d: date, n: int) -> date:
    """Weekends only; public holidays are the bank's calendar (not modelled in the demo)."""
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def compare(cs: ClientOwnership, client: OwnershipResult, registry: OwnershipResult, profile: CompanyProfile,
            th: dict, as_of: date) -> OwnershipComparison:
    thr, tol = th["kbv_threshold_pct"], th["kbv_share_tolerance_pct"]
    out: list[Discrepancy] = []

    # 1. Direct founders (first level of the structure)
    reg_direct = {f.name: f.share_pct for f in profile.founders}
    cli_direct = {norm_name(x.owner): x.share_pct for x in cs.links if not (x.owned or "").strip()}
    for name, pct in reg_direct.items():
        if name not in cli_direct:
            out.append(Discrepancy(kind="founder", subject=name,
                                   uk=f"засновника {name} ({pct or 0:g}%) немає у структурі клієнта",
                                   en=f"founder {name} ({pct or 0:g}%) is missing from the client's structure"))
        elif pct is not None and abs(cli_direct[name] - pct) > tol:
            out.append(Discrepancy(kind="founder_share", subject=name,
                                   uk=f"частка {name}: у ЄДР {pct:g}%, у клієнта {cli_direct[name]:g}%",
                                   en=f"share of {name}: register {pct:g}%, client {cli_direct[name]:g}%"))
    for name, pct in cli_direct.items():
        if name not in reg_direct:
            out.append(Discrepancy(kind="founder", subject=name,
                                   uk=f"клієнт зазначив засновника {name} ({pct:g}%), якого немає в ЄДР",
                                   en=f"the client names founder {name} ({pct:g}%), who is not in the register"))

    # 2. UBOs as stated
    reg_kbv = {b.name for b in profile.beneficiaries}
    cli_kbv = {norm_name(b.name) for b in cs.beneficiaries}
    for name in sorted(reg_kbv - cli_kbv):
        out.append(Discrepancy(kind="kbv", subject=name, uk=f"КБВ {name} є в ЄДР, але клієнт його не зазначив",
                               en=f"UBO {name} is in the register but not declared by the client"))
    for name in sorted(cli_kbv - reg_kbv):
        out.append(Discrepancy(kind="kbv", subject=name, uk=f"клієнт зазначив КБВ {name}, якого немає в ЄДР",
                               en=f"the client declares UBO {name}, who is not in the register"))

    # 3. Effective (indirect) shares at or above the threshold, where both chains are traced
    reg_eff = {o.name: o.effective_pct for o in registry.owners}
    cli_eff = {o.name: o.effective_pct for o in client.owners}
    for name, pct in reg_eff.items():
        if pct + 1e-9 < thr:
            continue
        if name not in cli_eff and not client.unresolved:
            out.append(Discrepancy(kind="effective_share", subject=name,
                                   uk=f"за ланцюгом ЄДР {name} має {pct:.2f}% (≥{thr}%), у структурі клієнта його немає",
                                   en=f"per the register chain {name} holds {pct:.2f}% (≥{thr}%); absent from the client's structure"))
        elif name in cli_eff and abs(cli_eff[name] - pct) > tol:
            out.append(Discrepancy(kind="effective_share", subject=name,
                                   uk=f"ефективна частка {name}: за ЄДР {pct:.2f}%, у клієнта {cli_eff[name]:.2f}%",
                                   en=f"effective share of {name}: register {pct:.2f}%, client {cli_eff[name]:.2f}%"))

    # 4. What the client disclosed where the register stops (e.g. foreign holdings)
    unresolved = {u["name"] for u in registry.unresolved}
    beyond = sorted({o.name for o in client.owners for path in o.paths for n in path if n in unresolved})

    return OwnershipComparison(
        received_on=cs.received_on, detected_on=as_of,
        deadline=add_working_days(cs.received_on, WORKING_DAYS_TO_CHECK) if cs.received_on else None,
        discrepancies=out, disclosed_beyond_registry=beyond, client_kbv=sorted(cli_kbv))
