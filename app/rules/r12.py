"""R12 — activity risk criteria (Reg. 65, Annex 19 sec. I p. 3(4)-(5)).

Activity codes (and, for activities without a code of their own such as virtual
assets, keywords in the activity names) are mapped to the kinds of activity
named in Annex 19. A category is either flagged (WARN) or only recorded as a
risk criterion (INFO, sec. IV p. 66); it may impose a minimum risk level
(sec. IV p. 60(1) — virtual assets). Non-profit organisations are recognised by
legal form as well (Annex 7), except condominiums.
"""

from __future__ import annotations

from app.rules.base import Context, Finding, Status, Text, doc, evs

ORDER = ["low", "medium", "high"]


def _matches(ctx: Context) -> list[tuple[str, dict, list]]:
    p, cats = ctx.profile, ctx.reference["kved"]["categories"]
    form = f"{p.legal_form.value or ''} {p.full_name.value or ''}".casefold()
    out = []
    for key, c in cats.items():
        hits = [k for k in p.kved if k.code in c.get("codes", [])
                or any(w in k.name.casefold() for w in c.get("keywords", []))]
        ev = [k.evidence for k in hits]
        labels = [f"{k.code}{' (основний)' if k.primary else ''}" for k in hits]
        if any(m in form for m in c.get("legal_form_markers", [])) and \
                not any(m in form for m in c.get("exclude_legal_form_markers", [])):
            labels.append("організаційно-правова форма")
            ev.append(p.legal_form.evidence)
        flag = c.get("questionnaire_flag")
        if flag and ctx.questionnaire is not None and getattr(ctx.questionnaire, flag, None):
            labels.append("анкета клієнта")
        if labels:
            out.append((key, c, [labels, ev]))
    return out


def check(ctx: Context) -> Finding:
    found = _matches(ctx)
    if not found:
        return Finding(Status.PASS, "Видів діяльності з дод. 19 не виявлено.", "No Annex 19 activity criteria found.")

    criteria = [Text(uk=f"{c['uk']}: {', '.join(lab)} ({c['basis']})", en=f"{c['en']}: {', '.join(lab)}")
                for _, c, (lab, _) in found]
    flagged = [(k, c, x) for k, c, x in found if c.get("status", "WARN") == "WARN"]
    floor = None
    for _, c, _ in flagged:
        f = c.get("risk_floor")
        if f in ORDER and (floor is None or ORDER.index(f) > ORDER.index(floor)):
            floor = f
    ev = evs(*[e for _, _, (_, es) in found for e in es])
    if not flagged:
        return Finding(Status.PASS, "Критерій ризику зафіксовано без балів: " + "; ".join(c.uk for c in criteria) + ".",
                       "Risk criterion recorded without points: " + "; ".join(c.en for c in criteria) + ".",
                       ev, criteria=criteria)
    lst_uk = "; ".join(f"{c['uk']} ({', '.join(lab)})" for _, c, (lab, _) in flagged)
    lst_en = "; ".join(f"{c['en']} ({', '.join(lab)})" for _, c, (lab, _) in flagged)
    docs = [doc("Опис фактичної діяльності, основні контрагенти, договори",
                "Description of actual business, key counterparties, contracts")]
    if any(k in ("virtual_assets", "financial_investment", "reinsurance") for k, _, _ in flagged):
        docs.append(doc("Ліцензії/дозволи та відомості з відповідних реєстрів (дод. 6 п. 4 пп. 6)",
                        "Licences/permits and entries in the relevant registers (Annex 6 p. 4(6))"))
    return Finding(Status.WARN, f"Діяльність підвищеного ризику: {lst_uk}.", f"Higher-risk activity: {lst_en}.",
                   ev, docs, risk_floor=floor, criteria=criteria)
