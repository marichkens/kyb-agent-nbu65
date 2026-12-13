"""R08 — geographic risk criteria (Reg. 65, Annex 19 sec. II pp. 7-8).

Countries of registration of founders and citizenship of UBOs (and of the
client's own structure, if submitted) are checked against the lists named in
Annex 19 sec. II p. 8(4): CMU offshore zones, FATF black and grey lists, the
European Commission list, corruption and terrorist-financing risk, plus the
bank's own list. Each list carries its basis and an optional minimum risk level
(sec. IV p. 60(4) for the FATF black list).
"""

from __future__ import annotations

from app.rules.base import Context, Finding, Status, Text, doc, evs
from app.validate.normalize import norm_name

ORDER = ["low", "medium", "high"]

DOCS = [
    doc("Легалізований витяг з торгового (банківського, судового) реєстру країни реєстрації нерезидента "
        "та реєстр його учасників (дод. 2 п. 24; дод. 4 п. 3)",
        "Legalised extract from the trade (banking, court) register of the non-resident's country and "
        "its shareholder register (Annex 2 p. 24; Annex 4 p. 3)"),
    doc("Пояснення економічного сенсу нерезидентної структури (дод. 6 п. 4 пп. 3)",
        "Explanation of the business rationale for the non-resident structure (Annex 6 p. 4(3))"),
]


def _lists_for(country: str | None, lists: dict) -> list[tuple[str, dict]]:
    return [(k, v) for k, v in lists.items() if country and country in v.get("countries", [])]


def check(ctx: Context) -> Finding:
    p, lists = ctx.profile, ctx.reference["countries"].get("lists", {})
    subjects: list[tuple[str, str, str, object]] = []  # (uk label, en label, country, evidence)
    for f in p.founders:
        if f.country and f.country != "UA":
            subjects.append((f"засновник-нерезидент {f.name}", f"non-resident founder {f.name}", f.country, f.evidence))
    for b in p.beneficiaries:
        if b.citizenship and b.citizenship != "UA":
            subjects.append((f"КБВ-нерезидент {b.name}", f"non-resident UBO {b.name}", b.citizenship, b.evidence))
    if ctx.questionnaire and ctx.questionnaire.ownership:
        named = {f.name for f in p.founders} | {b.name for b in p.beneficiaries}
        for link in ctx.questionnaire.ownership.links:
            if link.country and link.country != "UA" and norm_name(link.owner) not in named:
                subjects.append((f"власник-нерезидент за даними клієнта {link.owner}",
                                 f"non-resident owner per the client {link.owner}", link.country, None))

    if not subjects:
        return Finding(Status.PASS, "Нерезидентів у власності немає.", "No non-residents in ownership.")

    parts_uk, parts_en, ev, criteria, floor = [], [], [], [], None
    for uk, en, country, e in subjects:
        hits = _lists_for(country, lists)
        tag_uk = f" — {', '.join(v['uk'] for _, v in hits)}" if hits else ""
        tag_en = f" — {', '.join(v['en'] for _, v in hits)}" if hits else ""
        parts_uk.append(f"{uk}, {country}{tag_uk}")
        parts_en.append(f"{en}, {country}{tag_en}")
        ev.append(e)
        criteria.append(Text(uk=f"{uk} ({country}): держава реєстрації/громадянства (дод. 19 розд. II п. 8 пп. 1)",
                             en=f"{en} ({country}): country of registration/citizenship (Annex 19 sec. II p. 8(1))"))
        for _, v in hits:
            criteria.append(Text(uk=f"{country}: {v['uk']} ({v['basis']})", en=f"{country}: {v['en']}"))
            f = v.get("risk_floor")
            if f in ORDER and (floor is None or ORDER.index(f) > ORDER.index(floor)):
                floor = f

    seen, uniq = set(), []
    for c in criteria:
        if c.uk not in seen:
            seen.add(c.uk)
            uniq.append(c)
    return Finding(Status.WARN, "; ".join(parts_uk) + ". Посилені заходи належної перевірки.",
                   "; ".join(parts_en) + ". Enhanced due diligence.", evs(*ev), list(DOCS),
                   risk_floor=floor, criteria=uniq)
