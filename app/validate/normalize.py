"""Normalisation of raw strings into typed values."""

from __future__ import annotations

import re
from datetime import date, datetime

from app.extract.schema import LegalStatus

COUNTRY_ISO = {
    "україна": "UA", "ukraine": "UA",
    "кіпр": "CY", "республіка кіпр": "CY", "cyprus": "CY",
    "польща": "PL", "poland": "PL",
    "естонія": "EE", "латвія": "LV", "литва": "LT",
    "німеччина": "DE", "австрія": "AT", "нідерланди": "NL",
    "велика британія": "GB", "сполучене королівство": "GB", "united kingdom": "GB",
    "сша": "US", "сполучені штати америки": "US",
    "оае": "AE", "об'єднані арабські емірати": "AE",
    "британські віргінські острови": "VG", "белізе": "BZ", "панама": "PA", "сейшельські острови": "SC",
    "російська федерація": "RU", "росія": "RU", "рф": "RU", "russia": "RU",
    "білорусь": "BY", "республіка білорусь": "BY", "belarus": "BY",
    "іран": "IR", "кндр": "KP", "північна корея": "KP", "сирія": "SY",
}


def norm_name(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("’", "'").replace("ʼ", "'").replace("`", "'").replace("«", '"').replace("»", '"')
    return re.sub(r"\s+", " ", s).strip().upper()


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", s)
    if m:
        return date(int(m[3]), int(m[2]), int(m[1]))
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    return date(int(m[1]), int(m[2]), int(m[3])) if m else None


def parse_datetime(s: str | None) -> datetime | None:
    if not s:
        return None
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?", s)
    if not m:
        d = parse_date(s)
        return datetime.combine(d, datetime.min.time()) if d else None
    return datetime(int(m[3]), int(m[2]), int(m[1]), int(m[4] or 0), int(m[5] or 0), int(m[6] or 0))


def parse_number(s: str | None) -> float | None:
    """'500 000,00' -> 500000.0; '40.00' -> 40.0; '25%' -> 25.0"""
    if not s:
        return None
    t = s.replace(" ", " ").replace("%", "").replace("грн", "").strip()
    t = re.sub(r"(?<=\d)\s+(?=\d)", "", t)
    if "," in t and "." not in t:
        t = t.replace(",", ".")
    t = t.replace(",", "")
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m[0]) if m else None


def country_iso(s: str | None) -> str | None:
    if not s:
        return None
    t = s.strip().strip(".").casefold()
    if len(t) == 2 and t.isalpha():
        return t.upper()
    return COUNTRY_ISO.get(t)


def legal_status(s: str | None) -> LegalStatus:
    t = (s or "").casefold()
    if "в стані припинення" in t or "припиняється" in t:
        return LegalStatus.terminating
    if "припинено" in t:
        return LegalStatus.terminated
    if "зареєстровано" in t:
        return LegalStatus.registered
    return LegalStatus.unknown


def influence(s: str | None) -> str | None:
    t = (s or "").casefold()
    if "непрям" in t:
        return "indirect"
    if "прям" in t:
        return "direct"
    return "other" if t else None


def is_absent(s: str | None) -> bool:
    t = (s or "").strip().casefold()
    return t in {"", "відсутні", "відсутній", "відсутня", "немає", "-", "—", "не зазначено"}
