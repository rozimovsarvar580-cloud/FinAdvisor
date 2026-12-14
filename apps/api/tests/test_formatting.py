from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from finadvisor_api.formatting import (
    excel_money_number_format,
    excel_percent_number_format,
    format_date,
    format_datetime,
    format_money,
    format_number,
    format_percent,
)


@pytest.mark.parametrize(
    ("locale", "expected"),
    [
        ("en", "UZS\u00a01,000,000.5"),
        ("ru", "1\u00a0000\u00a0000,5\u00a0сум"),
        ("uz", "1\u00a0000\u00a0000,5\u00a0so'm"),
    ],
)
def test_format_money_uses_exact_locale_separators_and_currency(
    locale: str, expected: str
) -> None:
    assert format_money(Decimal("1000000.50"), "UZS", locale) == expected


def test_format_usd_keeps_minor_units_and_large_values_exact() -> None:
    assert format_money("1234.5", "USD", "en") == "$1,234.50"
    assert format_money("12345678901234567890.12", "USD", "ru") == (
        "12\u00a0345\u00a0678\u00a0901\u00a0234\u00a0567\u00a0890,12\u00a0$"
    )
    assert format_money("1234.567", "UZS", "en") == "UZS\u00a01,234.57"
    assert format_money("-0.505", "UZS", "en") == "-UZS\u00a00.51"


def test_format_percent_and_number_do_not_convert_through_float() -> None:
    assert format_number("1000000.50", "ru") == "1\u00a0000\u00a0000,5"
    assert format_percent("12.5", "ru") == "12,5\u00a0%"
    with pytest.raises(TypeError, match="Decimal, integer"):
        format_money(1.5, "USD", "en")


def test_format_dates_with_supported_locales() -> None:
    assert format_date(date(2026, 3, 5), "en") == "Mar 5, 2026"
    assert format_date(date(2026, 3, 5), "ru") == "5 мар. 2026"
    assert format_date(date(2026, 3, 5), "uz") == "5-mart 2026"
    assert format_datetime(
        datetime(2026, 3, 5, 13, 4, tzinfo=UTC), "en"
    ) == "Mar 5, 2026 13:04"


def test_excel_formats_are_numeric_display_formats() -> None:
    assert excel_money_number_format() == "#,##0.##"
    assert excel_money_number_format("USD") == "#,##0.00"
    assert excel_percent_number_format() == '0.##"%"'
