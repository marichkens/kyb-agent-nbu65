"""R12 — activity code (KVED) on the bank's higher-risk list."""

from app.rules.base import Context, Finding, Status, doc, evs


def check(ctx: Context) -> Finding:
    codes = ctx.reference["kved"]["codes"]
    hits = [k for k in ctx.profile.kved if k.code in codes]
    if hits:
        lst = "; ".join(f"{k.code} {'(основний) ' if k.primary else ''}— {codes[k.code]}" for k in hits)
        return Finding(Status.WARN, f"КВЕД підвищеного ризику: {lst}.",
                       "Higher-risk activity codes: " + ", ".join(k.code for k in hits) + ".",
                       evs(*[k.evidence for k in hits]),
                       [doc("Опис фактичної діяльності, основні контрагенти, договори",
                            "Description of actual business, key counterparties, contracts")])
    return Finding(Status.PASS, "КВЕД не належать до переліку підвищеного ризику.", "No higher-risk activity codes.")
