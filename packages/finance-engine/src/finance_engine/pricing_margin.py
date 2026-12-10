from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from finance_engine.money import ONE_HUNDRED, ZERO, quantize_money, validate_non_negative


@dataclass(frozen=True)
class ProductMarginInput:
    selling_price: Decimal
    variable_cost_per_unit: Decimal


@dataclass(frozen=True)
class ProductMarginResult:
    selling_price: Decimal
    variable_cost_per_unit: Decimal
    contribution_margin: Decimal
    margin_percent: Decimal
    markup_percent: Decimal
    formula: str
    inputs: dict[str, str]

    @property
    def profit_per_unit(self) -> Decimal:
        return self.contribution_margin

    @property
    def gross_margin_percent(self) -> Decimal:
        return self.margin_percent


@dataclass(frozen=True)
class PriceChangeWhatIfInput:
    current_price: Decimal
    proposed_price: Decimal
    variable_cost_per_unit: Decimal
    fixed_costs: Decimal
    units: Decimal


@dataclass(frozen=True)
class PriceChangeWhatIfResult:
    current_price: Decimal
    proposed_price: Decimal
    variable_cost_per_unit: Decimal
    fixed_costs: Decimal
    units: Decimal
    current_profit: Decimal
    proposed_profit: Decimal
    profit_change: Decimal
    formula: str
    inputs: dict[str, str]

    @property
    def baseline_profit(self) -> Decimal:
        return self.current_profit

    @property
    def scenario_profit(self) -> Decimal:
        return self.proposed_profit


@dataclass(frozen=True)
class BreakEvenVolumeInput:
    fixed_costs: Decimal
    selling_price: Decimal
    variable_cost_per_unit: Decimal


@dataclass(frozen=True)
class BreakEvenVolumeResult:
    break_even_units: Decimal
    break_even_revenue: Decimal
    contribution_margin_per_unit: Decimal
    formula: str
    inputs: dict[str, str]

    @property
    def break_even_volume(self) -> Decimal:
        return self.break_even_units


@dataclass(frozen=True)
class MinimumViablePriceInput:
    variable_cost_per_unit: Decimal
    fixed_costs: Decimal
    expected_units: Decimal
    target_profit: Decimal = ZERO


@dataclass(frozen=True)
class MinimumViablePriceResult:
    minimum_viable_price: Decimal
    variable_cost_per_unit: Decimal
    fixed_cost_per_unit: Decimal
    target_profit_per_unit: Decimal
    formula: str
    inputs: dict[str, str]


