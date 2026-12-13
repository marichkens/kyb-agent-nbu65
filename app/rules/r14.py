"""R14 — shell-company criteria (Reg. 65, Annex 19 sec. I p. 5; Annex 1 pp. 6-8).

Each criterion found in the extract or registry is listed with its evidence.
One criterion: WARN and the documents of Annex 1 p. 6. From
`shell_criteria_for_high` criteria on, the bank suspects a shell company, so the
risk is at least high (sec. IV p. 60(3)); if the documents do not refute it, or
the client refuses them, the risk becomes unacceptably high (Annex 1 p. 8,
sec. IV p. 61(2)). That last step is the officer's decision, not the agent's.

Criteria that need data the extract may not contain (director's birth date and
address, change history) are checked only when the data is there.
"""

from __future__ import annotations

from collections import Counter

from app.rules.base import Context, Finding, Status, Text, doc, evs
from app.validate.normalize import norm_name

SHELL_DOCS = [
    doc("Фінансова звітність, підтверджена незалежним аудитом", "Financial statements confirmed by an independent audit"),
    doc("Документи, що підтверджують рух товарів, надання послуг, виконання робіт",
        "Documents confirming movement of goods, provision of services, performance of works"),
    doc("Документи, що підтверджують діяльність основних контрагентів", "Documents confirming the activity of main counterparties"),
    doc("Документи про сплату податку на прибуток", "Documents confirming payment of corporate income tax"),
    doc("Документи про найм працівників, що забезпечують діяльність", "Documents on employment of staff running the business"),
    doc("Право власності або договір оренди виробничих/офісних приміщень, устаткування",
        "Title or lease of production/office premises and equipment"),
]
MASS_ADDRESS_DOC = doc("Документи про наявність офісних приміщень за адресою масової реєстрації",
                       "Documents confirming office premises at the mass-registration address")

KIND_UK = {"head": "керівника", "kbv": "КБВ", "name": "найменування"}
KIND_EN = {"head": "director", "kbv": "UBO", "name": "name"}


def _months(a, b) -> float:
    return (b - a).days / 30.44


def _years(born, on) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def _is_holding(ctx: Context) -> bool:
    """Annex 1 p. 7: a holding whose ownership is transparent and UBOs are known."""
    p, o = ctx.profile, ctx.ownership
    primary = next((k.code for k in p.kved if k.primary), None)
    return (primary in ctx.th.get("holding_kved", []) and not o.unresolved
            and o.coverage_pct >= 99.5 and bool(p.beneficiaries))


