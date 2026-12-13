"""R09 — sanctions screening of the company, UBOs, director, founders."""

from app.rules.base import Context, Finding, Status, Text


def check(ctx: Context) -> Finding:
    th = ctx.th
    exact = [h for h in ctx.sanctions_hits if h.score >= th["sanctions_exact_score"] and h.full_name_match]
    partial = [h for h in ctx.sanctions_hits if h not in exact and h.score >= th["sanctions_partial_score"]]
    if exact:
        h = exact[0]
        return Finding(Status.STOP,
                       f"Збіг із санкційним списком {h.list_name}: {h.subject} ({h.subject_role}) ≈ «{h.entry_name}» "
                       f"[{h.entry_id}], схожість {h.score:.0f}%. Ескалація до фінмоніторингу.",
                       f"Sanctions list match {h.list_name}: {h.subject} ({h.subject_role}) ≈ “{h.entry_name}” "
                       f"[{h.entry_id}], similarity {h.score:.0f}%. Escalate to financial monitoring.",
                       criteria=[Text(uk=f"збіг із санкційним списком {h.list_name}: {h.subject} (дод. 19 розд. I п. 6)",
                                      en=f"sanctions list match {h.list_name}: {h.subject}")])
    if partial:
        lst = "; ".join(f"{h.subject} ≈ {h.entry_name} ({h.score:.0f}%)" for h in partial)
        return Finding(Status.WARN, f"Частковий збіг: {lst}. Потрібне ручне зіставлення (дата народження, громадянство).",
                       f"Partial match: {lst}. Manual disambiguation needed (date of birth, citizenship).")
    return Finding(Status.PASS, "Збігів із санкційними списками немає.", "No sanctions matches.")
