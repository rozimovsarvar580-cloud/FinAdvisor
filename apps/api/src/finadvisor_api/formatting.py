from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

Locale = Literal["uz", "ru", "en"]
Currency = Literal["UZS", "USD"]
_GROUP_SEPARATOR = {"en": ",", "ru": "\u00a0", "uz": "\u00a0"}
_DECIMAL_SEPARATOR = {"en": ".", "ru": ",", "uz": ","}
_CURRENCY_SUFFIX = {
    ("ru", "UZS"): "\u00a0сум",
    ("uz", "UZS"): "\u00a0so'm",
    ("ru", "USD"): "\u00a0$",
    ("uz", "USD"): "\u00a0US$",
}


def _locale(value: str) -> Locale:
    if value not in {"uz", "ru", "en"}:
        raise ValueError("Unsupported locale")
    return value


def _currency(value: str) -> Currency:
    if value not in {"UZS", "USD"}:
        raise ValueError("Unsupported currency")
    return value


def _amount(value: Decimal | int | str) -> Decimal:
    if isinstance(value, (bool, float)):
        raise TypeError("Amounts must use Decimal, integer, or decimal string values")
    try:
        amount = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as error:
        raise ValueError("Amount must be a valid decimal value") from error
    if not amount.is_finite():
        raise ValueError("Amount must be finite")
    return amount


def _format_decimal(
    value: Decimal | int | str,
    locale: Locale,
    *,
    minimum_fraction_digits: int = 0,
    maximum_fraction_digits: int | None = None,
) -> str:
    amount = _amount(value)
    sign = "-" if amount.is_signed() and amount != 0 else ""
    integer_text, separator, fraction_text = format(abs(amount), "f").partition(".")
    if (
        maximum_fraction_digits is not None
        and len(fraction_text) > maximum_fraction_digits
    ):
        fraction_units = int(
            fraction_text[:maximum_fraction_digits].ljust(maximum_fraction_digits, "0")
            or "0"
        )
        if fraction_text[maximum_fraction_digits] >= "5":
            fraction_units += 1
        scale = 10**maximum_fraction_digits
        if fraction_units >= scale:
            integer_text = str(int(integer_text) + 1)
            fraction_units -= scale
        fraction_text = str(fraction_units).zfill(maximum_fraction_digits)
        separator = "."
    grouped_integer = f"{int(integer_text):,}".replace(",", _GROUP_SEPARATOR[locale])
    fraction = fraction_text.rstrip("0") if separator else ""
    fraction = fraction.ljust(minimum_fraction_digits, "0")
    if fraction:
        return (
            f"{sign}{grouped_integer}{_DECIMAL_SEPARATOR[locale]}{fraction}"
        )
    return f"{sign}{grouped_integer}"


def format_number(value: Decimal | int | str, locale: str) -> str:
    return _format_decimal(value, _locale(locale))


def format_money(value: Decimal | int | str, currency: str, locale: str) -> str:
    valid_currency = _currency(currency)
    valid_locale = _locale(locale)
    amount = _format_decimal(
        value,
        valid_locale,
        minimum_fraction_digits=2 if valid_currency == "USD" else 0,
        maximum_fraction_digits=2,
    )
    if valid_currency == "USD" and valid_locale == "en":
        return f"${amount}"
    if valid_currency == "UZS" and valid_locale == "en":
        if amount.startswith("-"):
            return f"-UZS\u00a0{amount[1:]}"
        return f"UZS\u00a0{amount}"
    suffix = _CURRENCY_SUFFIX.get((valid_locale, valid_currency))
    if suffix is None:
        raise ValueError("Unsupported locale and currency combination")
    return f"{amount}{suffix}"


def format_percent(value: Decimal | int | str, locale: str) -> str:
    valid_locale = _locale(locale)
    amount = _format_decimal(value, valid_locale)
    spacing = "\u00a0" if valid_locale == "ru" else ""
    return f"{amount}{spacing}%"


def format_date(value: date | datetime, locale: str) -> str:
    valid_locale = _locale(locale)
    current = value.date() if isinstance(value, datetime) else value
    if valid_locale == "en":
        return f"{current.strftime('%b')} {current.day}, {current.year}"
    if valid_locale == "ru":
        months = (
            "янв.",
            "февр.",
            "мар.",
            "апр.",
            "мая",
            "июня",
            "июля",
            "авг.",
            "сент.",
            "окт.",
            "нояб.",
            "дек.",
        )
        return f"{current.day} {months[current.month - 1]} {current.year}"
    if valid_locale == "uz":
        months = (
            "yanvar",
            "fevral",
            "mart",
            "aprel",
            "may",
            "iyun",
            "iyul",
            "avgust",
            "sentabr",
            "oktabr",
            "noyabr",
            "dekabr",
        )
        return f"{current.day}-{months[current.month - 1]} {current.year}"
    raise ValueError("Unsupported locale")


def format_datetime(value: datetime, locale: str) -> str:
    return f"{format_date(value, locale)} {value.strftime('%H:%M')}"


def excel_money_number_format(currency: Currency = "UZS") -> str:
    return "#,##0.00" if currency == "USD" else "#,##0.##"


def excel_percent_number_format() -> str:
    return '0.##"%"'
