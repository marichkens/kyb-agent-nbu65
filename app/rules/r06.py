"""R06 — UBO is disclosed, or its absence is justified."""

from app.rules.base import Context, Finding, Status, doc, evs
from app.validate.normalize import is_absent

DOCS = [
    doc("Схема структури власності, засвідчена керівником", "Ownership structure chart certified by the director"),
    doc("Документи, що підтверджують КБВ (реєстри/витяги нерезидентів-власників)",
        "Documents evidencing the UBO (registers/extracts of non-resident owners)"),
]


def check(ctx: Context) -> Finding:
    p = ctx.profile
    if p.beneficiaries:
        names = ", ".join(b.name for b in p.beneficiaries)
        return Finding(Status.PASS, f"КБВ зазначено: {names}.", f"UBO disclosed: {names}.",
                       evs(*[b.evidence for b in p.beneficiaries]))
    reason = p.kbv_absence_reason
    if reason.present and not is_absent(reason.value):
        return Finding(Status.WARN, f"КБВ відсутній, причина: «{reason.value}». Потрібне підтвердження.",
                       f"No UBO; stated reason: “{reason.value}”. Needs confirmation.", evs(reason.evidence), DOCS[:1])
    return Finding(Status.FAIL, "КБВ не зазначено і причину відсутності не обґрунтовано.",
                   "No UBO disclosed and no justification for its absence.",
                   evs(reason.evidence, p.ownership_structure_note.evidence), DOCS)