def check(ctx: Context) -> Finding:
    p, th, ref = ctx.profile, ctx.th, ctx.reference
    mr, countries = ref["mass"], ref["countries"]
    crit: list[tuple[str, str, list, str]] = []  # (uk, en, evidence, code)
    docs = list(SHELL_DOCS)

    # 1. Mass-registration address (business centres excluded)
    addr = norm_name(p.address.value)
    in_bc = any(norm_name(b) in addr for b in mr.get("business_centers", [])) if addr else False
    for a in mr.get("addresses", []):
        if addr and not in_bc and norm_name(a["pattern"]) in addr and a["entities"] >= th["mass_registration_min"]:
            crit.append((f"адреса масової реєстрації ({a['entities']} юросіб)",
                         f"mass-registration address ({a['entities']} entities)", [p.address.evidence], "mass_address"))
            docs.append(MASS_ADDRESS_DOC)

    # 2. Director / founder / UBO registered in many other entities
    people = {norm_name(x["name"]): x for x in mr.get("persons", [])}
    seen: set[str] = set()
    for person, e in [(p.head.name, p.head.evidence) if p.head else (None, None),
                      *[(f.name, f.evidence) for f in p.founders],
                      *[(b.name, b.evidence) for b in p.beneficiaries]]:
        if person and person not in seen and person in people and people[person]["entities"] >= th["mass_registration_min"]:
            seen.add(person)
            crit.append((f"{person} — учасник/керівник {people[person]['entities']} юросіб",
                         f"{person} is a participant/director of {people[person]['entities']} entities", [e], "mass_person"))

    # 3. UBO is the director or a signatory
    officers = {p.head.name: p.head} if p.head else {}
    officers.update({s.name: s for s in p.signatories if s.name not in officers})
    for b in p.beneficiaries:
        if b.name in officers:
            crit.append((f"КБВ {b.name} є керівником або підписантом", f"UBO {b.name} is the director or a signatory",
                         [b.evidence, officers[b.name].evidence], "kbv_is_officer"))

    # 4. UBO-director with a share above 50% whose powers are limited by the charter
    limits = (p.authority_limits.value or "").strip().casefold()
    if p.head and limits and limits not in ("відсутні", "немає", "не встановлено"):
        for b in p.beneficiaries:
            if b.name == p.head.name and (b.share_pct or 0) > th["shell_kbv_head_share_pct"]:
                crit.append((f"повноваження керівника-КБВ ({b.share_pct:g}%) обмежено статутом",
                             f"powers of the UBO-director ({b.share_pct:g}%) are limited by the charter",
                             [p.authority_limits.evidence, b.evidence], "kbv_head_limited"))

    # 5. Founder / UBO registered in an offshore zone (CMU list)
    off = set(countries.get("offshore_cmu", []))
    for f in p.founders:
        if f.country in off:
            crit.append((f"засновник {f.name} зареєстрований в офшорній зоні ({f.country})",
                         f"founder {f.name} is registered in an offshore zone ({f.country})", [f.evidence], "offshore"))
    for b in p.beneficiaries:
        if b.citizenship in off:
            crit.append((f"КБВ {b.name} пов'язаний з офшорною зоною ({b.citizenship})",
                         f"UBO {b.name} is linked to an offshore zone ({b.citizenship})", [b.evidence], "offshore"))

    # 6. Director's age (only if the extract states the birth date)
    if p.head and p.head.birth_date.present:
        age = _years(p.head.birth_date.value, ctx.as_of)
        if age < th["shell_head_age_min"] or age > th["shell_head_age_max"]:
            crit.append((f"вік керівника {age} р.", f"director is {age} years old", [p.head.birth_date.evidence], "head_age"))

    # 7. Director registered on the temporarily occupied territory
    if p.head and p.head.address.present:
        ha = p.head.address.value.casefold()
        if any(m in ha for m in countries.get("tot_address_markers", [])):
            crit.append(("керівник зареєстрований на тимчасово окупованій території",
                         "director is registered on the temporarily occupied territory", [p.head.address.evidence], "head_tot"))

    # 8. No employees while the stated volume is significant (operational criterion, p. 5(3))
    q = ctx.questionnaire
    if q is not None and q.employees == 0 and (q.max_monthly_turnover_uah or 0) >= th["shell_no_staff_turnover_uah"]:
        crit.append((f"немає працівників при обсязі операцій до {q.max_monthly_turnover_uah:,.0f} грн на місяць".replace(",", " "),
                     "no employees with a significant monthly volume", [], "no_staff"))

    # 9. Repeated changes of director / UBO / name
    recent = [c for c in p.change_history if _months(c.date, ctx.as_of) <= th["shell_changes_lookback_months"]]
    for kind, n in Counter(c.kind for c in recent).items():
        if kind in KIND_UK and n >= th["shell_repeat_changes_min"]:
            crit.append((f"{n} зміни {KIND_UK[kind]} за {th['shell_changes_lookback_months']} міс.",
                         f"{n} changes of {KIND_EN[kind]} in {th['shell_changes_lookback_months']} months",
                         [c.evidence for c in recent if c.kind == kind], "repeated_changes"))

    if not crit:
        return Finding(Status.PASS, "Критеріїв компанії-оболонки не виявлено.", "No shell-company criteria found.")
    # Weak criteria (e.g. the UBO runs the company — typical of small businesses) count towards
    # suspicion only together with another criterion; the list is the bank's call (config).
    weak = set(th.get("shell_weak_criteria", []))
    if all(c[3] in weak for c in crit):
        return Finding(Status.PASS,
                       f"Окремо не є підставою для підозри: {'; '.join(c[0] for c in crit)}. "
                       "Враховується разом з іншими критеріями.",
                       f"Not grounds for suspicion on its own: {'; '.join(c[1] for c in crit)}. "
                       "Counts together with other criteria.", evs(*[e for c in crit for e in c[2]]))

    lst_uk = "; ".join(c[0] for c in crit)
    lst_en = "; ".join(c[1] for c in crit)
    ev = evs(*[e for c in crit for e in c[2]])
    if _is_holding(ctx):
        return Finding(Status.PASS,
                       f"Холдингова компанія з прозорою структурою власності — аналіз на ознаки оболонки не вимагається "
                       f"(дод. 1 п. 7). Виявлено: {lst_uk}.",
                       f"Holding company with transparent ownership — shell analysis not required (Annex 1 p. 7). "
                       f"Found: {lst_en}.", ev)

    n = len(crit)
    criteria = [Text(uk=f"{c[0]} (дод. 19 розд. I п. 5)", en=c[1]) for c in crit]
    if n >= th["shell_criteria_for_high"]:
        note = Text(
            uk=f"Підозра на компанію-оболонку ({n} критерії): ризик щонайменше високий (п. 60 пп. 3). "
               "Якщо документи не спростують підозру або клієнт відмовиться їх надати, ризик неприйнятно високий "
               "(дод. 1 п. 8, п. 61 пп. 2) — це рішення фіксує працівник.",
            en=f"Suspected shell company ({n} criteria): risk at least high (p. 60(3)). If the documents do not refute "
               "it or the client refuses them, the risk is unacceptably high (Annex 1 p. 8, p. 61(2)) — the officer "
               "records that decision.")
        return Finding(Status.WARN, f"Критерії компанії-оболонки ({n}): {lst_uk}. Потрібне спростування.",
                       f"Shell-company criteria ({n}): {lst_en}. Refutation required.", ev, docs,
                       risk_floor="high", notes=[note], criteria=criteria)
    return Finding(Status.WARN, f"Критерій компанії-оболонки: {lst_uk}. Потрібні документи для спростування.",
                   f"Shell-company criterion: {lst_en}. Documents required to refute it.", ev, docs, criteria=criteria)
