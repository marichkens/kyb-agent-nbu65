"""R01 — the extract is not older than N days."""

from app.rules.base import Context, Finding, Status, doc, evs


def check(ctx: Context) -> Finding:
    dt = ctx.profile.extract_datetime
    n = ctx.th["extract_max_age_days"]
    fresh = doc("Свіжа виписка з ЄДР (не старша за %d днів)" % n, "A fresh EDR extract (not older than %d days)" % n)
    if not dt.present:
        return Finding(Status.WARN, "Не знайдено дату формування виписки.", "Extract date not found.", documents=[fresh])
    age = (ctx.as_of - dt.value.date()).days
    if age < 0:
        return Finding(Status.FAIL, f"Дата формування в майбутньому ({dt.value:%d.%m.%Y}) — можлива підробка.",
                       f"Extract dated in the future ({dt.value:%d.%m.%Y}) — possible tampering.", evs(dt.evidence))
    if age > n:
        return Finding(Status.WARN, f"Виписці {age} дн., допустимо до {n}.", f"Extract is {age} days old; limit {n}.",
                       evs(dt.evidence), [fresh])
    return Finding(Status.PASS, f"Виписці {age} дн. (ліміт {n}).", f"Extract is {age} days old (limit {n}).", evs(dt.evidence))
