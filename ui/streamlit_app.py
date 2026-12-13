"""Streamlit demo: upload an EDR extract -> fields with sources -> checks ->
ownership graph -> preliminary decision -> report. Ukrainian / English."""

from __future__ import annotations

import base64
import json
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import pymupdf
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.audit import Store  # noqa: E402
from app.auth import COOKIE_NAME, check_password, clear_cookie_js, configured_password, make_token, set_cookie_js, verify_token
from app.extract.llm_extractor import ExtractionError  # noqa: E402
from app.extract.llm_extractor import available as llm_available
from app.extract.schema import Questionnaire  # noqa: E402
from app.ingest.pdf_text import parse_pdf  # noqa: E402
from app.pipeline import run_check  # noqa: E402
from app.report.i18n import DECISION_COLORS, FIELD_LABELS, STATUS_COLORS, t  # noqa: E402
from app.report.render import to_html, to_pdf  # noqa: E402

SAMPLES = ROOT / "samples"
EXPECTED = json.loads((SAMPLES / "expected.json").read_text("utf-8"))

st.set_page_config(page_title="KYB · NBU 65", layout="wide")

# ---------------------------------------------------------------- sidebar
# The language selector is hidden for now; translations stay in place (set lang = "en" to switch).
lang = "uk"
# Cat mascot in the sidebar header, centred (st.logo caps height at 32px, so enlarge it).
# The sign-out button is the last item of the sidebar.
st.logo(str(ROOT / "ui" / "assets" / "cat.png"), size="large")
st.markdown("""<style>
[data-testid='stSidebarLogo'], [data-testid='stHeaderLogo'] {height: 3.6rem; max-width: none;}
[data-testid='stSidebarHeader'] {height: auto; padding-top: 1.25rem;}
[data-testid='stHeaderLogo'] {margin-top: 1rem;}
[data-testid='stSidebarHeader'] > div:first-child {flex: 1; display: flex; justify-content: center; padding-left: 2rem;}
[data-testid='stLayoutWrapper']:has(> .st-key-logout_box) {margin-top: 1.5rem; padding-top: 1rem;
    border-top: 1px solid rgba(128, 128, 128, .2);}
</style>""", unsafe_allow_html=True)
T = lambda k: t(k, lang)  # noqa: E731

# ---------------------------------------------------------------- password gate
_password = configured_password()
if _password:
    # st.context.cookies is fixed for the browser session, so after sign-out ignore it until a new sign-in
    _cookie = st.context.cookies.get(COOKIE_NAME)
    if not st.session_state.get("authed") and not st.session_state.get("signed_out") and verify_token(_cookie, _password):
        st.session_state["authed"] = True
    _cookie_js = st.session_state.pop("cookie_js", None)
    if _cookie_js:  # runs once, right after sign-in or sign-out
        components.html(_cookie_js, height=0)
    if not st.session_state.get("authed"):
        # On the sign-in screen the cat sits centred above the form instead of the header corner
        _cat_b64 = base64.b64encode((ROOT / "ui" / "assets" / "cat.png").read_bytes()).decode()
        st.markdown("<style>[data-testid='stHeaderLogo'] {display: none;}</style>"
                    f"<div style='text-align:center'><img src='data:image/png;base64,{_cat_b64}' width='110' alt=''></div>",
                    unsafe_allow_html=True)
        st.markdown(f"## {T('login_title')}")
        st.caption(T("login_hint"))
        with st.form("login"):
            pw = st.text_input(T("password"), type="password")
            if st.form_submit_button(T("login"), type="primary"):
                if check_password(pw, _password):
                    st.session_state.update(authed=True, signed_out=False)
                    st.session_state["cookie_js"] = set_cookie_js(make_token(_password))
                    st.rerun()
                time.sleep(1)  # slows down guessing
                st.error(T("wrong_password"))
        st.stop()

st.sidebar.markdown(f"### {T('app_title')}")
st.sidebar.caption(T("synthetic"))

