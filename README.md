# KYB-агент: попередня перевірка юрособи за Положенням НБУ №65

> ### 🐱 [DEMO](https://kyb-agent-nbu65-production.up.railway.app/)
>
>
> **Demo · synthetic data only.**

## Проблема

Коли юрособа відкриває рахунок, працівник банку вручну читає виписку з ЄДР, переносить дані в анкету, шукає кінцевого бенефіціара в ланцюгу власників, перевіряє санкційні списки й вирішує, які документи запросити. Це довго, і помилку легко пропустити: непрямий власник із часткою 25%, кіпрський засновник без розкритого КБВ, керівник із санкційного списку в іншій транслітерації.

## Що робить агент

Агент перетворює PDF-виписку на структурований профіль, проганяє 18 перевірок і видає **попередній висновок** (із Claude — 15–26 с і близько $0.06 на виписку):

| Висновок | Коли |
|---|---|
| 🟢 **Можна продовжувати** | усі перевірки пройдено |
| 🟠 **Потрібні документи / пояснення** | є WARN або FAIL; агент складає перелік документів для клієнта |
| 🟣 **Стоп — ескалація до фінмоніторингу** | є STOP: санкції, припинення юрособи, зв'язок із державою-агресором |

**Рішення ухвалює людина.** Агент готує доказову базу: кожен факт має сторінку й рядок виписки, кожна перевірка — посилання на вимогу.

## Що видно в демо (5 хвилин)

1. Завантажити PDF або обрати один із 7 синтетичних прикладів.
2. Побачити витягнуті поля, а поруч — сторінку виписки з підсвіченим джерелом.
3. Таблиця перевірок R01–R18: PASS / WARN / FAIL / STOP, пояснення, основа. Перелік критеріїв ризику за дод. 19 на дату перевірки (п. 66).
4. Граф власності з непрямими частками; незазначені КБВ підсвічено. Якщо в анкеті є структура власності від клієнта (блок `ownership`, приклади `samples/0[1-3]_*.questionnaire.json`), поруч — граф за даними клієнта і таблиця розбіжностей з ЄДР з датою виявлення (дод. 4 п. 2-1).
5. Висновок, рівень ризику, дата наступної актуалізації, перелік документів до запиту. Чернетка анкети за дод. 23 (35 пунктів із джерелом кожного) — окрема вкладка і розділ звіту.
6. Завантажити звіт (PDF / HTML / JSON); зафіксувати рішення працівника. Інтерфейс поки лише українською, англійські звіти доступні через API (`?lang=en`).

| # | Кейс | Результат агента |
|---|---|---|
| 1 | «Чиста» ТОВ | 🟢 низький ризик |
| 2 | ТОВ ← ТОВ ← 3 фізособи (40/35/25%), у виписці лише 2 КБВ | 🟠 агент знаходить третього КБВ (25%) |
| 3 | Засновник — кіпрська компанія, КБВ не встановлено | 🟠 високий ризик, запит структури власності |
| 4 | Керівник у тестовому санкційному списку латиницею | 🟣 STOP |
| 5 | Юрособа в стані припинення | 🟣 STOP |
| 6 | Скан із помилкою OCR у коді ЄДРПОУ | 🟠 контрольна сума ловить помилку, ручна перевірка |
| 7 | КБВ-керівник, «масова» особа, обмежені статутом повноваження | 🟠 3 критерії оболонки → ризик щонайменше високий, документи за дод. 1 п. 6 |

## Запуск

Docker:

```bash
cp .env.example .env
docker compose up --build
```

UI — http://localhost:8501, API — http://localhost:8000/docs.

Локально (Python 3.12+):

```bash
make install
make ui
```

Без `ANTHROPIC_API_KEY` агент працює з детермінованим парсером (повністю офлайн). З ключем (`KYB_EXTRACTOR=auto` або `llm`) поля витягує Claude.

**Пароль на демо.** Якщо задати `KYB_UI_PASSWORD` у `.env` (або у змінних середовища хостингу), інтерфейс спершу просить пароль. Після входу браузер отримує підписану куку на 1 день: у ній лише термін дії та HMAC, сам пароль не зберігається. Зміна пароля скасовує всі видані куки. Без `KYB_UI_PASSWORD` демо відкрите — так можна лише локально.

