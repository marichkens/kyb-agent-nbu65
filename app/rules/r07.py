"""R07 — UBOs and ownership structure (Reg. 65, Annex 4 pp. 1-4, 2-1).

Two checks:
1. The UBOs stated in the extract match the register's ownership chain
   (direct and indirect shares at or above the threshold).
2. The ownership structure the client submitted matches the register. The bank
   must obtain it from the client (Annex 4 p. 2(1)) and may not rely on the
   register alone (p. 4); discrepancies, with the date found, go to the client
   questionnaire within five working days of receipt (p. 2-1; Annex 23 pp. 21-22).
"""

from __future__ import annotations

from app.rules.base import Context, Finding, Status, Text, doc, evs

STRUCTURE_DOC = doc("Структура власності клієнта (дод. 4 п. 2 пп. 1; зразок — дод. 22), засвідчена керівником",
                    "Client's ownership structure (Annex 4 p. 2(1); template — Annex 22), certified by the director")
EXPLAIN_DOC = doc("Пояснення щодо КБВ та оновлена структура власності", "Explanation on UBOs and an updated ownership structure")
FOREIGN_DOC = doc("Легалізовані витяги з іноземних реєстрів щодо розкритих клієнтом власників (дод. 4 п. 3; дод. 2 п. 24)",
                  "Legalised extracts from foreign registers for owners disclosed by the client (Annex 4 p. 3; Annex 2 p. 24)")


def _chain_issues(ctx: Context) -> tuple[list[str], list[str]]:
    """Extract's UBOs vs the register's ownership chain."""
    p, own, th = ctx.profile, ctx.ownership, ctx.th
    thr, tol = th["kbv_threshold_pct"], th["kbv_share_tolerance_pct"]
    computed = {o.name: o.effective_pct for o in own.owners if o.effective_pct + 1e-9 >= thr}
    declared = {b.name: b.share_pct for b in p.beneficiaries}
    uk, en = [], []
    for name, pct in computed.items():
        if name not in declared:
            uk.append(f"{name} має {pct:.2f}% (≥{thr}%), але не зазначений як КБВ")
            en.append(f"{name} holds {pct:.2f}% (≥{thr}%) but is not declared as UBO")
        elif declared[name] is not None and abs(declared[name] - pct) > tol:
            uk.append(f"{name}: у виписці {declared[name]:.2f}%, за ланцюгом {pct:.2f}%")
            en.append(f"{name}: extract {declared[name]:.2f}%, chain {pct:.2f}%")
    for name in declared:
        if name not in computed and not own.unresolved:
            share = next((o.effective_pct for o in own.owners if o.name == name), 0.0)
            uk.append(f"{name} зазначений як КБВ, але за ланцюгом має {share:.2f}% (можливий контроль без володіння)")
            en.append(f"{name} is declared UBO but holds {share:.2f}% in the chain (possible control without ownership)")
    if own.unresolved:
        names = ", ".join(u["name"] for u in own.unresolved)
        uk.append(f"не розкрито власників: {names}")
        en.append(f"owners not resolved: {names}")
    return uk, en


def check(ctx: Context) -> Finding:
    p, own, cmp = ctx.profile, ctx.ownership, ctx.ownership_check
    ev = evs(p.ownership_structure_note.evidence, *[b.evidence for b in p.beneficiaries])
    uk, en = _chain_issues(ctx)
    docs: list[Text] = [EXPLAIN_DOC] if uk else []
    notes: list[Text] = []

    if cmp is None:
        # Annex 4 p. 2(1): the structure must come from the client; the register alone is not enough (p. 4).
        docs.append(STRUCTURE_DOC)
        tail_uk = " Структуру власності від клієнта не отримано — звірку з ЄДР (дод. 4 п. 2-1) не проведено."
        tail_en = " The client's ownership structure has not been received — no check against the register (Annex 4 p. 2-1)."
        if own.unresolved and not p.beneficiaries:
            return Finding(Status.NA, "Ланцюг не розкрито (є нерезиденти/невідомі власники); див. R06." + tail_uk,
                           "Chain not resolvable (non-resident/unknown owners); see R06." + tail_en, ev, docs)
    else:
        d = cmp.detected_on.strftime("%d.%m.%Y")
        if cmp.discrepancies:
            uk.append("розбіжності структури клієнта з ЄДР: " + "; ".join(x.uk for x in cmp.discrepancies))
            en.append("client structure vs register: " + "; ".join(x.en for x in cmp.discrepancies))
            dl_uk = f" (строк звірки — до {cmp.deadline:%d.%m.%Y})" if cmp.deadline else ""
            dl_en = f" (check due by {cmp.deadline:%d.%m.%Y})" if cmp.deadline else ""
            notes.append(Text(
                uk=f"Розбіжності щодо КБВ/структури власності з ЄДР виявлено {d}: внести до анкети клієнта "
                   f"з цією датою (дод. 4 п. 2-1; дод. 23 п. 21–22){dl_uk}.",
                en=f"Discrepancies with the register on UBOs/ownership found on {d}: record them in the client "
                   f"questionnaire with this date (Annex 4 p. 2-1; Annex 23 pp. 21–22){dl_en}."))
            if EXPLAIN_DOC not in docs:
                docs.append(EXPLAIN_DOC)
        if cmp.disclosed_beyond_registry:
            names = ", ".join(cmp.disclosed_beyond_registry)
            uk.append(f"клієнт розкрив власників, яких немає в ЄДР: {names} — потрібна верифікація")
            en.append(f"the client disclosed owners not in the register: {names} — verification required")
            docs.append(FOREIGN_DOC)
        if not uk:
            return Finding(Status.PASS,
                           f"КБВ відповідають ланцюгу володіння (покрито {own.coverage_pct:.0f}% капіталу); "
                           f"структура від клієнта збігається з ЄДР (звірено {d}).",
                           f"UBOs match the ownership chain ({own.coverage_pct:.0f}% traced); the client's structure "
                           f"matches the register (checked {d}).", ev)

    if uk:
        return Finding(Status.WARN, "; ".join(uk) + ". Передати на фінмоніторинг.",
                       "; ".join(en) + ". Refer to financial monitoring.", ev, docs, notes=notes)
    return Finding(Status.PASS,
                   f"КБВ відповідають ланцюгу володіння (покрито {own.coverage_pct:.0f}% капіталу)." + tail_uk,
                   f"UBOs match the ownership chain ({own.coverage_pct:.0f}% of capital traced)." + tail_en, ev, docs)
