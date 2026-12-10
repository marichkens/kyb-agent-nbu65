"""R04 — EDRPOU checksum."""

from app.rules.base import Context, Finding, Status, evs
from app.validate.edrpou import is_valid


def check(ctx: Context) -> Finding:
    code = ctx.profile.edrpou
    if not code.present:
        return Finding(Status.FAIL, "Код ЄДРПОУ не знайдено — ручна перевірка.", "EDRPOU code not found — manual review.")
    if not is_valid(code.value):
        hint_uk = " Документ — скан: ймовірна помилка OCR." if ctx.is_scan else ""
        hint_en = " The document is a scan: likely an OCR error." if ctx.is_scan else ""
        return Finding(Status.FAIL, f"Код {code.value} не проходить контрольну суму.{hint_uk} Ручна перевірка.",
                       f"Code {code.value} fails the checksum.{hint_en} Manual review.", evs(code.evidence))
    return Finding(Status.PASS, f"Код {code.value} валідний.", f"Code {code.value} is valid.", evs(code.evidence))
