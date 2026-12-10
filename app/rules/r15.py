"""R15 — signatory powers and their limitations."""

from app.rules.base import Context, Finding, Status, doc, evs
from app.validate.normalize import is_absent


def check(ctx: Context) -> Finding:
    p = ctx.profile
    if not p.signatories:
        return Finding(Status.WARN, "У виписці немає осіб з правом підпису.", "No authorised signatories in the extract.",
                       documents=[doc("Довіреність або рішення про призначення підписанта",
                                      "Power of attorney or appointment decision for the signatory")])
    lim = p.authority_limits
    if lim.present and not is_absent(lim.value):
        return Finding(Status.WARN, f"Обмеження повноважень: «{lim.value}».", f"Limitation of powers: “{lim.value}”.",
                       evs(lim.evidence),
                       [doc("Рішення загальних зборів учасників щодо повноважень керівника (для правочинів понад ліміт)",
                            "Shareholders’ resolution on the director’s powers (for transactions above the limit)")])
    names = ", ".join(s.name for s in p.signatories)
    return Finding(Status.PASS, f"Підписант(и): {names}; обмежень немає.", f"Signatory(ies): {names}; no limitations.",
                   evs(*[s.evidence for s in p.signatories], lim.evidence))
