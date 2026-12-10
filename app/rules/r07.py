"""R07 — declared UBOs match the ownership chain (direct/indirect ≥ threshold)."""

from app.rules.base import Context, Finding, Status, doc, evs


def check(ctx: Context) -> Finding:
    p, own, th = ctx.profile, ctx.ownership, ctx.th
    thr, tol = th["kbv_threshold_pct"], th["kbv_share_tolerance_pct"]
    computed = {o.name: o.effective_pct for o in own.owners if o.effective_pct + 1e-9 >= thr}
    declared = {b.name: b.share_pct for b in p.beneficiaries}

    if own.unresolved and not declared:
        return Finding(Status.NA, "Ланцюг не розкрито (є нерезиденти/невідомі власники); див. R06.",
                       "Chain not resolvable (non-resident/unknown owners); see R06.")

    issues_uk, issues_en = [], []
    for name, pct in computed.items():
        if name not in declared:
            issues_uk.append(f"{name} має {pct:.2f}% (≥{thr}%), але не зазначений як КБВ")
            issues_en.append(f"{name} holds {pct:.2f}% (≥{thr}%) but is not declared as UBO")
        elif declared[name] is not None and abs(declared[name] - pct) > tol:
            issues_uk.append(f"{name}: у виписці {declared[name]:.2f}%, за ланцюгом {pct:.2f}%")
            issues_en.append(f"{name}: extract {declared[name]:.2f}%, chain {pct:.2f}%")
    for name in declared:
        if name not in computed and not own.unresolved:
            share = next((o.effective_pct for o in own.owners if o.name == name), 0.0)
            issues_uk.append(f"{name} зазначений як КБВ, але за ланцюгом має {share:.2f}% (можливий контроль без володіння)")
            issues_en.append(f"{name} is declared UBO but holds {share:.2f}% in the chain (possible control without ownership)")
    if own.unresolved:
        names = ", ".join(u["name"] for u in own.unresolved)
        issues_uk.append(f"не розкрито власників: {names}")
        issues_en.append(f"owners not resolved: {names}")

    ev = evs(p.ownership_structure_note.evidence, *[b.evidence for b in p.beneficiaries])
    if issues_uk:
        return Finding(Status.WARN, "; ".join(issues_uk) + ". Передати на фінмоніторинг.",
                       "; ".join(issues_en) + ". Refer to financial monitoring.", ev,
                       [doc("Пояснення щодо КБВ та оновлена структура власності",
                            "Explanation on UBOs and an updated ownership structure")])
    return Finding(Status.PASS, f"КБВ відповідають ланцюгу володіння (покрито {own.coverage_pct:.0f}% капіталу).",
                   f"UBOs match the ownership chain ({own.coverage_pct:.0f}% of capital traced).", ev)
