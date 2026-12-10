"""R16 — extract vs. the client's questionnaire, if provided."""

from app.rules.base import Context, Finding, Status, doc
from app.validate.normalize import norm_name


def check(ctx: Context) -> Finding:
    q, p = ctx.questionnaire, ctx.profile
    if q is None:
        return Finding(Status.NA, "Анкету клієнта не подано.", "No client questionnaire provided.")
    diffs = []
    if q.full_name and norm_name(q.full_name) != p.full_name.value:
        diffs.append(("найменування", "name"))
    if q.edrpou and q.edrpou != p.edrpou.value:
        diffs.append(("код ЄДРПОУ", "EDRPOU"))
    if q.address and norm_name(q.address) != norm_name(p.address.value):
        diffs.append(("адреса", "address"))
    if q.head_name and (not p.head or norm_name(q.head_name) != p.head.name):
        diffs.append(("керівник", "director"))
    if q.beneficiaries and {norm_name(b) for b in q.beneficiaries} != {b.name for b in p.beneficiaries}:
        diffs.append(("КБВ", "UBOs"))
    if diffs:
        return Finding(Status.WARN, "Розбіжності з анкетою: " + ", ".join(d[0] for d in diffs) + ".",
                       "Questionnaire mismatches: " + ", ".join(d[1] for d in diffs) + ".",
                       documents=[doc("Уточнена анкета клієнта", "Corrected client questionnaire")])
    return Finding(Status.PASS, "Анкета збігається з випискою.", "Questionnaire matches the extract.")
