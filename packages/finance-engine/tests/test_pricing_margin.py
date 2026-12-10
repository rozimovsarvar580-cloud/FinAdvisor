from decimal import Decimal

import pytest

from finance_engine.pricing_margin import (
    BreakEvenVolumeInput,
    MinimumViablePriceInput,
    PriceChangeWhatIfInput,
    ProductMarginInput,
    calculate_break_even_volume,
    calculate_minimum_viable_price,
    calculate_price_change_what_if,
    calculate_product_margin,
)


def test_product_margin_is_decimal_and_includes_markups() -> None:
    result = calculate_product_margin(
        ProductMarginInput(
            selling_price=Decimal(120),
            variable_cost_per_unit=Decimal(75),
        )
    )

    assert result.contribution_margin == Decimal("45.00")
    assert result.margin_percent == Decimal("37.50")
    assert result.markup_percent == Decimal("60.00")


def test_price_change_what_if_compares_profit() -> None:
    result = calculate_price_change_what_if(
        PriceChangeWhatIfInput(
            current_price=Decimal(100),
            proposed_price=Decimal(110),
            variable_cost_per_unit=Decimal(60),
            fixed_costs=Decimal(200),
            units=Decimal(10),
        )
    )

    assert result.current_profit == Decimal("200.00")
    assert result.proposed_profit == Decimal("300.00")
    assert result.profit_change == Decimal("100.00")


def test_break_even_volume_rounds_up_to_complete_units() -> None:
    result = calculate_break_even_volume(
        BreakEvenVolumeInput(
            fixed_costs=Decimal(100),
            selling_price=Decimal(30),
            variable_cost_per_unit=Decimal(20),
        )
    )

    assert result.break_even_units == Decimal(10)
    assert result.break_even_revenue == Decimal("300.00")


def test_minimum_viable_price_includes_fixed_cost_allocation() -> None:
    result = calculate_minimum_viable_price(
        MinimumViablePriceInput(
            variable_cost_per_unit=Decimal(60),
            fixed_costs=Decimal(400),
            expected_units=Decimal(100),
            target_profit=Decimal(100),
        )
    )

    assert result.minimum_viable_price == Decimal("65.00")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("selling_price", Decimal(-1)),
        ("variable_cost_per_unit", Decimal(-1)),
    ],
)
def test_product_margin_rejects_negative_money(field: str, value: Decimal) -> None:
    values = {
        "selling_price": Decimal(100),
        "variable_cost_per_unit": Decimal(60),
    }
    values[field] = value
    with pytest.raises(ValueError):
        calculate_product_margin(ProductMarginInput(**values))
