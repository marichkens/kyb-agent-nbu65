"""R18 — purpose and nature of the business relationship (Reg. 65, Annex 1 pp. 5, 5-1).

Before business relations the bank establishes the nature, scale and kind of
the client's activity, the services it wants and the monthly volume of
operations with a clear maximum (p. 5), and checks the client's financial
capacity for that volume (p. 5-1). None of this is in the register extract; it
comes from the client questionnaire (Annex 23 pp. 27, 28, 31, 31-1).

The plausibility check is a signal for the officer, not a judgement: it only
asks for evidence of financial capacity when the stated volume is large
compared with the stated revenue, or large with no revenue stated.
"""

from __future__ import annotations

from app.rules.base import Context, Finding, Status, doc

QUESTIONNAIRE_DOC = doc("Анкета клієнта: суть діяльності, послуги банку, джерела коштів, максимальна сума операцій "
                        "на місяць (дод. 1 п. 5; дод. 23)",
                        "Client questionnaire: nature of business, bank services, sources of funds, maximum monthly "
                        "volume (Annex 1 p. 5; Annex 23)")
CAPACITY_DOC = doc("Фінансова звітність за останній період або інші документи, що підтверджують фінансову "
                   "спроможність для заявленого обсягу операцій (дод. 1 п. 5-1)",
                   "Latest financial statements or other evidence of financial capacity for the stated volume "
                   "(Annex 1 p. 5-1)")

REQUIRED = [
    ("activity_description", "суть і масштаб діяльності", "nature and scale of business"),
    ("services", "послуги банку, за якими звертається клієнт", "bank services requested"),
    ("max_monthly_turnover_uah", "максимальна сума операцій на місяць", "maximum monthly volume"),
    ("sources_of_funds", "джерела надходження коштів", "sources of funds"),
]


def _money(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def check(ctx: Context) -> Finding:
    q, th = ctx.questionnaire, ctx.th
    if q is None:
        return Finding(Status.NA, "Анкету клієнта не подано — мету й характер відносин не встановлено.",
                       "No client questionnaire — purpose and nature of the relationship not established.",
                       documents=[QUESTIONNAIRE_DOC])

    missing = [(uk, en) for key, uk, en in REQUIRED if getattr(q, key) in (None, "", [])]
    issues_uk = [f"не зазначено: {', '.join(m[0] for m in missing)}"] if missing else []
    issues_en = [f"missing: {', '.join(m[1] for m in missing)}"] if missing else []
    docs = [QUESTIONNAIRE_DOC] if missing else []

    vol = q.max_monthly_turnover_uah
    if vol:
        if q.annual_revenue_uah:
            ratio = vol * 12 / q.annual_revenue_uah
            if ratio > th["turnover_to_revenue_max"]:
                issues_uk.append(f"річний обсяг операцій ({_money(vol * 12)} грн) у {ratio:.1f} раза перевищує заявлений "
                                 f"дохід ({_money(q.annual_revenue_uah)} грн)")
                issues_en.append(f"annual volume ({_money(vol * 12)} UAH) is {ratio:.1f}× the stated revenue "
                                 f"({_money(q.annual_revenue_uah)} UAH)")
                docs.append(CAPACITY_DOC)
        elif vol >= th["capacity_check_from_uah"]:
            issues_uk.append(f"заявлено до {_money(vol)} грн на місяць без даних про дохід")
            issues_en.append(f"up to {_money(vol)} UAH a month stated without revenue data")
            docs.append(CAPACITY_DOC)

    if issues_uk:
        return Finding(Status.WARN, "Мета й характер відносин: " + "; ".join(issues_uk) + ".",
                       "Purpose and nature of the relationship: " + "; ".join(issues_en) + ".", documents=docs)
    return Finding(Status.PASS,
                   f"Мету й характер відносин встановлено; максимальна сума операцій — {_money(vol)} грн на місяць.",
                   f"Purpose and nature established; maximum monthly volume {_money(vol)} UAH.")
