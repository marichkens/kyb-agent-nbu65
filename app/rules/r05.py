"""R05 — identification data required by Art. 11 of Law 361-IX are present, including the
executive body: its name and the names of its members (Reg. 65, Annex 2 p. 26)."""

from app.rules.base import Context, Finding, Status, doc

REQUIRED = [
    ("full_name", "повне найменування", "full name"),
    ("legal_form", "організаційно-правова форма", "legal form"),
    ("edrpou", "код ЄДРПОУ", "EDRPOU code"),
    ("address", "місцезнаходження", "registered address"),
    ("registration_date", "дата державної реєстрації", "registration date"),
    ("status", "стан", "status"),
]
# The extract names only the head; a collegial body needs the list of its members.
COLLEGIAL = ("правлін", "дирекці", "виконавчої ради", "виконавчого комітету", "голова ради")


def check(ctx: Context) -> Finding:
    p = ctx.profile
    missing = [(uk, en) for f, uk, en in REQUIRED if not getattr(p, f).present]
    if p.head is None:
        missing.append(("керівник / виконавчий орган", "director / executive body"))
    elif not p.head.role:
        missing.append(("назва виконавчого органу (посада керівника)", "name of the executive body (director's position)"))
    if not p.founders:
        missing.append(("засновники (учасники)", "founders"))
    if not p.beneficiaries and not p.kbv_absence_reason.present:
        missing.append(("відомості про КБВ", "UBO information"))
    docs = []
    collegial = p.head is not None and any(m in (p.head.role or "").lower() for m in COLLEGIAL)
    if collegial:
        docs.append(doc("Склад колегіального виконавчого органу: назва органу і ПІБ членів (дод. 2 п. 26)",
                        "Members of the collegial executive body: name of the body and members' names (Annex 2 p. 26)"))
    if missing:
        return Finding(Status.WARN, "Відсутні: " + ", ".join(m[0] for m in missing) + ".",
                       "Missing: " + ", ".join(m[1] for m in missing) + ".",
                       documents=[doc("Документи, що підтверджують відсутні дані: " + ", ".join(m[0] for m in missing),
                                      "Documents confirming missing data: " + ", ".join(m[1] for m in missing)), *docs])
    if collegial:
        return Finding(Status.WARN, f"Виконавчий орган колегіальний ({p.head.role}): у виписці лише голова, "
                                    "потрібен склад членів.",
                       f"Collegial executive body ({p.head.role}): the extract names only the chair; members are needed.",
                       documents=docs)
    return Finding(Status.PASS, f"Усі ідентифікаційні дані наявні; виконавчий орган — одноосібний ({p.head.role}).",
                   f"All identification data present; single-person executive body ({p.head.role}).")
