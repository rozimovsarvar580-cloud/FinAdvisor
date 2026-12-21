from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
ONE_HUNDRED = Decimal(100)
CENT = Decimal("0.01")


def _money(value: Decimal, name: str) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError(f"{name} must be a finite Decimal")
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _non_negative(value: Decimal, name: str) -> Decimal:
    value = _money(value, name)
    if value < ZERO:
        raise ValueError(f"{name} must be non-negative")
    return value


@dataclass(frozen=True)
class BudgetVsActualInput:
    planned_revenue: Decimal
    actual_revenue: Decimal
    planned_expenses: Decimal
    actual_expenses: Decimal


@dataclass(frozen=True)
class BudgetVsActualResult:
    planned_revenue: Decimal
    actual_revenue: Decimal
    revenue_variance: Decimal
    revenue_variance_percent: Decimal
    planned_expenses: Decimal
    actual_expenses: Decimal
    expense_variance: Decimal
    expense_variance_percent: Decimal
    planned_profit: Decimal
    actual_profit: Decimal
    profit_variance: Decimal
    revenue_favorable: bool
    expenses_favorable: bool
    formula: str
    inputs: dict[str, str]


@dataclass(frozen=True)
class CashFlowForecastInput:
    opening_cash: Decimal
    weekly_revenue: Decimal
    weekly_expenses: Decimal
    revenue_sensitivity_percent: Decimal = Decimal(10)
    expense_sensitivity_percent: Decimal = Decimal(10)


@dataclass(frozen=True)
class CashFlowWeek:
    week: int
    opening_cash: Decimal
    revenue: Decimal
    expenses: Decimal
    net_cash_flow: Decimal
    closing_cash: Decimal


@dataclass(frozen=True)
class CashFlowScenario:
    name: str
    weeks: tuple[CashFlowWeek, ...]
    closing_cash: Decimal


@dataclass(frozen=True)
class CashFlowForecastResult:
    best: CashFlowScenario
    expected: CashFlowScenario
    worst: CashFlowScenario
    formula: str
    inputs: dict[str, str]


def calculate_budget_vs_actual(data: BudgetVsActualInput) -> BudgetVsActualResult:
    if not isinstance(data, BudgetVsActualInput):
        raise TypeError("data must be a BudgetVsActualInput")

    planned_revenue = _non_negative(data.planned_revenue, "planned_revenue")
    actual_revenue = _non_negative(data.actual_revenue, "actual_revenue")
    planned_expenses = _non_negative(data.planned_expenses, "planned_expenses")
    actual_expenses = _non_negative(data.actual_expenses, "actual_expenses")

    revenue_variance = _money(actual_revenue - planned_revenue, "revenue_variance")
    expense_variance = _money(actual_expenses - planned_expenses, "expense_variance")
    revenue_variance_percent = (
        (revenue_variance / planned_revenue * ONE_HUNDRED).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if planned_revenue != ZERO
        else ZERO
    )
    expense_variance_percent = (
        (expense_variance / planned_expenses * ONE_HUNDRED).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if planned_expenses != ZERO
        else ZERO
    )
    planned_profit = _money(planned_revenue - planned_expenses, "planned_profit")
    actual_profit = _money(actual_revenue - actual_expenses, "actual_profit")
    profit_variance = _money(actual_profit - planned_profit, "profit_variance")

    return BudgetVsActualResult(
        planned_revenue=planned_revenue,
        actual_revenue=actual_revenue,
        revenue_variance=revenue_variance,
        revenue_variance_percent=revenue_variance_percent,
        planned_expenses=planned_expenses,
        actual_expenses=actual_expenses,
        expense_variance=expense_variance,
        expense_variance_percent=expense_variance_percent,
        planned_profit=planned_profit,
        actual_profit=actual_profit,
        profit_variance=profit_variance,
        revenue_favorable=revenue_variance >= ZERO,
        expenses_favorable=expense_variance <= ZERO,
        formula=(
            "revenue_variance = actual_revenue - planned_revenue; "
            "profit = revenue - expenses; profit_variance = actual_profit - planned_profit"
        ),
        inputs={
            "planned_revenue": format(planned_revenue, "f"),
            "actual_revenue": format(actual_revenue, "f"),
            "planned_expenses": format(planned_expenses, "f"),
            "actual_expenses": format(actual_expenses, "f"),
        },
    )


def calculate_cashflow_forecast(data: CashFlowForecastInput) -> CashFlowForecastResult:
    if not isinstance(data, CashFlowForecastInput):
        raise TypeError("data must be a CashFlowForecastInput")

    opening = _money(data.opening_cash, "opening_cash")
    weekly_revenue = _non_negative(data.weekly_revenue, "weekly_revenue")
    weekly_expenses = _non_negative(data.weekly_expenses, "weekly_expenses")
    revenue_sensitivity = _non_negative(
        data.revenue_sensitivity_percent, "revenue_sensitivity_percent"
    )
    expense_sensitivity = _non_negative(
        data.expense_sensitivity_percent, "expense_sensitivity_percent"
    )

    def scenario(name: str, revenue_factor: Decimal, expense_factor: Decimal) -> CashFlowScenario:
        cash = opening
        weeks: list[CashFlowWeek] = []
        for week_number in range(1, 14):
            revenue = _money(
                weekly_revenue * revenue_factor,
                f"week_{week_number}_revenue",
            )
            expenses = _money(
                weekly_expenses * expense_factor,
                f"week_{week_number}_expenses",
            )
            net = _money(revenue - expenses, f"week_{week_number}_net_cash_flow")
            closing = _money(cash + net, f"week_{week_number}_closing_cash")
            weeks.append(
                CashFlowWeek(
                    week=week_number,
                    opening_cash=cash,
                    revenue=revenue,
                    expenses=expenses,
                    net_cash_flow=net,
                    closing_cash=closing,
                )
            )
            cash = closing
        return CashFlowScenario(name=name, weeks=tuple(weeks), closing_cash=cash)

    best_revenue = ONE_HUNDRED + revenue_sensitivity
    best_expense = max(ONE_HUNDRED - expense_sensitivity, ZERO)
    worst_revenue = max(ONE_HUNDRED - revenue_sensitivity, ZERO)
    worst_expense = ONE_HUNDRED + expense_sensitivity

    return CashFlowForecastResult(
        best=scenario("best", best_revenue / ONE_HUNDRED, best_expense / ONE_HUNDRED),
        expected=scenario("expected", Decimal(1), Decimal(1)),
        worst=scenario("worst", worst_revenue / ONE_HUNDRED, worst_expense / ONE_HUNDRED),
        formula=(
            "net_cash_flow = revenue - expenses; "
            "closing_cash = opening_cash + net_cash_flow"
        ),
        inputs={
            "opening_cash": format(opening, "f"),
            "weekly_revenue": format(weekly_revenue, "f"),
            "weekly_expenses": format(weekly_expenses, "f"),
            "revenue_sensitivity_percent": format(revenue_sensitivity, "f"),
            "expense_sensitivity_percent": format(expense_sensitivity, "f"),
        },
    )


# Backward-compatible spelling for callers that use the full natural-language name.
calculate_13_week_cashflow_forecast = calculate_cashflow_forecast
