"""Draft client questionnaire of a resident legal entity (Reg. 65, Annex 23).

Every item says where its value comes from: the extract (with page and line),
the register, the client's questionnaire or this check. Items the agent cannot
fill are left to the officer. The draft is a starting point: the bank keeps the
questionnaire electronically and enters only data confirmed by documents
(Annex 1 pp. 22-23).
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.extract.schema import CompanyProfile, Evidence, Questionnaire
from app.rules.base import Text
from app.rules.r05 import COLLEGIAL

OFFICER = "officer"


class AnketaItem(BaseModel):
    no: str
    label: Text
    value: str | None = None
    source: str = OFFICER  # extract | register | questionnaire | check | officer
    evidence: Evidence | None = None


def _money(x: float | None) -> str | None:
    return None if x is None else f"{x:,.2f}".replace(",", " ") + " грн"


def build(profile: CompanyProfile, q: Questionnaire | None, verdict, ownership_check, pep_hits, as_of: date,
          registry_found: bool) -> list[AnketaItem]:
    p = profile
    items: list[AnketaItem] = []

    def add(no, uk, en, value=None, source=OFFICER, ev=None):
        if value in (None, "", []):
            value, source, ev = None, OFFICER, None
        items.append(AnketaItem(no=no, label=Text(uk=uk, en=en), value=value, source=source, evidence=ev))

    def ext(no, uk, en, sourced):
        add(no, uk, en, None if not sourced.present else str(sourced.value), "extract", sourced.evidence)

    qv = (lambda attr: getattr(q, attr, None)) if q else (lambda attr: None)
    names = " / ".join(x for x in (p.full_name.value, p.short_name.value) if x)
    add("1", "Повне та скорочене найменування", "Full and short name", names, "extract", p.full_name.evidence)
    ext("2", "Організаційно-правова форма", "Legal form", p.legal_form)
    add("3", "Форма власності", "Form of ownership")
    ext("4", "Місцезнаходження", "Registered address", p.address)
    add("5", "Кількість працівників", "Number of employees",
        None if qv("employees") is None else str(qv("employees")), "questionnaire")
    ext("6", "Код за ЄДРПОУ", "EDRPOU code", p.edrpou)
    add("7", "Дата державної реєстрації", "Date of state registration",
        p.registration_date.value.strftime("%d.%m.%Y") if p.registration_date.present else None, "extract",
        p.registration_date.evidence)
    ext("8", "Дата та номер запису в ЄДР", "Date and number of the register record", p.registration_record)
    add("9", "Контактні телефони", "Phone numbers", ", ".join(qv("phones") or []), "questionnaire")
    ext("10", "Відокремлені підрозділи", "Branches and separate units", p.branches)
    add("11", "Адреса електронної пошти", "E-mail", qv("email"), "questionnaire")
    add("12", "Дата встановлення ділових відносин", "Date business relations were established")
    add("13", "Рівень ризику (з датою встановлення)", "Risk level (with the date set)",
        f"{verdict.risk_label.uk} — попередньо, {as_of:%d.%m.%Y}; підтверджує працівник", "check")
    add("14", "Дата первинного заповнення анкети", "Date the questionnaire was first filled", f"{as_of:%d.%m.%Y}", "check")
    add("15", "Дата/спосіб верифікації", "Date/method of verification",
        f"{as_of:%d.%m.%Y}: звірка з ЄДР (дод. 2 п. 21)" if registry_found else None, "check")
    edd = "; ".join(n.uk for n in verdict.notes) or None
    add("16", "Інші заходи НПК (актуалізація, ПЗНП, моніторинг)", "Other CDD measures (updates, EDD, monitoring)",
        edd, "check")
    add("17", "Дата внесення останніх змін", "Date of the last change", f"{as_of:%d.%m.%Y}", "check")
    signers = "; ".join(f"{s.name} ({s.role or 'підписант'}) — ідентифікаційні дані заповнює працівник"
                        for s in p.signatories)
    rep = q.representative if q else None
    if rep:
        signers = "; ".join(x for x in (signers, f"представник: {rep.name}, {rep.document}"
                                        + (", видана за кордоном" if rep.issued_abroad else "")) if x)
    add("18", "Особи, що мають право розпоряджатися рахунками; представник клієнта",
        "Persons entitled to operate the accounts; client representative", signers or None,
        "extract" if p.signatories else "questionnaire", p.signatories[0].evidence if p.signatories else None)
    body = None
    if p.head:
        collegial = any(m in (p.head.role or "").lower() for m in COLLEGIAL)
        body = (f"колегіальний; {p.head.role}: {p.head.name}; склад членів — заповнює працівник" if collegial
                else f"одноосібний — {p.head.role or 'керівник'}: {p.head.name}")
    add("19", "Дані про виконавчий орган (назва, ПІБ членів)", "Executive body (name, members)",
        body, "extract", p.head.evidence if p.head else None)
    add("20", "ПІБ керівника", "Name of the director", p.head.name if p.head else None, "extract",
        p.head.evidence if p.head else None)

    kbv = "; ".join(f"{b.name}, {b.citizenship or '?'}, {b.share_pct if b.share_pct is not None else '?'}%"
                    for b in p.beneficiaries) or (f"відсутній: {p.kbv_absence_reason.value}"
                                                   if p.kbv_absence_reason.present else None)
    if kbv and ownership_check is not None:
        kbv += ("; розбіжності з ЄДР виявлено " + f"{ownership_check.detected_on:%d.%m.%Y}"
                if any(d.kind == "kbv" for d in ownership_check.discrepancies) else "; розбіжностей з ЄДР немає")
    add("21", "Дані про КБВ / факт відсутності; дата виявлення розбіжностей з ЄДР",
        "UBO data / fact of absence; date discrepancies with the register were found", kbv, "extract",
        p.beneficiaries[0].evidence if p.beneficiaries else p.kbv_absence_reason.evidence)
    struct = "; ".join(f"{f.name} — {f.share_pct:g}%" if f.share_pct is not None else f.name for f in p.founders) or None
    if struct and ownership_check is not None:
        struct += ("; розбіжності з ЄДР виявлено " + f"{ownership_check.detected_on:%d.%m.%Y}"
                   if any(d.kind != "kbv" for d in ownership_check.discrepancies) else "; розбіжностей з ЄДР немає")
    add("22", "Структура власності (пряме володіння) з частками; дата виявлення розбіжностей",
        "Ownership structure (direct) with shares; date discrepancies were found", struct, "extract",
        p.founders[0].evidence if p.founders else None)
    def _pep(h):
        pos = h.position or h.details
        left = f", залишив посаду {h.left_office:%d.%m.%Y}" if h.left_office else ""
        return f"можливий збіг: {h.subject} ≈ {h.entry_name} ({pos}{left})"
    pep = ("; ".join(_pep(h) for h in pep_hits) + "; дата виявлення " + f"{as_of:%d.%m.%Y}"
           + "; дата дозволу керівника банку — заповнює працівник") if pep_hits else \
        f"збігів із переліком PEP не виявлено ({as_of:%d.%m.%Y})"
    add("23", "Належність до PEP (дата виявлення, дозвіл керівника банку, посада)",
        "PEP status (date found, senior management approval, position)", pep, "check")
    parent = qv("parent_group") or "; ".join(f.name for f in p.founders if f.kind == "legal") or None
    add("24", "Материнська компанія, група, дочірні підприємства", "Parent company, group, subsidiaries", parent,
        "questionnaire" if qv("parent_group") else "extract")
    add("25", "Розмір статутного капіталу", "Authorised capital", _money(p.capital_uah.value), "extract",
        p.capital_uah.evidence)
    add("26", "Види економічної діяльності", "Economic activities",
        "; ".join(f"{k.code} {k.name}{' (основний)' if k.primary else ''}" for k in p.kved), "extract",
        p.kved[0].evidence if p.kved else None)
    add("27", "Зміст/суть діяльності", "Nature of business", qv("activity_description"), "questionnaire")
    add("28", "Послуги банку, якими користується клієнт", "Bank services used", ", ".join(qv("services") or []),
        "questionnaire")
    add("29", "Рахунки, відкриті в банку", "Accounts opened with the bank")
    add("30", "Рахунки в інших банках", "Accounts with other banks", "; ".join(qv("other_bank_accounts") or []),
        "questionnaire")
    add("31", "Джерела надходження коштів", "Sources of funds", qv("sources_of_funds"), "questionnaire")
    add("31-1", "Максимальна сума операцій на місяць", "Maximum monthly volume of operations",
        _money(qv("max_monthly_turnover_uah")), "questionnaire")
    add("32", "Дата відмови від ділових відносин", "Date business relations were refused")
    add("33", "Дата замороження активів", "Date assets were frozen")
    add("34", "Дата розмороження активів", "Date assets were unfrozen")
    return items
