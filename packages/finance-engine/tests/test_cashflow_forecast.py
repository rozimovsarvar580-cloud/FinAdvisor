from decimal import Decimal

import pytest

from finance_engine.cashflow_forecast import (
    BudgetVsActualInput,
    CashFlowForecastInput,
    calculate_budget_vs_actual,
    calculate_cashflow_forecast,
)


def test_budget_vs_actual_uses_decimal_variances() -> None:
    result = calculate_budget_vs_actual(
        BudgetVsActualInput(
            planned_revenue=Decimal(1000),
            actual_revenue=Decimal(900),
            planned_expenses=Decimal(600),
            actual_expenses=Decimal(550),
        )
    )

    assert result.revenue_variance == Decimal("-100.00")
    assert result.revenue_variance_percent == Decimal("-10.00")
    assert result.expense_variance == Decimal("-50.00")
    assert result.expense_variance_percent == Decimal("-8.33")
    assert result.planned_profit == Decimal("400.00")
    assert result.actual_profit == Decimal("350.00")
    assert result.profit_variance == Decimal("-50.00")
    assert result.revenue_favorable is False
    assert result.expenses_favorable is True


def test_forecast_has_exactly_thirteen_weeks_for_three_scenarios() -> None:
    result = calculate_cashflow_forecast(
        CashFlowForecastInput(
            opening_cash=Decimal(100),
            weekly_revenue=Decimal(100),
            weekly_expenses=Decimal(80),
        )
    )

    assert len(result.best.weeks) == 13
    assert len(result.expected.weeks) == 13
    assert len(result.worst.weeks) == 13
    assert result.expected.weeks[0].opening_cash == Decimal("100.00")
    assert result.expected.weeks[0].net_cash_flow == Decimal("20.00")
    assert result.expected.weeks[12].closing_cash == Decimal("360.00")
    assert result.best.closing_cash > result.expected.closing_cash
    assert result.worst.closing_cash < result.expected.closing_cash


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("planned_revenue", Decimal(-1)),
        ("actual_revenue", Decimal(-1)),
        ("planned_expenses", Decimal(-1)),
        ("actual_expenses", Decimal(-1)),
    ],
)
def test_budget_vs_actual_rejects_negative_money(field: str, value: Decimal) -> None:
    values = {
        "planned_revenue": Decimal(100),
        "actual_revenue": Decimal(100),
        "planned_expenses": Decimal(80),
        "actual_expenses": Decimal(80),
    }
    values[field] = value
    with pytest.raises(ValueError):
        calculate_budget_vs_actual(BudgetVsActualInput(**values))
