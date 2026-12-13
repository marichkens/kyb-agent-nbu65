"""UI / report strings in Ukrainian and English."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "app_title": {"uk": "KYB-перевірка юрособи за Положенням НБУ №65", "en": "Legal entity KYB pre-check (NBU Regulation No.65)"},
    "report_title": {"uk": "Попередній висновок KYB", "en": "Preliminary KYB conclusion"},
    "login_title": {"uk": "Вхід до демо", "en": "Demo sign-in"},
    "login_hint": {"uk": "Демо захищене паролем. Після входу браузер пам'ятає вас 1 день.",
                   "en": "The demo is password-protected. After signing in, this browser stays signed in for 1 day."},
    "password": {"uk": "Пароль", "en": "Password"},
    "login": {"uk": "Увійти", "en": "Sign in"},
    "wrong_password": {"uk": "Невірний пароль", "en": "Wrong password"},
    "logout": {"uk": "Вийти", "en": "Sign out"},
    "disclaimer": {
        "uk": "Попередній висновок агента. Рішення про встановлення ділових відносин ухвалює працівник банку.",
        "en": "Preliminary conclusion by the agent. The decision on the business relationship is made by a bank officer.",
    },
    "synthetic": {"uk": "Демо на синтетичних даних вигаданих компаній.", "en": "Demo on synthetic data of fictional companies."},
    "decision": {"uk": "Висновок", "en": "Decision"},
    "risk": {"uk": "Рівень ризику", "en": "Risk level"},
    "score": {"uk": "Бали ризику", "en": "Risk score"},
    "company": {"uk": "Юрособа", "en": "Legal entity"},
    "edrpou": {"uk": "Код ЄДРПОУ", "en": "EDRPOU code"},
    "as_of": {"uk": "Дата перевірки", "en": "Check date"},
    "check_id": {"uk": "Ідентифікатор перевірки", "en": "Check ID"},
    "rules": {"uk": "Перевірки", "en": "Checks"},
    "rule": {"uk": "Правило", "en": "Rule"},
    "status": {"uk": "Статус", "en": "Status"},
    "result": {"uk": "Результат", "en": "Result"},
    "basis": {"uk": "Основа", "en": "Basis"},
    "source": {"uk": "Джерело", "en": "Source"},
    "unverified_ref": {"uk": "пункт потребує звірки", "en": "point to be verified"},
    "documents": {"uk": "Документи до запиту в клієнта", "en": "Documents to request from the client"},
    "no_documents_stop": {"uk": "При STOP документи в клієнта не запитуються: відносини не встановлюються, а запит може "
                                "попередити клієнта (дод. 14 п. 1 — без попереднього повідомлення).",
                          "en": "On a STOP no documents are requested: relations are not established and a request could "
                                "tip the client off (Annex 14 p. 1 — without prior notice)."},
    "stop_actions": {"uk": "Що має зробити банк (STOP)", "en": "What the bank must do (STOP)"},
    "legal_ground": {"uk": "Підстава відмови", "en": "Ground of refusal"},
    "ground_by_fm": {"uk": "визначає фінмоніторинг (конкретні абзаци, пункти, частини ст. 15 Закону 361-IX — дод. 12 п. 8)",
                     "en": "set by financial monitoring (exact paragraphs, points, parts of Art. 15 of Law 361-IX — Annex 12 p. 8)"},
    "suo_deadline": {"uk": "Повідомити СУО не пізніше", "en": "Inform the SUO by"},
    "suo_note": {"uk": "Агент нічого не надсилає — це нагадування працівнику.",
                 "en": "The agent sends nothing — this is a reminder for the officer."},
    "anketa": {"uk": "Чернетка анкети (дод. 23)", "en": "Draft client questionnaire (Annex 23)"},
    "anketa_hint": {"uk": "Джерело кожного пункту: виписка, реєстр, анкета клієнта або ця перевірка. Порожні пункти "
                          "заповнює працівник; до анкети вносяться лише дані, підтверджені документами (дод. 1 п. 22).",
                    "en": "Each item shows its source: the extract, the register, the client's questionnaire or this check. "
                          "Empty items are for the officer; only data confirmed by documents goes into the questionnaire "
                          "(Annex 1 p. 22)."},
    "src_extract": {"uk": "виписка", "en": "extract"},
    "src_register": {"uk": "реєстр", "en": "register"},
    "src_questionnaire": {"uk": "анкета клієнта", "en": "client questionnaire"},
    "src_check": {"uk": "перевірка", "en": "this check"},
    "src_officer": {"uk": "заповнює працівник", "en": "for the officer"},
    "next_review": {"uk": "Наступна актуалізація даних (дод. 1 п. 13)", "en": "Next update of client data (Annex 1 p. 13)"},
    "criteria": {"uk": "Критерії ризику на дату перевірки (п. 66)", "en": "Risk criteria on the check date (p. 66)"},
    "notes": {"uk": "Що має врахувати працівник", "en": "What the officer must consider"},
    "no_documents": {"uk": "Додаткових документів не потрібно.", "en": "No additional documents required."},
    "fields": {"uk": "Витягнуті поля", "en": "Extracted fields"},
    "field": {"uk": "Поле", "en": "Field"},
    "value": {"uk": "Значення", "en": "Value"},
    "page_line": {"uk": "стор./рядок", "en": "page/line"},
    "ownership": {"uk": "Структура власності", "en": "Ownership structure"},
    "effective_share": {"uk": "Ефективна частка", "en": "Effective share"},
    "unresolved": {"uk": "Нерозкриті власники", "en": "Unresolved owners"},
    "audit": {"uk": "Журнал кроків", "en": "Audit trail"},
    "versions": {"uk": "Версії", "en": "Versions"},
    "upload": {"uk": "Завантажте PDF-виписку з ЄДР", "en": "Upload an EDR extract PDF"},
    "or_sample": {"uk": "…або оберіть синтетичний приклад", "en": "…or pick a synthetic sample"},
    "questionnaire": {"uk": "Анкета клієнта (JSON, необов'язково)", "en": "Client questionnaire (JSON, optional)"},
    "run": {"uk": "Перевірити", "en": "Run check"},
    "download_html": {"uk": "Завантажити звіт (HTML)", "en": "Download report (HTML)"},
    "download_pdf": {"uk": "Завантажити звіт (PDF)", "en": "Download report (PDF)"},
    "download_json": {"uk": "Завантажити JSON", "en": "Download JSON"},
    "extractor": {"uk": "Екстрактор", "en": "Extractor"},
    "officer_decision": {"uk": "Рішення працівника", "en": "Officer decision"},
    "officer": {"uk": "Працівник", "en": "Officer"},
    "comment": {"uk": "Коментар", "en": "Comment"},
    "save_decision": {"uk": "Зафіксувати рішення", "en": "Record decision"},
    "decision_saved": {"uk": "Рішення зафіксовано в журналі.", "en": "Decision recorded in the audit log."},
    "source_highlight": {"uk": "Джерело у виписці", "en": "Source in the extract"},
    "ungrounded": {"uk": "Відкинуто (джерело не підтверджено)", "en": "Rejected (source not confirmed)"},
}

FIELD_LABELS: dict[str, tuple[str, str]] = {
    "extract_number": ("Номер виписки", "Extract number"),
    "extract_datetime": ("Дата формування", "Extract date"),
    "full_name": ("Повне найменування", "Full name"),
    "short_name": ("Скорочене найменування", "Short name"),
    "legal_form": ("Організаційно-правова форма", "Legal form"),
    "edrpou": ("Код ЄДРПОУ", "EDRPOU"),
    "address": ("Місцезнаходження", "Address"),
    "status": ("Стан", "Status"),
    "termination_info": ("Припинення", "Termination"),
    "bankruptcy_info": ("Банкрутство/санація", "Bankruptcy"),
    "registration_date": ("Дата реєстрації", "Registration date"),
    "last_change_date": ("Дата зміни відомостей", "Last change date"),
    "last_change_note": ("Що змінено", "What changed"),
    "authority_limits": ("Обмеження повноважень", "Limits of authority"),
    "capital_uah": ("Статутний капітал, грн", "Share capital, UAH"),
    "kbv_absence_reason": ("Причина відсутності КБВ", "Reason for no UBO"),
    "ownership_structure_note": ("Структура власності", "Ownership structure"),
}

STATUS_COLORS = {"PASS": "#1f7a3a", "N/A": "#6b7280", "WARN": "#b26b00", "FAIL": "#c0392b", "STOP": "#7b1fa2"}
DECISION_COLORS = {"proceed": "#1f7a3a", "request_docs": "#b26b00", "stop_escalate": "#7b1fa2"}


def t(key: str, lang: str) -> str:
    return STRINGS[key][lang]