uploaded = st.sidebar.file_uploader(T("upload"), type=["pdf"])
sample_ids = list(EXPECTED)
sample = st.sidebar.selectbox(T("or_sample"), sample_ids,
                              format_func=lambda c: f"{c[:2]} · {EXPECTED[c]['title']}")
q_file = st.sidebar.file_uploader(T("questionnaire"), type=["json"])
use_sample_q = False
if not uploaded and (SAMPLES / f"{sample}.questionnaire.json").exists():
    use_sample_q = st.sidebar.checkbox("+ анкета з прикладу" if lang == "uk" else "+ sample questionnaire", value=False)
as_of = st.sidebar.date_input(T("as_of"), value=date.today())
modes = ["auto", "parser", "llm"]
mode = st.sidebar.selectbox(T("extractor"), modes,
                            help=("auto: Claude, якщо задано ANTHROPIC_API_KEY, інакше детермінований парсер"
                                  if lang == "uk" else "auto: Claude if ANTHROPIC_API_KEY is set, else the deterministic parser"))
if mode == "llm" and not llm_available():
    st.sidebar.warning("ANTHROPIC_API_KEY не задано" if lang == "uk" else "ANTHROPIC_API_KEY is not set")
run = st.sidebar.button(T("run"), type="primary", use_container_width=True)
if _password:
    with st.sidebar.container(key="logout_box"):
        if st.button(T("logout"), use_container_width=True):
            for k in list(st.session_state):
                del st.session_state[k]
            st.session_state.update(signed_out=True, cookie_js=clear_cookie_js())
            st.rerun()

# ---------------------------------------------------------------- run
if run:
    with tempfile.TemporaryDirectory() as td:
        if uploaded:
            pdf_bytes, name = uploaded.getvalue(), uploaded.name
        else:
            pdf_bytes, name = (SAMPLES / EXPECTED[sample]["file"]).read_bytes(), EXPECTED[sample]["file"]
        q = None
        if q_file:
            q = Questionnaire.model_validate(json.loads(q_file.getvalue()))
        elif use_sample_q:
            q = Questionnaire.model_validate_json((SAMPLES / f"{sample}.questionnaire.json").read_text("utf-8"))
        path = Path(td) / "input.pdf"
        path.write_bytes(pdf_bytes)
        try:
            with st.spinner("…"):
                result = run_check(path, as_of=as_of, questionnaire=q, extractor=mode, file_name=name)
        except ExtractionError as e:
            st.error(str(e))
            st.stop()
        Store().save(result)
        st.session_state["result"] = result.model_dump(mode="json")
        st.session_state["pdf"] = pdf_bytes

r = st.session_state.get("result")
if not r:
    st.title(T("app_title"))
    st.info(T("disclaimer"))
    st.markdown(
        "**1.** PDF → **2.** поля з джерелом → **3.** R01–R18 → **4.** граф власності → **5.** висновок і документи → **6.** звіт"
        if lang == "uk" else
        "**1.** PDF → **2.** fields with sources → **3.** R01–R18 → **4.** ownership graph → **5.** decision and documents → **6.** report")
    st.stop()

pdf_bytes: bytes = st.session_state["pdf"]


@st.cache_data(show_spinner=False)
def _parsed(b: bytes):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b)
        f.flush()
        return parse_pdf(f.name)


def page_image(evidence_list: list[dict]) -> bytes | None:
    """Render the page of the first evidence item with all its lines highlighted."""
    if not evidence_list:
        return None
    doc = _parsed(pdf_bytes)
    page_no = evidence_list[0]["page"]
    pdf = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    page = pdf[page_no - 1]
    for e in evidence_list:
        if e["page"] != page_no:
            continue
        ll = doc.find(e["text"])
        if ll:
            for x0, top, x1, bottom in ll.bboxes:
                annot = page.add_highlight_annot(pymupdf.Rect(x0 - 1, top - 1, x1 + 1, bottom + 1))
                annot.set_colors(stroke=(1, 0.85, 0.2))
                annot.update()
    return page.get_pixmap(dpi=110).tobytes("png")


