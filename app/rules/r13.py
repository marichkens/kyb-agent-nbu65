"""R13 — company younger than N months or recent change of owner/director."""

from app.rules.base import Context, Finding, Status, Text, evs

CHANGE_MARKERS = ("засновник", "учасник", "керівник", "бенефіціар", "власник")


def _months(a, b) -> float:
    return (b - a).days / 30.44


def check(ctx: Context) -> Finding:
    p, th = ctx.profile, ctx.th
    flags_uk, flags_en, ev = [], [], []
    if p.registration_date.present:
        m = _months(p.registration_date.value, ctx.as_of)
        if m < th["young_company_months"]:
            flags_uk.append(f"компанія зареєстрована {m:.1f} міс. тому"); flags_en.append(f"registered {m:.1f} months ago")
            ev.append(p.registration_date.evidence)
    if p.last_change_date.present:
        m = _months(p.last_change_date.value, ctx.as_of)
        note = (p.last_change_note.value or "").casefold()
        if m < th["recent_change_months"] and any(k in note for k in CHANGE_MARKERS):
            flags_uk.append(f"{m:.1f} міс. тому: {p.last_change_note.value}")
            flags_en.append(f"{m:.1f} months ago: change of owners/director")
            ev.append(p.last_change_date.evidence)
    if p.head and p.head.since and _months(p.head.since, ctx.as_of) < th["recent_change_months"]:
        if not any("керівник" in f for f in flags_uk):
            flags_uk.append(f"керівник призначений {p.head.since:%d.%m.%Y}")
            flags_en.append(f"director appointed {p.head.since:%d.%m.%Y}")
            ev.append(p.head.evidence)
    if flags_uk:
        return Finding(Status.WARN, "; ".join(flags_uk) + ".", "; ".join(flags_en) + ".", evs(*ev),
                       criteria=[Text(uk=f"{u} (дод. 19 розд. I п. 3 пп. 2, п. 5 пп. 2)", en=e)
                                 for u, e in zip(flags_uk, flags_en)])
    return Finding(Status.PASS, "Компанія не нова, нещодавніх змін власника/керівника немає.",
                   "Not a new company; no recent change of owner/director.")
