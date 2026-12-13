"""Generate synthetic EDR extract PDFs, the mock registry and expected results.

    python -m samples.generator.generate [--base-date YYYY-MM-DD]

Layout follows the public structure of an EDR extract (numbered sections),
simplified. Every page carries a "SYNTHETIC" watermark.
"""

from __future__ import annotations

import argparse
import json
import random
import zlib
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pymupdf as fitz
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.fonts import find_font
from samples.generator.cases import CASES, QUESTIONNAIRES, REGISTRY_ONLY

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
REFERENCE = ROOT / "config" / "reference"

HEADER = [
    "ВИПИСКА",
    "з Єдиного державного реєстру юридичних осіб,",
    "фізичних осіб - підприємців та громадських формувань",
]
WATERMARK = "СИНТЕТИЧНИЙ ДОКУМЕНТ ДЛЯ ДЕМО — НЕ Є ОФІЦІЙНОЮ ВИПИСКОЮ"


def _d(base: date, days_ago: int) -> date:
    return base - timedelta(days=days_ago)


def _fmt_d(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def _money(x: float) -> str:
    whole, frac = f"{x:,.2f}".split(".")
    return whole.replace(",", " ") + "," + frac


def build_lines(case: dict, base: date) -> list[str]:
    """Return the logical lines of the extract; long lines are wrapped at render time."""
    extract_dt = datetime.combine(_d(base, case["extract_days_ago"]), time(10, 15, 2))
    reg = _d(base, case["reg_days_ago"])
    chg = _d(base, case["change_days_ago"])
    edrpou = case.get("ocr_edrpou") if case["scan"] else case["edrpou"]
    seq = zlib.crc32(case["id"].encode()) % 10_000_000
    head_name, head_role, head_days = case["head"]

    lines = [*HEADER, ""]
    lines += [
        f"Номер виписки: {1_005_000_000 + seq}",
        f"Дата та час формування: {extract_dt.strftime('%d.%m.%Y %H:%M:%S')}",
        f"Код для перевірки: {case['edrpou'][:4]}-{seq % 10000:04d}-{case['id'][:2]}SD",
        "",
        f"1. Повне найменування юридичної особи: {case['full_name']}",
        f"2. Скорочене найменування: {case['short_name']}",
        f"3. Організаційно-правова форма: {case['legal_form']}",
        f"4. Ідентифікаційний код юридичної особи: {edrpou}",
        f"5. Місцезнаходження юридичної особи: {case['address']}",
        "6. Види економічної діяльності:",
    ]
    for code, name, primary in case["kved"]:
        lines.append(f"   {code} {name}" + (" (основний)" if primary else ""))
    lines += [
        f"7. Керівник: {head_name}, {head_role}, дата призначення {_fmt_d(_d(base, head_days))}",
        "8. Особи, які можуть вчиняти дії від імені юридичної особи:",
    ]
    for name, role in case["signatories"]:
        lines.append(f"   {name} - {role}")
    lines.append(f"   Обмеження повноважень: {case['authority_limits']}")
    lines.append("9. Засновники (учасники) юридичної особи:")
    for f in case["founders"]:
        if f["kind"] == "legal":
            ident = f"код {f['code']}" if f["country"] == "UA" else f"реєстраційний номер {f['code']}"
            country = "Україна" if f["country"] == "UA" else {"CY": "Кіпр"}.get(f["country"], f["country"])
            lines.append(f"   {f['name']}, {ident}, країна резидентства: {country}, "
                         f"частка {f['share']:.2f}%, розмір внеску {_money(f['amount'])} грн")
        else:
            lines.append(f"   {f['name']}, країна громадянства: Україна, "
                         f"частка {f['share']:.2f}%, розмір внеску {_money(f['amount'])} грн")
    lines.append("10. Кінцевий бенефіціарний власник (контролер):")
    if case["kbv"]:
        for b in case["kbv"]:
            lines.append(f"   {b['name']}, країна громадянства: {b['citizenship']}, "
                         f"тип бенефіціарного володіння: {b['influence']}, відсоток частки {b['share']:.2f}%")
    else:
        lines.append(f"   Кінцевий бенефіціарний власник: {case['kbv_absent_reason']}")
        lines.append("   Причина відсутності: не зазначено")
    lines.append(f"   {case['structure_note']}")
    lines += [
        f"11. Розмір статутного капіталу: {_money(case['capital'])} грн",
        f"12. Дата і номер запису про проведення державної реєстрації: {_fmt_d(reg)}, "
        f"1 000 000 0000 0{seq % 100000:05d}",
        f"13. Дата запису про зміну відомостей: {_fmt_d(chg)}, {case['change_note']}",
        f"14. Стан юридичної особи: {case['status']}",
        f"15. Відомості про перебування юридичної особи в процесі припинення: {case['termination']}",
        f"16. Відомості про перебування у процесі провадження у справі про банкрутство, санації: {case['bankruptcy']}",
        "17. Відокремлені підрозділи: відсутні",
        f"18. Дані про взяття на облік як платника податків: {_fmt_d(reg + timedelta(days=2))}, "
        "ГУ ДПС за місцезнаходженням",
    ]
    return lines


def _wrap(text: str, font: str, size: float, width: float) -> list[str]:
    if pdfmetrics.stringWidth(text, font, size) <= width:
        return [text]
    indent = "      "  # continuation is always deeper than a list item
    lead = text[: len(text) - len(text.lstrip(" "))]
    words, out, cur = text.strip().split(" "), [], lead
    for w in words:
        trial = (cur + " " + w) if cur.strip() else cur + w
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            cur = trial
        else:
            out.append(cur)
            cur = indent + w
    out.append(cur)
    return out


def render_text_pdf(lines: list[str], out: Path) -> None:
    font_path = find_font()
    pdfmetrics.registerFont(TTFont("Body", str(font_path)))
    c = canvas.Canvas(str(out), pagesize=A4)
    c.setTitle("Synthetic EDR extract (demo)")
    w, h = A4
    margin, size, lead = 50, 9.5, 14
    y = h - margin

    def watermark():
        c.saveState()
        c.setFont("Body", 8)
        c.setFillGray(0.45)
        c.drawString(margin, 25, WATERMARK)
        c.restoreState()

    watermark()
    for i, raw in enumerate(lines):
        is_header = i < len(HEADER)
        f_size = 11 if is_header else size
        for part in _wrap(raw, "Body", f_size, w - 2 * margin):
            if y < margin + 20:
                c.showPage()
                watermark()
                y = h - margin
            c.setFont("Body", f_size)
            if is_header:
                c.drawCentredString(w / 2, y, part)
            else:
                c.drawString(margin, y, part)
            y -= lead
    c.save()


def degrade_to_scan(text_pdf: Path, out: Path, seed: int = 7) -> None:
    """Rasterise, add noise and skew, then add an invisible OCR text layer
    (as scanners do). The OCR layer is taken from the source text."""
    rnd = random.Random(seed)
    src = fitz.open(text_pdf)
    dst = fitz.open()
    for page in src:
        pix = page.get_pixmap(dpi=110, colorspace=fitz.csGRAY)
        samples = bytearray(pix.samples)
        for _ in range(len(samples) // 40):  # salt-and-pepper noise
            samples[rnd.randrange(len(samples))] = rnd.choice((0, 90, 200, 255))
        noisy = fitz.Pixmap(fitz.csGRAY, pix.width, pix.height, bytes(samples), False)
        new = dst.new_page(width=page.rect.width, height=page.rect.height)
        new.insert_image(new.rect, stream=noisy.tobytes("jpg", jpg_quality=55))
        new.insert_font(fontname="body", fontfile=str(find_font()))
        # invisible OCR layer: same words at the same positions
        for x0, y0, _x1, y1, word, *_ in page.get_text("words"):
            new.insert_text((x0, y1 - 1.5), word, fontsize=max(6.0, (y1 - y0) * 0.8),
                            fontname="body", render_mode=3)
    dst.subset_fonts()
    dst.save(out, deflate=True, garbage=4)


def registry_record(case: dict, base: date) -> dict:
    return {
        "edrpou": case["edrpou"],
        "full_name": case["full_name"],
        "status": case["status"],
        "address": case["address"],
        "head": case["head"][0],
        "registration_date": _fmt_d(_d(base, case["reg_days_ago"])),
        "founders": [{k: f.get(k) for k in ("name", "kind", "code", "country", "share")} for f in case["founders"]],
        "kbv": [b["name"] for b in case["kbv"]],
        "as_of": base.isoformat(),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-date", default=date.today().isoformat())
    args = ap.parse_args()
    base = date.fromisoformat(args.base_date)

    expected, registry = {}, {}
    for case in CASES:
        lines = build_lines(case, base)
        pdf = SAMPLES / f"{case['id']}.pdf"
        if case["scan"]:
            tmp = SAMPLES / f".{case['id']}.text.pdf"
            render_text_pdf(lines, tmp)
            degrade_to_scan(tmp, pdf)
            tmp.unlink()
        else:
            render_text_pdf(lines, pdf)
        registry[case["edrpou"]] = registry_record(case, base)
        expected[case["id"]] = {"title": case["title"], "file": pdf.name,
                                "as_of": (base + timedelta(days=0)).isoformat(), **case["expected"]}
        print(f"  {pdf.relative_to(ROOT)}")

    for ent in REGISTRY_ONLY:
        registry[ent["edrpou"]] = {**ent, "as_of": base.isoformat()}

    (REFERENCE / "edr_mock.json").write_text(json.dumps(registry, ensure_ascii=False, indent=2), "utf-8")
    (SAMPLES / "expected.json").write_text(json.dumps(expected, ensure_ascii=False, indent=2), "utf-8")
    for cid, q in QUESTIONNAIRES.items():
        q = json.loads(json.dumps(q))
        if "ownership" in q:
            q["ownership"]["received_on"] = (base - timedelta(days=q["ownership"].pop("received_days_ago"))).isoformat()
        (SAMPLES / f"{cid}.questionnaire.json").write_text(json.dumps(q, ensure_ascii=False, indent=2), "utf-8")
    print(f"base date {base}; registry {len(registry)} records")


if __name__ == "__main__":
    main()