def badge(status: str) -> str:
    return (f"<span style='background:{STATUS_COLORS[status]};color:#fff;border-radius:4px;"
            f"padding:1px 8px;font-weight:600;font-size:0.85em'>{status}</span>")


# ---------------------------------------------------------------- header
v, p = r["verdict"], r["profile"]
st.caption(T("disclaimer"))
st.markdown(f"## {p['full_name']['value'] or '—'}")
st.caption(f"{T('edrpou')}: {p['edrpou']['value'] or '—'} · {T('as_of')}: {r['as_of']} · "
           f"{T('check_id')}: {r['id']} · {T('extractor')}: {r['versions']['extractor']}")
c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
c1.markdown(f"<div style='border:2px solid {DECISION_COLORS[v['decision']]};border-radius:8px;padding:8px 14px'>"
            f"<div style='font-size:0.8em;color:#666'>{T('decision')}</div>"
            f"<div style='font-size:1.3em;font-weight:700;color:{DECISION_COLORS[v['decision']]}'>"
            f"{v['decision_label'][lang]}</div></div>", unsafe_allow_html=True)
c2.metric(T("risk"), v["risk_label"][lang])
c3.metric(T("score"), v["score"])
c4.metric("WARN / FAIL / STOP", f"{v['counts']['WARN']} / {v['counts']['FAIL']} / {v['counts']['STOP']}")
if v.get("next_review"):
    st.caption(f"{T('next_review')}: {v['next_review']}")

d1, d2, d3, _ = st.columns([1, 1, 1, 2])
d1.download_button(T("download_pdf"), to_pdf(r, lang), f"kyb-{r['id']}-{lang}.pdf", "application/pdf")
d2.download_button(T("download_html"), to_html(r, lang), f"kyb-{r['id']}-{lang}.html", "text/html")
d3.download_button(T("download_json"), json.dumps(r, ensure_ascii=False, indent=2), f"kyb-{r['id']}.json",
                   "application/json")

tabs = st.tabs([T("decision"), T("rules"), T("fields"), T("ownership"), T("anketa"), T("audit"), T("officer_decision")])

# ---------------------------------------------------------------- decision
with tabs[0]:
    for a in v.get("stop_actions", []):
        dl = f"  \n**{T('suo_deadline')}: {a['deadline']}** — {T('suo_note')}" if a.get("deadline") else ""
        st.error(f"**{a['title'][lang]}**{' — ' + a['subject'] if a.get('subject') else ''}  \n{a['action'][lang]}  \n"
                 f"{T('legal_ground')}: {a.get('law_ref') or T('ground_by_fm')} · {a['basis']}{dl}")
    for n in v.get("notes", []):
        st.warning(n[lang])
    st.markdown(f"#### {T('documents')}")
    if v["documents"]:
        for d in v["documents"]:
            st.markdown(f"- {d[lang]}")
    elif v["decision"] == "stop_escalate":
        st.info(T("no_documents_stop"))
    else:
        st.success(T("no_documents"))
    if v.get("criteria"):
        st.markdown(f"#### {T('criteria')} · {r['as_of']}")
        for c in v["criteria"]:
            st.markdown(f"- `{c['rule']}` {c['text'][lang]}")
    flagged = [x for x in r["rules"] if x["status"] in ("WARN", "FAIL", "STOP")]
    if flagged:
        st.markdown("#### " + ("Що знайшов агент" if lang == "uk" else "What the agent found"))
        for x in flagged:
            st.markdown(f"{badge(x['status'])} **{x['id']} · {x['title'][lang]}** — {x['message'][lang]}",
                        unsafe_allow_html=True)

