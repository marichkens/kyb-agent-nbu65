"""R10 — PEP screening of UBOs and the director (Law 361-IX, Art. 11(14); Reg. 65, Annex 9).

A current PEP, or a former PEP who left office less than `pep_former_months` ago, needs
enhanced measures: the bank head's (or authorised person's) approval of the relationship
and the source of wealth and funds. The approval is the bank's, so the agent only reminds;
the draft questionnaire (Annex 23 p. 23) carries the date found and the position.
A PEP who left office earlier is a risk criterion without points.
"""

import calendar
from datetime import date

from app.rules.base import Context, Finding, Status, Text, doc

CAT_UK = {"domestic": "національний PEP", "foreign": "іноземний PEP", "international": "PEP міжнародної організації",
          "family": "член сім'ї PEP", "associate": "пов'язана з PEP особа"}
CAT_EN = {"domestic": "domestic PEP", "foreign": "foreign PEP", "international": "international-organisation PEP",
          "family": "PEP family member", "associate": "PEP close associate"}


def months_before(d: date, months: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 - months, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def _who(h, lang):
    cat = (CAT_UK if lang == "uk" else CAT_EN).get(h.category, "PEP")
    pos = f", {h.position}" if h.position else ""
    left = (f", залишив посаду {h.left_office:%d.%m.%Y}" if lang == "uk" else f", left office {h.left_office:%d.%m.%Y}") \
        if h.left_office else ""
    return f"{h.subject} ({h.subject_role}) ≈ {h.entry_name}: {cat}{pos}{left}"


def check(ctx: Context) -> Finding:
    hits = [h for h in ctx.pep_hits if h.score >= ctx.th["pep_match_score"]]
    cutoff = months_before(ctx.as_of, ctx.th.get("pep_former_months", 12))
    active = [h for h in hits if h.left_office is None or h.left_office > cutoff]
    former = [h for h in hits if h not in active]
    crit = [Text(uk=f"колишній PEP, посаду залишено понад {ctx.th.get('pep_former_months', 12)} міс. тому: {h.subject} "
                    f"(дод. 9) — заходи за оцінкою ризику",
                 en=f"former PEP, left office over {ctx.th.get('pep_former_months', 12)} months ago: {h.subject}")
            for h in former]
    if active:
        return Finding(Status.WARN,
                       "Можливий PEP: " + "; ".join(_who(h, "uk") for h in active) + ". Посилені заходи.",
                       "Possible PEP: " + "; ".join(_who(h, "en") for h in active) + ". Enhanced measures.",
                       documents=[doc("Відомості про джерела статків і коштів PEP (дод. 9)",
                                      "Source of wealth and funds of the PEP (Annex 9)")],
                       notes=[Text(uk="Ділові відносини з PEP — лише з дозволу керівника банку або уповноваженої ним особи "
                                      "(дод. 9). У анкеті (дод. 23 п. 23) зазначити дату виявлення, дату дозволу і посаду.",
                                   en="Business relations with a PEP only with the approval of the bank's head or a person "
                                      "they authorise (Annex 9). Record in the questionnaire (Annex 23 p. 23) the date found, "
                                      "the date of approval and the position.")],
                       criteria=[Text(uk=f"можлива належність до PEP: {h.subject} — "
                                         f"{CAT_UK.get(h.category, 'PEP')} (дод. 9)",
                                      en=f"possible PEP: {h.subject} — {CAT_EN.get(h.category, 'PEP')}") for h in active]
                       + crit)
    if former:
        return Finding(Status.PASS, "Колишній PEP: " + "; ".join(_who(h, "uk") for h in former)
                       + ". Строк обов'язкових заходів минув; ризик — за оцінкою банку.",
                       "Former PEP: " + "; ".join(_who(h, "en") for h in former)
                       + ". Mandatory measures period has passed; risk-based.", criteria=crit)
    return Finding(Status.PASS, "Збігів із переліком PEP немає.", "No PEP matches.")
