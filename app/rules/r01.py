"""R01 — the extract is not older than N days (bank internal policy).

The primary verification is the register on the check date (R02, Annex 2 p. 21); the PDF
extract is secondary. So a stale extract only matters when the register could not be
checked: then a fresh extract is requested. With the register checked it is information.
A date in the future is always a FAIL (possible tampering).
"""

from app.rules.base import Context, Finding, Status, doc, evs


def check(ctx: Context) -> Finding:
    dt = ctx.profile.extract_datetime
    n = ctx.th["extract_max_age_days"]
    fresh = doc("Свіжа виписка з ЄДР (не старша за %d днів)" % n, "A fresh EDR extract (not older than %d days)" % n)
    if not dt.present:
        if ctx.registry is not None:
            return Finding(Status.PASS, "Дату виписки не знайдено; дані звірено з ЄДР на дату перевірки (R02).",
                           "Extract date not found; data checked against the register on the check date (R02).")
        return Finding(Status.WARN, "Не знайдено дату формування виписки.", "Extract date not found.", documents=[fresh])
    age = (ctx.as_of - dt.value.date()).days
    if age < 0:
        return Finding(Status.FAIL, f"Дата формування в майбутньому ({dt.value:%d.%m.%Y}) — можлива підробка.",
                       f"Extract dated in the future ({dt.value:%d.%m.%Y}) — possible tampering.", evs(dt.evidence))
    if age > n:
        if ctx.registry is not None:
            return Finding(Status.PASS, f"Виписці {age} дн. (ліміт {n}), але дані звірено з ЄДР на дату перевірки (R02).",
                           f"Extract is {age} days old (limit {n}), but data were checked against the register (R02).",
                           evs(dt.evidence))
        return Finding(Status.WARN, f"Виписці {age} дн., допустимо до {n}; звірка з ЄДР недоступна.",
                       f"Extract is {age} days old; limit {n}; register check unavailable.", evs(dt.evidence), [fresh])
    return Finding(Status.PASS, f"Виписці {age} дн. (ліміт {n}).", f"Extract is {age} days old (limit {n}).", evs(dt.evidence))
