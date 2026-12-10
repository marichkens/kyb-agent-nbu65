"""R14 — mass registration address / director / founder."""

from app.rules.base import Context, Finding, Status, doc, evs
from app.validate.normalize import norm_name


def check(ctx: Context) -> Finding:
    p, mr, th = ctx.profile, ctx.reference["mass"], ctx.th
    flags_uk, flags_en, ev = [], [], []
    addr = norm_name(p.address.value)
    for a in mr.get("addresses", []):
        if norm_name(a["pattern"]) in addr and a["entities"] >= th["mass_registration_min"]:
            flags_uk.append(f"масова адреса ({a['entities']} юросіб)"); flags_en.append(f"mass address ({a['entities']} entities)")
            ev.append(p.address.evidence)
    people = {norm_name(x["name"]): x for x in mr.get("persons", [])}
    for person, e in [(p.head.name, p.head.evidence) if p.head else (None, None),
                      *[(f.name, f.evidence) for f in p.founders]]:
        if person and person in people and people[person]["entities"] >= th["mass_registration_min"]:
            flags_uk.append(f"масова особа {person} ({people[person]['entities']} юросіб)")
            flags_en.append(f"mass nominee {person} ({people[person]['entities']} entities)")
            ev.append(e)
    if flags_uk:
        return Finding(Status.WARN, "; ".join(flags_uk) + ". Ознака фіктивності.", "; ".join(flags_en) + ". Shell indicator.",
                       evs(*ev), [doc("Договір оренди/право користування приміщенням", "Lease or right to use the premises")])
    return Finding(Status.PASS, "Ознак масової реєстрації не виявлено.", "No mass-registration indicators.")