# ---------------------------------------------------------------- rules
with tabs[1]:
    for x in r["rules"]:
        ref = x["basis"][lang] + ("" if x["basis_verified"] else f" · _{T('unverified_ref')}_")
        with st.expander(f"{x['id']} · {x['status']} · {x['title'][lang]}", expanded=x["status"] in ("FAIL", "STOP")):
            st.markdown(f"{badge(x['status'])} {x['message'][lang]}", unsafe_allow_html=True)
            st.caption(f"{T('basis')}: {ref}")
            if x["evidence"]:
                for e in x["evidence"]:
                    st.caption(f"↳ {T('page_line')} {e['page']}/{e['line']}: «{e['text']}»")
                if st.toggle(T("source_highlight"), key=f"hl-{x['id']}"):
                    img = page_image(x["evidence"])
                    if img:
                        st.image(img)

# ---------------------------------------------------------------- fields
with tabs[2]:
    idx = 0 if lang == "uk" else 1
    rows = []
    for key, labels in FIELD_LABELS.items():
        f = p[key]
        ev = f["evidence"]
        rows.append({T("field"): labels[idx], T("value"): "" if f["value"] is None else str(f["value"]),
                     T("page_line"): f"{ev['page']}/{ev['line']}" if ev else "—"})
    if p["head"]:
        rows.append({T("field"): "Керівник" if lang == "uk" else "Director",
                     T("value"): f"{p['head']['name']}, {p['head']['role']}",
                     T("page_line"): f"{p['head']['evidence']['page']}/{p['head']['evidence']['line']}"})
    for b in p["beneficiaries"]:
        rows.append({T("field"): "КБВ" if lang == "uk" else "UBO",
                     T("value"): f"{b['name']} · {b['citizenship']} · {b['influence']} · {b['share_pct']}%",
                     T("page_line"): f"{b['evidence']['page']}/{b['evidence']['line']}"})
    for f in p["founders"]:
        rows.append({T("field"): "Засновник" if lang == "uk" else "Founder",
                     T("value"): f"{f['name']} · {f['kind']} · {f['country']} · {f['share_pct']}%",
                     T("page_line"): f"{f['evidence']['page']}/{f['evidence']['line']}"})
    for k in p["kved"]:
        rows.append({T("field"): "КВЕД" if lang == "uk" else "KVED",
                     T("value"): f"{k['code']} {k['name']}{' *' if k['primary'] else ''}",
                     T("page_line"): f"{k['evidence']['page']}/{k['evidence']['line']}"})
    left, right = st.columns([3, 2])
    left.dataframe(rows, use_container_width=True, hide_index=True, height=600)
    all_ev = [p[k]["evidence"] for k in FIELD_LABELS if p[k]["evidence"]]
    all_ev += [x["evidence"] for x in p["beneficiaries"] + p["founders"] + p["kved"]]
    if p["head"]:
        all_ev.append(p["head"]["evidence"])
    img = page_image(all_ev)
    if img:
        right.image(img, caption=T("source_highlight"))
    if r["grounding"]["ungrounded"]:
        st.warning(f"{T('ungrounded')}: " + "; ".join(r["grounding"]["ungrounded"]))