```bash
make test
```

Дати у прикладах відраховуються від дати генерації (2026-12-09). Щоб демо через місяць не показувало «застарілу виписку» (R01), перегенеруйте приклади на сьогодні: `make samples-today`.

## Як це влаштовано

```
PDF ─► 1 ingest ─► 2 quality ─► 3 extract ─► 4 ground ─► 5 enrich ─► 6 ownership ─► 7 rules ─► 8 scoring ─► 9 report
        текст+      скан/OCR     Claude або    цитата є в    ЄДР (мок),    непрямі       R01–R18    ризик,       JSON/HTML/PDF
        координати               парсер        документі?    санкції, PEP  частки                    документи    + журнал аудиту
```

- **LLM витягує, правила вирішують.** Claude лише копіює значення з цитатою; статуси ставить детермінований код.
- **Кожен факт має джерело.** Якщо цитати немає в документі або значення не входить у цитату, поле вважається відсутнім.
- **PDF — недовірений вхід.** Модель не має інструментів, вихід обмежено JSON-схемою.
- **Комплаєнс змінює пороги без розробника:** `config/rules.yaml`, довідники в `config/reference/`.
- **Відтворюваність:** кожен висновок зберігає версії правил, моделі, промпту, довідників і хеш вхідного файлу.

Деталі: [docs/MEMO.md](docs/MEMO.md) (архітектурні рішення і що змінити для продакшну), [docs/adr/](docs/adr/), [docs/rules-traceability.md](docs/rules-traceability.md).

## Структура

```
app/            pipeline.py, api.py, ingest/, extract/, validate/, enrich/, ownership/, rules/ (R01–R18), scoring.py, report/, audit.py
config/         rules.yaml (пороги, ваги, основа), reference/ (країни, КВЕД, тестові санкційні/PEP-списки, мок ЄДР)
ui/             streamlit_app.py
samples/        7 синтетичних PDF, expected.json, генератор
tests/          unit по правилах, e2e по 6 кейсах, тест LLM-шляху з фейковим клієнтом, eval екстракції
docs/           MEMO.md / MEMO.pdf, adr/, rules-traceability.md
```

## Обмеження

- Усі компанії, люди, коди й списки вигадані. На кожній сторінці виписки є позначка «синтетичний документ».
- Посилання на пункти Положення №65 відповідають редакції від 10.10.2026, але ще не підписані фінмоніторингом: у звіті вони позначені «пункт потребує звірки» (`verified: false` у `rules.yaml`).
- ЄДР, санкційні й PEP-списки — локальні моки. Детермінований парсер знає лише формат синтетичних виписок; для реальних виписок потрібен LLM-екстрактор.
- Поза межами демо: верифікація фізосіб, моніторинг операцій, повідомлення до Держфінмоніторингу, інтеграція з АБС.

---

## English summary

A demo agent that turns a Ukrainian business-register (EDR) extract PDF into a structured company profile, runs 18 checks derived from NBU Regulation No.65 of 19.05.2020 and Law 361-IX, and returns a **preliminary** decision: *proceed*, *documents required* or *stop & escalate*. A bank officer makes the final call.

**Live demo:** https://kyb-agent-nbu65-production.up.railway.app/ (password-protected, access on request; Ukrainian UI, synthetic data only).

- **The LLM extracts, rules decide.** Claude copies values with verbatim quotes under a strict JSON schema and has no tools; deterministic Python rules set PASS/WARN/FAIL/STOP.
- **Every fact is grounded** to a page and line; ungrounded values are discarded.
- **Ownership graph** computes indirect shares to find UBOs at ≥25%.
- **Sanctions/PEP screening** with Ukrainian→Latin transliteration (CMU Resolution No.55) and fuzzy matching.
- **Bilingual** UI and reports (Ukrainian / English); JSON, HTML and PDF output; audit trail with versions of rules, model, prompt and reference data.

Run: `cp .env.example .env && docker compose up --build`, then open http://localhost:8501. Without an API key the agent runs fully offline with a deterministic parser. Set `KYB_UI_PASSWORD` to protect the demo with a password; a signed cookie keeps the browser signed in for 1 day.
