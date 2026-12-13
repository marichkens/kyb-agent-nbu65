"""R15 — signatory powers, their limitations and the client representative (Reg. 65, Annex 2 pp. 22–23).

A representative acting under a power of attorney issued abroad needs it legalized (apostille
or consular legalization) with a notarized translation, unless the powers were verified
electronically via the e-services verification subsystem by a qualified signature (p. 23).
That subsystem is not connected in the demo: the flag comes from the questionnaire.
"""

from app.rules.base import Context, Finding, Status, doc, evs
from app.validate.normalize import is_absent


def check(ctx: Context) -> Finding:
    p = ctx.profile
    uk, en, docs, ev = [], [], [], []
    if not p.signatories:
        uk.append("у виписці немає осіб з правом підпису")
        en.append("no authorised signatories in the extract")
        docs.append(doc("Довіреність або рішення про призначення підписанта",
                        "Power of attorney or appointment decision for the signatory"))
    lim = p.authority_limits
    if lim.present and not is_absent(lim.value):
        uk.append(f"обмеження повноважень: «{lim.value}»")
        en.append(f"limitation of powers: “{lim.value}”")
        ev.append(lim.evidence)
        docs.append(doc("Рішення загальних зборів учасників щодо повноважень керівника (для правочинів понад ліміт)",
                        "Shareholders’ resolution on the director’s powers (for transactions above the limit)"))
    rep = ctx.questionnaire.representative if ctx.questionnaire else None
    if rep:
        if not rep.verified_electronically:
            docs.append(doc(f"{rep.document.capitalize()} представника {rep.name} (оригінал або нотаріально засвідчена копія)",
                            f"The representative's {rep.document} ({rep.name}) — original or notarized copy"))
        if rep.issued_abroad and not rep.verified_electronically:
            gaps_uk = [g for g, ok in (("легалізація / апостиль", rep.legalized),
                                       ("нотаріально засвідчений переклад", rep.notarized_translation)) if not ok]
            gaps_en = [g for g, ok in (("legalization / apostille", rep.legalized),
                                       ("notarized translation", rep.notarized_translation)) if not ok]
            if gaps_uk:
                uk.append(f"іноземна {rep.document} представника {rep.name}: бракує — " + ", ".join(gaps_uk))
                en.append(f"foreign {rep.document} of {rep.name}: missing — " + ", ".join(gaps_en))
                docs.append(doc(f"{rep.document.capitalize()}, видана за кордоном: " + ", ".join(gaps_uk) + " (дод. 2 п. 22)",
                                f"{rep.document.capitalize()} issued abroad: " + ", ".join(gaps_en) + " (Annex 2 p. 22)"))
    if uk:
        msg_uk, msg_en = "; ".join(uk), "; ".join(en)
        return Finding(Status.WARN, msg_uk[0].upper() + msg_uk[1:] + ".", msg_en[0].upper() + msg_en[1:] + ".", evs(*ev), docs)
    names = ", ".join(s.name for s in p.signatories)
    extra_uk = f"; представник {rep.name} ({rep.document})" + (", повноваження перевірено електронно" if
                                                                 rep.verified_electronically else "") if rep else ""
    extra_en = f"; representative {rep.name} ({rep.document})" + (", powers verified electronically" if
                                                                    rep.verified_electronically else "") if rep else ""
    return Finding(Status.PASS, f"Підписант(и): {names}; обмежень немає{extra_uk}.",
                   f"Signatory(ies): {names}; no limitations{extra_en}.",
                   evs(*[s.evidence for s in p.signatories], lim.evidence), docs)
