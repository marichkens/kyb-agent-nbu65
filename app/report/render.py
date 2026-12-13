"""Render a CheckResult as JSON, HTML or PDF, in Ukrainian or English."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, select_autoescape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.fonts import register_reportlab_family
from app.report.i18n import DECISION_COLORS, FIELD_LABELS, STATUS_COLORS, t

_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   autoescape=select_autoescape(["html", "j2"]))


def _data(result) -> dict:
    return result if isinstance(result, dict) else result.model_dump(mode="json")


def to_html(result, lang: str = "uk") -> str:
    r = _data(result)
    idx = 0 if lang == "uk" else 1
    return _env.get_template("report.html.j2").render(
        r=r, lang=lang, t=lambda k: t(k, lang), colors=STATUS_COLORS,
        dcolor=DECISION_COLORS[r["verdict"]["decision"]],
        fields=[(k, v[idx]) for k, v in FIELD_LABELS.items()])


# ------------------------------------------------------------------ PDF

def _fonts() -> tuple[str, str]:
    return register_reportlab_family("Body"), "Body"


def to_pdf(result, lang: str = "uk") -> bytes:
    r = _data(result)
    body, _ = _fonts()
    st = {
        "h1": ParagraphStyle("h1", fontName=body, fontSize=16, leading=20, spaceAfter=4),
        "h2": ParagraphStyle("h2", fontName=body, fontSize=12, leading=15, spaceBefore=10, spaceAfter=4,
                             textColor=colors.HexColor("#1d2330")),
        "p": ParagraphStyle("p", fontName=body, fontSize=9, leading=12, alignment=TA_LEFT),
        "small": ParagraphStyle("s", fontName=body, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#5b6474")),
    }
    P = lambda txt, s="p": Paragraph(txt, st[s])  # noqa: E731
    buf = BytesIO()
    docu = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                             topMargin=14 * mm, bottomMargin=14 * mm, title=t("report_title", lang))
    v = r["verdict"]
    story = [
        P(escape(t("synthetic", lang) + " " + t("disclaimer", lang)), "small"),
        P(escape(t("report_title", lang)), "h1"),
        P(escape(r["profile"]["full_name"]["value"] or "—")),
        P(escape(f'{t("edrpou", lang)}: {r["profile"]["edrpou"]["value"] or "—"} · {t("as_of", lang)}: {r["as_of"]} · '
                 f'{t("check_id", lang)}: {r["id"]}'), "small"),
        Spacer(1, 6),
        P(f'<font color="{DECISION_COLORS[v["decision"]]}"><b>{escape(t("decision", lang))}: '
          f'{escape(v["decision_label"][lang])}</b></font> · {escape(t("risk", lang))}: {escape(v["risk_label"][lang])} · '
          f'{escape(t("score", lang))}: {v["score"]}'
          + (f' · {escape(t("next_review", lang))}: {v["next_review"]}' if v.get("next_review") else "")),
    ]
    if v.get("stop_actions"):
        story.append(P(escape(t("stop_actions", lang)), "h2"))
        for a in v["stop_actions"]:
            dl = f' · {t("suo_deadline", lang)}: {a["deadline"]}' if a.get("deadline") else ""
            story.append(P(f'• <b>{escape(a["title"][lang])}</b>{" — " + escape(a["subject"]) if a.get("subject") else ""}: '
                           f'{escape(a["action"][lang])}'))
            story.append(P(escape(f'{t("legal_ground", lang)}: {a.get("law_ref") or t("ground_by_fm", lang)} · '
                                  f'{a["basis"]}{dl}'), "small"))
        story.append(P(escape(t("suo_note", lang)), "small"))
    if v.get("notes"):
        story.append(P(escape(t("notes", lang)), "h2"))
        story += [P("• " + escape(n[lang])) for n in v["notes"]]
    if v.get("criteria"):
        story.append(P(escape(f'{t("criteria", lang)} · {r["as_of"]}'), "h2"))
        story += [P(f'• <font color="#5b6474">{escape(c["rule"])}</font> {escape(c["text"][lang])}') for c in v["criteria"]]
    story.append(P(escape(t("documents", lang)), "h2"))
    if v["documents"]:
        story += [P("• " + escape(d[lang])) for d in v["documents"]]
    else:
        story.append(P(escape(t("no_documents_stop" if v["decision"] == "stop_escalate" else "no_documents", lang))))

    story.append(P(escape(t("rules", lang)), "h2"))
    rows = [[P("ID"), P(escape(t("rule", lang))), P(escape(t("status", lang))), P(escape(t("result", lang))),
             P(escape(t("basis", lang)))]]
    for x in r["rules"]:
        msg = escape(x["message"][lang])
        for e in x["evidence"][:2]:
            msg += f'<br/><font size="7" color="#5b6474">↳ {e["page"]}/{e["line"]}: «{escape(e["text"][:110])}»</font>'
        basis = escape(x["basis"][lang]) + ("" if x["basis_verified"] else
                                            f'<br/><font size="7" color="#b26b00">({escape(t("unverified_ref", lang))})</font>')
        rows.append([P(x["id"]), P(escape(x["title"][lang])),
                     P(f'<font color="{STATUS_COLORS[x["status"]]}"><b>{x["status"]}</b></font>'), P(msg), P(basis)])
    tbl = Table(rows, colWidths=[11 * mm, 36 * mm, 17 * mm, 81 * mm, 35 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#e3e6ec")),
                             ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3f4f7"))]))
    story.append(tbl)

    story.append(P(escape(t("ownership", lang)), "h2"))
    for o in r["ownership"]["owners"]:
        story.append(P(escape(f'{o["name"]} — {o["effective_pct"]:.2f}%  ({" ; ".join(" → ".join(p) for p in o["paths"])})')))
    for u in r["ownership"]["unresolved"]:
        story.append(P(escape(f'{u["name"]} ({u.get("country") or "?"}) — {t("unresolved", lang)}: {u["reason"]}')))

    if r.get("anketa"):
        story.append(P(escape(t("anketa", lang)), "h2"))
        story.append(P(escape(t("anketa_hint", lang)), "small"))
        arows = [[P("№"), P(escape(t("field", lang))), P(escape(t("value", lang))), P("")]]
        for a in r["anketa"]:
            src = t("src_" + a["source"], lang) + (f' {a["evidence"]["page"]}/{a["evidence"]["line"]}' if a.get("evidence") else "")
            arows.append([P(escape(a["no"])), P(escape(a["label"][lang])), P(escape(a["value"] or "—")),
                          P(f'<font size="7" color="#5b6474">{escape(src)}</font>')])
        atbl = Table(arows, colWidths=[11 * mm, 55 * mm, 88 * mm, 26 * mm], repeatRows=1)
        atbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#e3e6ec")),
                                  ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3f4f7"))]))
        story.append(atbl)

    story.append(P(escape(t("audit", lang)), "h2"))
    for s in r["audit"]:
        story.append(P(escape(f'{s["step"]}. {s["name"]} ({s["duration_ms"]} ms): {s["summary"]}'), "small"))
    ver = r["versions"]
    story.append(P(escape(t("versions", lang)), "h2"))
    story.append(P(escape(f'app {ver["app"]} · ruleset {ver["ruleset"]} · extractor {ver["extractor"]}'
                          f'{" (" + ver["model"] + ")" if ver.get("model") else ""} · registry {ver["registry"]} · '
                          f'sanctions {ver["sanctions_list"]} · PEP {ver["pep_list"]} · input sha256 {r["input"]["sha256"][:16]}…'),
                   "small"))
    docu.build(story)
    return buf.getvalue()
