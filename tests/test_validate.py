from datetime import date, datetime

import pytest

from app.extract.schema import LegalStatus
from app.validate import normalize as N
from app.validate.edrpou import is_valid, make_valid


@pytest.mark.parametrize("code", ["00032129", "14360570", "00032112", "41827369", "43055194"])
def test_valid_codes(code):
    assert is_valid(code)


@pytest.mark.parametrize("code", ["14360571", "41290042", "1234567", "abcdefgh", "", None, "123456789"])
def test_invalid_codes(code):
    assert not is_valid(code)


def test_make_valid_roundtrip():
    for prefix in ("0003212", "3000000", "4182736", "5999999"):
        assert is_valid(make_valid(prefix))


def test_numbers_and_dates():
    assert N.parse_number("500 000,00") == 500000.0
    assert N.parse_number("40.00%") == 40.0
    assert N.parse_date("27.10.2019, 1 000") == date(2019, 10, 27)
    assert N.parse_datetime("04.12.2026 10:15:02") == datetime(2026, 12, 4, 10, 15, 2)
    assert N.country_iso("Кіпр") == "CY" and N.country_iso("Україна") == "UA" and N.country_iso("RU") == "RU"


def test_status():
    assert N.legal_status("в стані припинення") == LegalStatus.terminating
    assert N.legal_status("припинено") == LegalStatus.terminated
    assert N.legal_status("зареєстровано") == LegalStatus.registered
