"""R08 — non-residents in ownership; higher-risk jurisdictions."""

from app.rules.base import Context, Finding, Status, doc, evs


def check(ctx: Context) -> Finding:
    p, c = ctx.profile, ctx.reference["countries"]
    risky = set(c["high_risk"]) | set(c["elevated"])
    flags_uk, flags_en, ev = [], [], []
    for f in p.founders:
        if f.country and f.country != "UA":
            tag = " (юрисдикція підвищеного ризику)" if f.country in risky else ""
            flags_uk.append(f"засновник-нерезидент {f.name}, {f.country}{tag}")
            flags_en.append(f"non-resident founder {f.name}, {f.country}{' (higher-risk jurisdiction)' if tag else ''}")
            ev.append(f.evidence)
    for b in p.beneficiaries:
        if b.citizenship and b.citizenship != "UA":
            flags_uk.append(f"КБВ-нерезидент {b.name}, {b.citizenship}")
            flags_en.append(f"non-resident UBO {b.name}, {b.citizenship}")
            ev.append(b.evidence)
    if flags_uk:
        return Finding(Status.WARN, "; ".join(flags_uk) + ". Посилені заходи належної перевірки.",
                       "; ".join(flags_en) + ". Enhanced due diligence.", evs(*ev),
                       [doc("Легалізований витяг з торгового (банківського, судового) реєстру країни реєстрації нерезидента "
                            "та реєстр його учасників (дод. 2 п. 24; дод. 4 п. 3)",
                            "Legalised extract from the trade (banking, court) register of the non-resident's country and "
                            "its shareholder register (Annex 2 p. 24; Annex 4 p. 3)"),
                        doc("Пояснення економічного сенсу нерезидентної структури",
                            "Explanation of the business rationale for the non-resident structure")])
    return Finding(Status.PASS, "Нерезидентів у власності немає.", "No non-residents in ownership.")
