from decimal import Decimal
import pytest
import config
from bson.decimal128 import Decimal128

from nova.core.money import amount, fee_for, fmt, parse_positive, subtract_amount, rounded_amount


def test_amount_keeps_two_decimal_places():
    assert amount("12") == Decimal("12.00")
    assert amount("12.3") == Decimal("12.30")
    assert amount("12.34") == Decimal("12.34")


@pytest.mark.parametrize("value", ["1.234", "99999999999999999999999999999999.991", "NaN", "Infinity", "1e3", "abc", "", None])
def test_amount_rejects_invalid_precision_or_input(value):
    with pytest.raises(ValueError):
        amount(value)


def test_fee_uses_two_decimal_rounding_and_cap():
    assert fee_for("1000.00", "2.00", "5000.00") == Decimal("20.00")
    assert fee_for("1000000.00", "3.00", "25.50") == Decimal("25.50")


def test_format_and_positive_parser():
    assert fmt("12345.6") == "12,345.60"
    assert parse_positive("0.01") == Decimal("0.01")
    with pytest.raises(ValueError):
        parse_positive("0.00")


def test_amount_accepts_project_max_listing_price():
    assert amount(config.MAX_LISTING_PRICE) == Decimal("99999999999999999999999999999999.99")


def test_fee_calculation_handles_project_max_listing_price():
    assert fee_for(config.MAX_LISTING_PRICE, "2.00", "5000.00") == Decimal("5000.00")


def test_seller_net_keeps_all_decimal128_digits():
    expected = Decimal("99999999999999999999999999994999.99")
    assert subtract_amount(config.MAX_LISTING_PRICE, "5000.00") == expected


def test_amount_accepts_valid_thousands_grouping():
    assert amount("1,234.56") == Decimal("1234.56")
    assert amount("12,345,678") == Decimal("12345678.00")


def test_amount_accepts_legacy_trailing_fractional_zeroes():
    assert amount("1,250.0000") == Decimal("1250.00")
    assert amount("12.340000") == Decimal("12.34")


def test_amount_still_rejects_non_zero_fractional_precision_and_bad_grouping():
    for value in ("1.2301", "12,34.00", "1,00,000.00"):
        with pytest.raises(ValueError):
            amount(value)


def test_amount_accepts_persian_and_arabic_display_formats():
    assert amount("۱۲۳۴٫۵۰") == Decimal("1234.50")
    assert amount("١٬٢٣٤٫٥٠ NOVA") == Decimal("1234.50")
    assert amount("1.234,56") == Decimal("1234.56")
    assert amount("1 234,56") == Decimal("1234.56")


def test_amount_accepts_decimal_comma_and_dot_grouping():
    assert amount("123,45") == Decimal("123.45")
    assert amount("1.234.567") == Decimal("1234567.00")


def test_amount_rejects_ambiguous_or_malformed_locale_formats():
    for value in ("12 34,56", "1,23,456", "1.23.456", "1,234.56.78"):
        with pytest.raises(ValueError):
            amount(value)


def test_amount_accepts_bson_decimal128_values():
    assert amount(Decimal128("123456789.12")) == Decimal("123456789.12")


def test_derived_average_can_be_rounded_without_relaxing_input_validation():
    assert rounded_amount(Decimal128("123.456789")) == Decimal("123.46")
    assert rounded_amount(Decimal("0.005")) == Decimal("0.01")
    with pytest.raises(ValueError):
        amount("123.456789")
