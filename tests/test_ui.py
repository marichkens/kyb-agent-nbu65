"""Smoke test of the Streamlit demo: runs a sample end to end in both languages."""

from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")


@pytest.mark.parametrize("lang", ["uk", "en"])
def test_ui_runs_sample(lang):
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.sidebar.radio[0].set_value(lang).run()
    at.sidebar.selectbox[0].set_value("03_nonresident").run()
    at.sidebar.selectbox[1].set_value("parser").run()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert at.session_state["result"]["verdict"]["decision"] == "request_docs"
