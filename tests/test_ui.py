"""Smoke test of the Streamlit demo: runs a sample end to end (UI language is fixed to Ukrainian for now)."""

from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")


def test_ui_runs_sample():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert len(at.sidebar.radio) == 0  # language selector is hidden
    at.sidebar.selectbox[0].set_value("03_nonresident").run()
    at.sidebar.selectbox[1].set_value("parser").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert at.session_state["result"]["verdict"]["decision"] == "request_docs"


def test_ui_shows_shell_note():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.sidebar.selectbox[0].set_value("07_shell_indicators").run()
    at.sidebar.selectbox[1].set_value("parser").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("компанію-оболонку" in w.value for w in at.warning)
    assert at.session_state["result"]["verdict"]["risk_level"] == "high"


def test_ui_ownership_tab_compares_client_structure():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.sidebar.selectbox[0].set_value("02_complex_ownership").run()
    at.sidebar.checkbox[0].check().run()  # + sample questionnaire
    at.sidebar.selectbox[1].set_value("parser").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("САВЧУК" in str(df.value) for df in at.dataframe)
    assert len(at.session_state["result"]["ownership_check"]["discrepancies"]) == 1


def test_ui_shows_anketa_draft():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.sidebar.selectbox[0].set_value("01_clean").run()
    at.sidebar.checkbox[0].check().run()
    at.sidebar.selectbox[1].set_value("parser").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    tables = [df.value for df in at.dataframe if "№" in df.value.columns]
    assert tables and "31-1" in tables[0]["№"].tolist() and "41827369" in tables[0].to_string()


def test_ui_shows_stop_action_for_terrorist_list():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.sidebar.selectbox[0].set_value("08_terrorist_list").run()
    at.sidebar.selectbox[1].set_value("parser").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert any("заморозити активи" in e.value and "визначає фінмоніторинг" in e.value for e in at.error)
