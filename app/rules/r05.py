"""R05 — identification data required by Art. 11 of Law 361-IX are present."""

from app.rules.base import Context, Finding, Status, doc

REQUIRED = [
    ("full_name", "повне найменування", "full name"),
    ("legal_form", "організаційно-правова форма", "legal form"),
    ("edrpou", "код ЄДРПОУ", "EDRPOU code"),
    ("address", "місцезнаходження", "registered address"),
    ("registration_date", "дата державної реєстрації", "registration date"),
    ("status", "стан", "status"),
]


def check(ctx: Context) -> Finding:
    p = ctx.profile
    missing = [(uk, en) for f, uk, en in REQUIRED if not getattr(p, f).present]
    if p.head is None:
        missing.append(("керівник", "director"))
    if not p.founders:
        missing.append(("засновники (учасники)", "founders"))
    if not p.beneficiaries and not p.kbv_absence_reason.present:
        missing.append(("відомості про КБВ", "UBO information"))
    if missing:
        return Finding(Status.WARN, "Відсутні: " + ", ".join(m[0] for m in missing) + ".",
                       "Missing: " + ", ".join(m[1] for m in missing) + ".",
                       documents=[doc("Документи, що підтверджують відсутні дані: " + ", ".join(m[0] for m in missing),
                                      "Documents confirming missing data: " + ", ".join(m[1] for m in missing))])
    return Finding(Status.PASS, "Усі ідентифікаційні дані наявні.", "All identification data present.")
