"""Password gate: signed cookie token and the Streamlit sign-in screen."""

from pathlib import Path

import pytest

from app.auth import check_password, make_token, set_cookie_js, verify_token

PW = "test-password-123"


def test_token_roundtrip():
    tok = make_token(PW, now=1_000)
    assert verify_token(tok, PW, now=1_000 + 60)
    assert PW not in tok


def test_token_expires_after_one_day():
    tok = make_token(PW, now=1_000)
    assert verify_token(tok, PW, now=1_000 + 24 * 3600 - 1)
    assert not verify_token(tok, PW, now=1_000 + 24 * 3600)


@pytest.mark.parametrize("tok", [None, "", "garbage", "abc.def", "99999999999.deadbeef"])
def test_bad_tokens_rejected(tok):
    assert not verify_token(tok, PW, now=1_000)


def test_tampered_or_other_password_rejected():
    exp, sig = make_token(PW, now=1_000).split(".")
    assert not verify_token(f"{int(exp) + 3600}.{sig}", PW, now=1_000)
    assert not verify_token(make_token("other", now=1_000), PW, now=1_000)


def test_check_password():
    assert check_password(PW, PW)
    assert not check_password("wrong", PW)
    assert not check_password("", PW)


def test_cookie_js_attributes():
    js = set_cookie_js("1.abc")
    assert "kyb_auth=1.abc" in js and "Max-Age=86400" in js and "SameSite=Strict" in js


st_testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")


def test_ui_locked_without_password(monkeypatch):
    monkeypatch.setenv("KYB_UI_PASSWORD", PW)
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    assert len(at.text_input) == 1 and len(at.sidebar.selectbox) == 0  # only the sign-in form

    at.text_input[0].input("wrong")
    at.button[0].click().run()
    assert any(e.value for e in at.error)
    assert len(at.sidebar.selectbox) == 0

    at.text_input[0].input(PW)
    at.button[0].click().run()
    assert not at.exception
    assert at.session_state["authed"] is True
    assert len(at.sidebar.selectbox) >= 2  # the demo is unlocked


def test_ui_open_when_no_password_set():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    assert len(at.sidebar.selectbox) >= 2
