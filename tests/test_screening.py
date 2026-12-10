from app.enrich.screening import sanctions
from app.enrich.translit import translit


def test_kmu55_translit():
    assert translit("Згурський Юрій Їжакевич") == "zghurskyi yurii yizhakevych"
    assert translit("Зарічний Володимир Гнатович") == "zarichnyi volodymyr hnatovych"
    assert translit("Яковенко") == "yakovenko"


def test_full_match_cyrillic_vs_latin():
    hits = sanctions().screen("ЗАРІЧНИЙ ВОЛОДИМИР ГНАТОВИЧ", "head", 82)
    assert hits and hits[0].entry_id == "TST-NSDC-0001" and hits[0].score >= 95 and hits[0].full_name_match


def test_partial_name_is_not_full_match():
    hits = sanctions().screen("ЗАРІЧНИЙ ВОЛОДИМИР", "head", 82)
    assert hits and not hits[0].full_name_match


def test_no_false_positive_for_relative():
    assert sanctions().screen("ЗАРІЧНА ІРИНА ОЛЕГІВНА", "kbv", 82) == []