def calculate_product_margin(
    values: ProductMarginInput,
) -> ProductMarginResult:
    validate_non_negative("selling_price", values.selling_price)
    validate_non_negative("variable_cost_per_unit", values.variable_cost_per_unit)

    selling_price = quantize_money(values.selling_price)
    variable_cost = quantize_money(values.variable_cost_per_unit)
    contribution = quantize_money(selling_price - variable_cost)
    if selling_price == ZERO:
        margin_percent = ZERO
    else:
        margin_percent = (
            contribution / selling_price * ONE_HUNDRED
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if variable_cost == ZERO:
        markup_percent = ZERO
    else:
        markup_percent = (
            contribution / variable_cost * ONE_HUNDRED
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return ProductMarginResult(
        selling_price=selling_price,
        variable_cost_per_unit=variable_cost,
        contribution_margin=contribution,
        margin_percent=margin_percent,
        markup_percent=markup_percent,
        formula="contribution_margin = selling_price - variable_cost_per_unit",
        inputs={
            "selling_price": format(selling_price, "f"),
            "variable_cost_per_unit": format(variable_cost, "f"),
        },
    )


def calculate_price_change_what_if(
    values: PriceChangeWhatIfInput,
) -> PriceChangeWhatIfResult:
    validate_non_negative("current_price", values.current_price)
    validate_non_negative("proposed_price", values.proposed_price)
    validate_non_negative("variable_cost_per_unit", values.variable_cost_per_unit)
    validate_non_negative("fixed_costs", values.fixed_costs)
    validate_non_negative("units", values.units)

    current_contribution = values.current_price - values.variable_cost_per_unit
    proposed_contribution = values.proposed_price - values.variable_cost_per_unit
    current_profit = quantize_money(
        current_contribution * values.units - values.fixed_costs
    )
    proposed_profit = quantize_money(
        proposed_contribution * values.units - values.fixed_costs
    )
    profit_change = quantize_money(proposed_profit - current_profit)

    return PriceChangeWhatIfResult(
        current_price=quantize_money(values.current_price),
        proposed_price=quantize_money(values.proposed_price),
        variable_cost_per_unit=quantize_money(values.variable_cost_per_unit),
        fixed_costs=quantize_money(values.fixed_costs),
        units=values.units,
        current_profit=current_profit,
        proposed_profit=proposed_profit,
        profit_change=profit_change,
        formula="profit = (price - variable_cost_per_unit) * units - fixed_costs",
        inputs={
            "current_price": format(quantize_money(values.current_price), "f"),
            "proposed_price": format(quantize_money(values.proposed_price), "f"),
            "variable_cost_per_unit": format(
                quantize_money(values.variable_cost_per_unit), "f"
            ),
            "fixed_costs": format(quantize_money(values.fixed_costs), "f"),
            "units": format(values.units, "f"),
        },
    )


def calculate_break_even_volume(
    values: BreakEvenVolumeInput,
) -> BreakEvenVolumeResult:
    validate_non_negative("fixed_costs", values.fixed_costs)
    validate_non_negative("selling_price", values.selling_price)
    validate_non_negative("variable_cost_per_unit", values.variable_cost_per_unit)

    contribution = values.selling_price - values.variable_cost_per_unit
    if contribution <= ZERO:
        raise ValueError("selling_price must be greater than variable_cost_per_unit")

    exact_units = values.fixed_costs / contribution
    break_even_units = exact_units.to_integral_value(rounding=ROUND_CEILING)
    break_even_revenue = quantize_money(break_even_units * values.selling_price)

    return BreakEvenVolumeResult(
        break_even_units=break_even_units,
        break_even_revenue=break_even_revenue,
        contribution_margin_per_unit=quantize_money(contribution),
        formula="break_even_units = ceil(fixed_costs / "
        "(selling_price - variable_cost_per_unit))",
        inputs={
            "fixed_costs": format(quantize_money(values.fixed_costs), "f"),
            "selling_price": format(quantize_money(values.selling_price), "f"),
            "variable_cost_per_unit": format(
                quantize_money(values.variable_cost_per_unit), "f"
            ),
        },
    )


def calculate_minimum_viable_price(
    values: MinimumViablePriceInput,
) -> MinimumViablePriceResult:
    validate_non_negative("variable_cost_per_unit", values.variable_cost_per_unit)
    validate_non_negative("fixed_costs", values.fixed_costs)
    validate_non_negative("expected_units", values.expected_units)
    if not values.target_profit.is_finite():
        raise ValueError("target_profit must be finite")
    if values.expected_units <= ZERO:
        raise ValueError("expected_units must be greater than zero")

    fixed_per_unit = values.fixed_costs / values.expected_units
    target_per_unit = values.target_profit / values.expected_units
    minimum_price = quantize_money(
        values.variable_cost_per_unit + fixed_per_unit + target_per_unit
    )

    return MinimumViablePriceResult(
        minimum_viable_price=minimum_price,
        variable_cost_per_unit=quantize_money(values.variable_cost_per_unit),
        fixed_cost_per_unit=quantize_money(fixed_per_unit),
        target_profit_per_unit=quantize_money(target_per_unit),
        formula="minimum_viable_price = variable_cost_per_unit "
        "+ (fixed_costs + target_profit) / expected_units",
        inputs={
            "variable_cost_per_unit": format(
                quantize_money(values.variable_cost_per_unit), "f"
            ),
            "fixed_costs": format(quantize_money(values.fixed_costs), "f"),
            "expected_units": format(values.expected_units, "f"),
            "target_profit": format(quantize_money(values.target_profit), "f"),
        },
    )


# Short aliases keep the public API convenient while retaining the descriptive names.
calculate_pricing_margin = calculate_product_margin
calculate_price_change = calculate_price_change_what_if
calculate_minimum_price = calculate_minimum_viable_price
