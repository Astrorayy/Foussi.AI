"""Tests des montants en MAD : saisie, validation et formatage."""

import pytest

from services.money import (
    CURRENCY,
    MoneyError,
    NBSP,
    THIN_SPACE,
    format_mad,
    parse_amount,
    require_positive,
    to_decimal_string,
)


@pytest.mark.parametrize("text, cents", [
    ("250", 25000),
    ("1 250,5", 125050),
    ("1250.50", 125050),
    ("0,01", 1),
    ("800,00", 80000),
    ("12\u00a0345,67", 1234567),
])
def test_parse_amount_accepts_french_and_english_formats(text, cents):
    assert parse_amount(text) == cents


@pytest.mark.parametrize("value", ["", "   ", "abc", "10,123", None, True, "NaN", "inf"])
def test_parse_amount_rejects_invalid_input(value):
    with pytest.raises(MoneyError):
        parse_amount(value)


def test_zero_and_negative_amounts_are_rejected_for_transactions():
    with pytest.raises(MoneyError):
        require_positive(parse_amount("0"))
    with pytest.raises(MoneyError):
        require_positive(parse_amount("-12"))


def test_decimal_arithmetic_has_no_float_drift():
    total = sum(parse_amount(x) for x in ["0,10"] * 10)
    assert total == 100


def test_format_mad_uses_mad_and_french_separators():
    assert format_mad(123450) == f"1{THIN_SPACE}234,50{NBSP}{CURRENCY}"
    assert CURRENCY == "MAD"


def test_format_mad_signs_and_zero():
    assert format_mad(-500) == f"−5,00{NBSP}MAD"
    assert format_mad(500, sign=True) == f"+5,00{NBSP}MAD"
    assert format_mad(0) == f"0,00{NBSP}MAD"


def test_format_mad_without_decimals_rounds_half_up():
    assert format_mad(12550, decimals=False) == f"126{NBSP}MAD"


def test_to_decimal_string_for_exports():
    assert to_decimal_string(123450) == "1234.50"
    assert to_decimal_string(5) == "0.05"
