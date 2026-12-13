"""R11 — link to the aggressor state (citizenship, residence, address, founders)."""

from app.rules.base import Context, Finding, Status, Text, evs, stop_action


def check(ctx: Context) -> Finding:
    p, c = ctx.profile, ctx.reference["countries"]
    aggr = set(c["aggressor"])
    found_uk, found_en, ev = [], [], []
    for f in p.founders:
        if f.country in aggr:
            found_uk.append(f"засновник {f.name} ({f.country})"); found_en.append(f"founder {f.name} ({f.country})")
            ev.append(f.evidence)
    for b in p.beneficiaries:
        if b.citizenship in aggr:
            found_uk.append(f"КБВ {b.name} ({b.citizenship})"); found_en.append(f"UBO {b.name} ({b.citizenship})")
            ev.append(b.evidence)
    addr = (p.address.value or "").casefold()
    if any(m in addr for m in c.get("aggressor_address_markers", [])):
        found_uk.append("адреса"); found_en.append("address"); ev.append(p.address.evidence)
    if found_uk:
        return Finding(Status.STOP, "Зв'язок із державою-агресором: " + ", ".join(found_uk) + ". Неприйнятно високий ризик.",
                       "Link to the aggressor state: " + ", ".join(found_en) + ". Unacceptably high risk.", evs(*ev),
                       criteria=[Text(uk="зв'язок із державою-агресором: " + ", ".join(found_uk) + " (п. 61)",
                                      en="link to the aggressor state: " + ", ".join(found_en))],
                       stop_actions=[stop_action(ctx, "aggressor")])
    return Finding(Status.PASS, "Зв'язку з державою-агресором не виявлено.", "No link to the aggressor state found.")