# ---------------------------------------------------------------- ownership
with tabs[3]:
    target = p["short_name"]["value"] or p["full_name"]["value"] or "TARGET"
    declared = {b["name"] for b in p["beneficiaries"]}
    cmp = r.get("ownership_check")
    flagged_names = {d["subject"] for d in cmp["discrepancies"]} if cmp else set()

    def q(x: str) -> str:
        return x.replace("\\", "\\\\").replace('"', '\\"')

    def ownership_dot(own: dict, ubo: set[str]) -> str:
        lines = ['digraph G { rankdir=BT; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11];',
                 f'"{q(target)}" [fillcolor="#dbe7ff"];']
        persons = {o["name"]: o["effective_pct"] for o in own["owners"]}
        for e in own["edges"]:
            for n in (e["src"], e["dst"]):
                if n in persons:
                    color = "#d6f5de" if n in ubo else "#ffe2b3"
                    border = ', color="#c62828", penwidth=2' if n in flagged_names else ""
                    lines.append(f'"{q(n)}" [fillcolor="{color}"{border}, label="{q(n)}\\n{persons[n]:.2f}%"];')
            lines.append(f'"{q(e["src"])}" -> "{q(e["dst"])}" [label="{e["pct"]:.0f}%"];')
        for u in own["unresolved"]:
            lines.append(f'"{q(u["name"])}" [fillcolor="#f8c9c4", label="{q(u["name"])}\\n({u.get("country") or "?"}) ?"];')
        lines.append("}")
        return "\n".join(lines)

    legend = ("🟩 КБВ зазначений · 🟧 не зазначений як КБВ · 🟥 нерозкритий власник · червона рамка — розбіжність"
              if lang == "uk" else "🟩 UBO declared · 🟧 not declared as UBO · 🟥 unresolved owner · red border — discrepancy")
    if r.get("client_ownership"):
        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**" + ("За ЄДР" if lang == "uk" else "Per the register") + "**")
            st.graphviz_chart(ownership_dot(r["ownership"], declared))
        with g2:
            st.markdown("**" + ("За даними клієнта" if lang == "uk" else "As submitted by the client") + "**")
            st.graphviz_chart(ownership_dot(r["client_ownership"], set(cmp.get("client_kbv", []))))
        st.caption(legend)
        when = cmp["detected_on"]
        due = f" · {'строк звірки' if lang == 'uk' else 'due'}: {cmp['deadline']}" if cmp.get("deadline") else ""
        if cmp["discrepancies"]:
            st.markdown(f"#### {'Розбіжності з ЄДР' if lang == 'uk' else 'Discrepancies with the register'}")
            st.caption(f"{'виявлено' if lang == 'uk' else 'found'}: {when}{due} · дод. 4 п. 2-1")
            st.dataframe([{("Суб'єкт" if lang == "uk" else "Subject"): d["subject"],
                           ("Розбіжність" if lang == "uk" else "Discrepancy"): d[lang]} for d in cmp["discrepancies"]],
                         use_container_width=True, hide_index=True)
        else:
            st.success(("Структура від клієнта збігається з ЄДР" if lang == "uk"
                        else "The client's structure matches the register") + f" ({when}{due})")
        if cmp["disclosed_beyond_registry"]:
            st.info(("Клієнт розкрив власників, яких немає в ЄДР — потрібна верифікація: " if lang == "uk"
                     else "The client disclosed owners not in the register — verification required: ")
                    + ", ".join(cmp["disclosed_beyond_registry"]))
    else:
        st.graphviz_chart(ownership_dot(r["ownership"], declared))
        st.caption(legend)
        st.info("Структуру власності від клієнта не подано (блок `ownership` в анкеті) — звірку з ЄДР не проведено."
                if lang == "uk" else "No ownership structure from the client (`ownership` in the questionnaire) — "
                "no check against the register.")

# ---------------------------------------------------------------- draft questionnaire (Annex 23)
with tabs[4]:
    st.caption(T("anketa_hint"))
    st.dataframe([{"№": a["no"], T("field"): a["label"][lang], T("value"): a["value"] or "—",
                   ("Джерело" if lang == "uk" else "Source"): T("src_" + a["source"])
                   + (f" {a['evidence']['page']}/{a['evidence']['line']}" if a.get("evidence") else "")}
                  for a in r.get("anketa", [])], use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- audit
with tabs[5]:
    st.dataframe(r["audit"], use_container_width=True, hide_index=True)
    st.json(r["versions"], expanded=False)

# ---------------------------------------------------------------- officer decision
with tabs[6]:
    st.caption(T("disclaimer"))
    with st.form("decision"):
        officer = st.text_input(T("officer"))
        options = ["approve", "request_docs", "escalate", "unacceptable_risk", "reject"]
        dec = st.selectbox(T("officer_decision"), options)
        comment = st.text_area(T("comment"))
        if st.form_submit_button(T("save_decision")) and officer:
            Store().record_decision(r["id"], officer, dec, comment)
            st.success(T("decision_saved"))
