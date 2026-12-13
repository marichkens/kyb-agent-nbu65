"""R09 — sanctions and terrorist-list screening of the company, UBOs, director, founders, signatories.

The kind of each list (config `sanctions_list_kinds`) decides the procedure:
- list of persons linked to terrorism / WMD — freeze immediately, without prior
  notice, and inform the SUO (Reg. 65, Annex 14; Annex 21 form);
- NSDC sanctions — no business relations until financial monitoring decides;
- foreign lists (EU, OFAC, UK) — escalation under the bank's internal documents.
A full match is a STOP with the action of its kind; a partial match is a WARN
that names the list kind, so the officer knows which procedure applies.
"""

from app.rules.base import Context, Finding, Status, Text, stop_action

KIND_UK = {"terrorist_list": "перелік осіб, пов'язаних з терористичною діяльністю", "sanctions_nsdc": "санкції РНБО",
           "sanctions_foreign": "іноземний санкційний список"}
KIND_EN = {"terrorist_list": "list of persons linked to terrorism", "sanctions_nsdc": "NSDC sanctions",
           "sanctions_foreign": "foreign sanctions list"}
ORDER = ["terrorist_list", "sanctions_nsdc", "sanctions_foreign"]


def _kind(ctx: Context, list_name: str) -> str:
    return ctx.cfg.get("sanctions_list_kinds", {}).get(list_name, ctx.cfg.get("default_list_kind", "sanctions_foreign"))


def check(ctx: Context) -> Finding:
    th = ctx.th
    exact = [h for h in ctx.sanctions_hits if h.score >= th["sanctions_exact_score"] and h.full_name_match]
    partial = [h for h in ctx.sanctions_hits if h not in exact and h.score >= th["sanctions_partial_score"]]
    if exact:
        exact.sort(key=lambda h: ORDER.index(_kind(ctx, h.list_name)) if _kind(ctx, h.list_name) in ORDER else 9)
        uk = [f"{h.subject} ({h.subject_role}) ≈ «{h.entry_name}» [{h.entry_id}, {h.list_name} — "
              f"{KIND_UK.get(_kind(ctx, h.list_name), _kind(ctx, h.list_name))}], схожість {h.score:.0f}%" for h in exact]
        en = [f"{h.subject} ({h.subject_role}) ≈ “{h.entry_name}” [{h.entry_id}, {h.list_name} — "
              f"{KIND_EN.get(_kind(ctx, h.list_name), _kind(ctx, h.list_name))}], similarity {h.score:.0f}%" for h in exact]
        actions, seen = [], set()
        for h in exact:
            k = _kind(ctx, h.list_name)
            if k not in seen:
                seen.add(k)
                actions.append(stop_action(ctx, k, subject=h.subject))
        return Finding(Status.STOP, "Збіг: " + "; ".join(uk) + ".", "Match: " + "; ".join(en) + ".",
                       criteria=[Text(uk=f"збіг: {h.subject} — {KIND_UK.get(_kind(ctx, h.list_name), h.list_name)} "
                                         f"(дод. 19 розд. I п. 6)",
                                      en=f"match: {h.subject} — {KIND_EN.get(_kind(ctx, h.list_name), h.list_name)}")
                                 for h in exact],
                       stop_actions=actions)
    if partial:
        lst_uk = "; ".join(f"{h.subject} ≈ {h.entry_name} ({h.score:.0f}%, {KIND_UK.get(_kind(ctx, h.list_name), h.list_name)})"
                           for h in partial)
        lst_en = "; ".join(f"{h.subject} ≈ {h.entry_name} ({h.score:.0f}%, {KIND_EN.get(_kind(ctx, h.list_name), h.list_name)})"
                           for h in partial)
        notes = []
        if any(_kind(ctx, h.list_name) == "terrorist_list" for h in partial):
            notes.append(Text(uk="Можливий збіг із переліком осіб, пов'язаних з терористичною діяльністю: розглянути й "
                                 "ескалювати за процедурою дод. 14 п. 2 пп. 3 до проведення будь-яких операцій.",
                              en="Possible match with the list of persons linked to terrorism: review and escalate under "
                                 "Annex 14 p. 2(3) before any operation."))
        return Finding(Status.WARN, f"Частковий збіг: {lst_uk}. Потрібне ручне зіставлення (дата народження, громадянство).",
                       f"Partial match: {lst_en}. Manual disambiguation needed (date of birth, citizenship).", notes=notes)
    return Finding(Status.PASS, "Збігів із санкційними списками і переліком терористів немає.",
                   "No matches with sanctions lists or the list of terrorists.")
