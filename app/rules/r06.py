"""R06 — UBO is disclosed, or its absence is justified (Reg. 65, Annex 4 pp. 1, 6).

A listed issuer that must publicly disclose its UBOs, or its subsidiary or
representative office, may be recorded as having no UBO (Annex 4 p. 6); the bank
then needs evidence of the listing and of the public disclosure."""

from app.rules.base import Context, Finding, Status, doc, evs
from app.validate.normalize import is_absent

DOCS = [
    doc("Схема структури власності, засвідчена керівником", "Ownership structure chart certified by the director"),
    doc("Документи, що підтверджують КБВ (реєстри/витяги нерезидентів-власників)",
        "Documents evidencing the UBO (registers/extracts of non-resident owners)"),
]

ISSUER_MARKERS = ("емітент", "біржі", "біржа", "лістинг", "публічн")
ISSUER_DOC = doc("Підтвердження лістингу на міжнародно визнаній біржі та публічного розкриття КБВ "
                 "(для дочірнього підприємства — і структура групи)",
                 "Evidence of listing on an internationally recognised exchange and of public UBO disclosure "
                 "(for a subsidiary — also the group structure)")


def check(ctx: Context) -> Finding:
    p = ctx.profile
    if p.beneficiaries:
        names = ", ".join(b.name for b in p.beneficiaries)
        return Finding(Status.PASS, f"КБВ зазначено: {names}.", f"UBO disclosed: {names}.",
                       evs(*[b.evidence for b in p.beneficiaries]))
    reason = p.kbv_absence_reason
    if reason.present and any(m in reason.value.casefold() for m in ISSUER_MARKERS):
        return Finding(Status.WARN, f"КБВ відсутній як у публічного емітента: «{reason.value}». "
                       "Підтвердити лістинг і розкриття КБВ (дод. 4 п. 6).",
                       f"No UBO as a listed issuer: “{reason.value}”. Confirm the listing and UBO disclosure (Annex 4 p. 6).",
                       evs(reason.evidence), [ISSUER_DOC])
    if reason.present and not is_absent(reason.value):
        return Finding(Status.WARN, f"КБВ відсутній, причина: «{reason.value}». Потрібне підтвердження.",
                       f"No UBO; stated reason: “{reason.value}”. Needs confirmation.", evs(reason.evidence), DOCS[:1])
    return Finding(Status.FAIL, "КБВ не зазначено і причину відсутності не обґрунтовано.",
                   "No UBO disclosed and no justification for its absence.",
                   evs(reason.evidence, p.ownership_structure_note.evidence), DOCS)
