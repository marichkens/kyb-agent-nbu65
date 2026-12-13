"""R10 — PEP screening of UBOs and the director."""

from app.rules.base import Context, Finding, Status, Text, doc


def check(ctx: Context) -> Finding:
    hits = [h for h in ctx.pep_hits if h.score >= ctx.th["pep_match_score"]]
    if hits:
        lst = "; ".join(f"{h.subject} ({h.subject_role}) ≈ {h.entry_name}: {h.details}" for h in hits)
        return Finding(Status.WARN, f"Можливий PEP: {lst}. Посилені заходи, погодження керівника.",
                       f"Possible PEP: {lst}. Enhanced measures, senior management approval.",
                       documents=[doc("Відомості про джерела коштів і статків PEP", "Source of funds and wealth of the PEP")],
                       criteria=[Text(uk=f"можлива належність до PEP: {h.subject} (дод. 9)", en=f"possible PEP: {h.subject}")
                                 for h in hits])
    return Finding(Status.PASS, "Збігів із переліком PEP немає.", "No PEP matches.")
