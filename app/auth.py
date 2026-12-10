"""Password gate for the demo UI.

The password comes from the KYB_UI_PASSWORD environment variable (or .env).
After a correct password the browser gets a signed cookie, valid for
COOKIE_TTL seconds, so the user is not asked again on reload.

The cookie never contains the password: it holds an expiry timestamp and an
HMAC of it, keyed by a hash of the password. Changing the password therefore
invalidates every cookie that was issued before.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time

PASSWORD_ENV = "KYB_UI_PASSWORD"
COOKIE_NAME = "kyb_auth"
COOKIE_TTL = 24 * 60 * 60  # 1 day


def configured_password() -> str | None:
    value = os.environ.get(PASSWORD_ENV, "").strip()
    return value or None


def check_password(candidate: str, password: str) -> bool:
    return hmac.compare_digest(candidate.encode("utf-8"), password.encode("utf-8"))


def _key(password: str) -> bytes:
    return hashlib.sha256(b"kyb-ui-cookie-v1:" + password.encode("utf-8")).digest()


def _sign(expires: int, password: str) -> str:
    return hmac.new(_key(password), str(expires).encode(), hashlib.sha256).hexdigest()


def make_token(password: str, *, now: float | None = None, ttl: int = COOKIE_TTL) -> str:
    expires = int(now if now is not None else time.time()) + ttl
    return f"{expires}.{_sign(expires, password)}"


def verify_token(token: str | None, password: str, *, now: float | None = None) -> bool:
    if not token or "." not in token:
        return False
    expires_s, sig = token.split(".", 1)
    if not expires_s.isdigit():
        return False
    expires = int(expires_s)
    if expires <= (now if now is not None else time.time()):
        return False
    return hmac.compare_digest(sig, _sign(expires, password))


def set_cookie_js(token: str, max_age: int = COOKIE_TTL) -> str:
    """JavaScript that stores the cookie on the top-level page (Streamlit components run in an iframe)."""
    return (
        "<script>(function(){var d=window.parent.document;"
        f"var c='{COOKIE_NAME}={token}; Max-Age={max_age}; Path=/; SameSite=Strict';"
        "if(window.parent.location.protocol==='https:'){c+='; Secure';}"
        "d.cookie=c;})();</script>"
    )


def clear_cookie_js() -> str:
    return set_cookie_js("", max_age=0)
