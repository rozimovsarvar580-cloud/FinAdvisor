"""Financial dashboard calculations based only on recorded business data."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .health_check import HealthCheckInput, calculate_health_check

ZERO = Decimal(0)
ONE_HUNDRED = Decimal(100)
CENT = Decimal("0.01")
FORECAST_MONTHS = 12


@dataclass(frozen=True)
class DashboardLedgerEntry:
    entry_date: date
    category: str
    amount: Decimal


@dataclass(frozen=True)
class DashboardMonth:
    month: str
    revenue: Decimal
    expenses: Decimal | None
    profit: Decimal | None


@dataclass(frozen=True)
class DashboardChartPoint:
    month: str
    x: int
    y: int


@dataclass(frozen=True)
class DashboardActualBars:
    month: str
    revenue_height: int
    expenses_height: int


@dataclass(frozen=True)
class DashboardComparisonInput:
    business_id: str
    business_name: str
    actual_revenue: Decimal | None


@dataclass(frozen=True)
class DashboardComparison:
    business_id: str
    business_name: str
    actual_revenue: Decimal | None
    width_percent: int


@dataclass(frozen=True)
class BusinessDashboardInput:
    as_of: date
    ledger_entries: tuple[DashboardLedgerEntry, ...]
    planned_monthly_revenue: Decimal | None = None
    planned_monthly_expenses: Decimal | None = None
    planned_monthly_profit: Decimal | None = None
    break_even_revenue: Decimal | None = None
    startup_total: Decimal | None = None
    startup_capex: Decimal | None = None
    startup_other: Decimal | None = None
    loan_principal: Decimal | None = None
    loan_monthly_payment: Decimal | None = None
    annual_debt_service: Decimal | None = None
    market_size: Decimal | None = None
    cash_balance: Decimal | None = None
    monthly_burn: Decimal | None = None
    monthly_cost_of_goods: Decimal | None = None
    monthly_fixed_costs: Decimal | None = None
    annual_operating_cash_flow: Decimal | None = None
    monthly_payroll: Decimal | None = None
    monthly_rent: Decimal | None = None
    sector_id: str = "restaurant_cafe"


@dataclass(frozen=True)
class BusinessDashboardResult:
    actual_start_month: str
    actual_end_date: str
    actual_revenue: Decimal | None
    actual_expenses: Decimal | None
    actual_profit: Decimal | None
    actual_months: tuple[DashboardMonth, ...]
    forecast_months: tuple[DashboardMonth, ...] | None
    forecast_chart_points: tuple[DashboardChartPoint, ...] | None
    actual_bars: tuple[DashboardActualBars, ...]
    forecast_source: str | None
    revenue_growth_percent: Decimal | None
    break_even_revenue: Decimal | None
    startup_total: Decimal | None
    startup_capex: Decimal | None
    startup_other: Decimal | None
    startup_capex_share_percent: int | None
    startup_other_share_percent: int | None
    loan_principal: Decimal | None
    loan_monthly_payment: Decimal | None
    annual_debt_service: Decimal | None
    market_size: Decimal | None
    health_score: Decimal | None
    health_status: str | None
    health_benchmark_verified: bool | None
    health_benchmark_source: str | None
    health_ring_dash_offset_percent: int | None
    health_missing_fields: tuple[str, ...]
    missing_fields: tuple[str, ...]
    formulas: dict[str, str]


def _validate_amount(value: Decimal | None, name: str) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, Decimal) or not value.is_finite() or value < ZERO:
        raise ValueError(f"{name} must be a finite non-negative Decimal")
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def _month_offset(year: int, month: int, offset: int) -> tuple[int, int]:
    month_index = year * 12 + month - 1 + offset
    result_year, result_month = divmod(month_index, 12)
    return result_year, result_month + 1


def _entry_totals(category: str, amount: Decimal) -> tuple[Decimal, Decimal]:
    if not amount.is_finite():
        raise ValueError("ledger amount must be finite")
    normalized_category = category.strip().casefold().replace("-", "_")
    if normalized_category in {"expense", "expenses", "cost", "costs"}:
        return ZERO, abs(amount)
    if normalized_category in {"income", "revenue", "sale", "sales"}:
        return abs(amount), ZERO
    if amount >= ZERO:
        return amount, ZERO
    return ZERO, abs(amount)


def calculate_business_dashboard(
    data: BusinessDashboardInput,
) -> BusinessDashboardResult:
    if not isinstance(data, BusinessDashboardInput):
        raise TypeError("data must be a BusinessDashboardInput")

    planned_revenue = _validate_amount(
        data.planned_monthly_revenue, "planned_monthly_revenue"
    )
    planned_expenses = _validate_amount(
        data.planned_monthly_expenses, "planned_monthly_expenses"
    )
    planned_profit = data.planned_monthly_profit
    if planned_profit is not None and (
        not isinstance(planned_profit, Decimal) or not planned_profit.is_finite()
    ):
        raise ValueError("planned_monthly_profit must be a finite Decimal")
    if planned_revenue is not None and planned_expenses is None and planned_profit is not None:
        derived_expenses = planned_revenue - planned_profit
        if derived_expenses >= ZERO:
            planned_expenses = derived_expenses.quantize(CENT, rounding=ROUND_HALF_UP)
    break_even = _validate_amount(data.break_even_revenue, "break_even_revenue")
    startup_total = _validate_amount(data.startup_total, "startup_total")
    startup_capex = _validate_amount(data.startup_capex, "startup_capex")
    startup_other = _validate_amount(data.startup_other, "startup_other")
    if startup_other is None and startup_total is not None and startup_capex is not None:
        other_amount = startup_total - startup_capex
        if other_amount >= ZERO:
            startup_other = other_amount.quantize(CENT, rounding=ROUND_HALF_UP)
    loan_principal = _validate_amount(data.loan_principal, "loan_principal")
    loan_payment = _validate_amount(
        data.loan_monthly_payment, "loan_monthly_payment"
    )
    annual_debt_service = _validate_amount(
        data.annual_debt_service, "annual_debt_service"
    )
    market_size = _validate_amount(data.market_size, "market_size")
    cash_balance = _validate_amount(data.cash_balance, "cash_balance")
    monthly_burn = _validate_amount(data.monthly_burn, "monthly_burn")
    monthly_cost_of_goods = _validate_amount(
        data.monthly_cost_of_goods, "monthly_cost_of_goods"
    )
    monthly_fixed_costs = _validate_amount(
        data.monthly_fixed_costs, "monthly_fixed_costs"
    )
    annual_operating_cash_flow = data.annual_operating_cash_flow
    if annual_operating_cash_flow is not None and (
        not isinstance(annual_operating_cash_flow, Decimal)
        or not annual_operating_cash_flow.is_finite()
    ):
        raise ValueError("annual_operating_cash_flow must be a finite Decimal")
    monthly_payroll = _validate_amount(data.monthly_payroll, "monthly_payroll")
    monthly_rent = _validate_amount(data.monthly_rent, "monthly_rent")

    start_year, start_month_number = _month_offset(
        data.as_of.year, data.as_of.month, -(FORECAST_MONTHS - 1)
    )
    actual_start_month = _month_key(start_year, start_month_number)
    monthly_totals: dict[str, list[Decimal]] = {}
    for entry in data.ledger_entries:
        if not isinstance(entry.amount, Decimal):
            raise TypeError("ledger amount must be a Decimal")
        key = _month_key(entry.entry_date.year, entry.entry_date.month)
        if (
            entry.entry_date > data.as_of
            or key < actual_start_month
        ):
            continue
        revenue, expenses = _entry_totals(entry.category, entry.amount)
        totals = monthly_totals.setdefault(key, [ZERO, ZERO])
        totals[0] += revenue
        totals[1] += expenses

    actual_months = tuple(
        DashboardMonth(
            month=key,
            revenue=values[0].quantize(CENT, rounding=ROUND_HALF_UP),
            expenses=values[1].quantize(CENT, rounding=ROUND_HALF_UP),
            profit=(values[0] - values[1]).quantize(CENT, rounding=ROUND_HALF_UP),
        )
        for key, values in sorted(monthly_totals.items())
    )
    actual_revenue = (
        sum((month.revenue for month in actual_months), ZERO).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if actual_months
        else None
    )
    actual_expenses = (
        sum((month.expenses for month in actual_months), ZERO).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if actual_months
        else None
    )
    actual_profit = (
        (actual_revenue - actual_expenses).quantize(CENT, rounding=ROUND_HALF_UP)
        if actual_revenue is not None and actual_expenses is not None
        else None
    )
    max_actual_amount = max(
        (
            max(month.revenue, month.expenses)
            for month in actual_months
        ),
        default=ZERO,
    )
    actual_bars = tuple(
        DashboardActualBars(
            month=month.month,
            revenue_height=(
                int(
                    (month.revenue / max_actual_amount * ONE_HUNDRED).to_integral_value(
                        rounding=ROUND_HALF_UP
                    )
                )
                if max_actual_amount > ZERO
                else 0
            ),
            expenses_height=(
                int(
                    (month.expenses / max_actual_amount * ONE_HUNDRED).to_integral_value(
                        rounding=ROUND_HALF_UP
                    )
                )
                if max_actual_amount > ZERO
                else 0
            ),
        )
        for month in actual_months
    )

    revenue_growth = None
    latest_month = max(monthly_totals, default=None)
    if latest_month is not None:
        latest_year, latest_month_number = map(int, latest_month.split("-"))
        prior_year, prior_month_number = _month_offset(
            latest_year, latest_month_number, -1
        )
        prior_key = _month_key(prior_year, prior_month_number)
        prior_revenue = monthly_totals.get(prior_key, [ZERO, ZERO])[0]
        latest_revenue = monthly_totals[latest_month][0]
        if prior_key in monthly_totals and prior_revenue > ZERO:
            revenue_growth = (
                (latest_revenue - prior_revenue)
                / prior_revenue
                * ONE_HUNDRED
            ).quantize(CENT, rounding=ROUND_HALF_UP)

    forecast_revenue = planned_revenue
    forecast_expenses = planned_expenses
    forecast_source = "saved_plan" if planned_revenue is not None else None
    if forecast_revenue is None and actual_months:
        latest_actual = actual_months[-1]
        forecast_revenue = latest_actual.revenue
        forecast_expenses = latest_actual.expenses
        forecast_source = "latest_recorded_month"

    forecast = None
    if forecast_revenue is not None:
        forecast = tuple(
            DashboardMonth(
                month=_month_key(
                    *_month_offset(data.as_of.year, data.as_of.month, offset)
                ),
                revenue=forecast_revenue,
                expenses=forecast_expenses,
                profit=(
                    (forecast_revenue - forecast_expenses).quantize(
                        CENT, rounding=ROUND_HALF_UP
                    )
                    if forecast_expenses is not None
                    else None
                ),
            )
            for offset in range(1, FORECAST_MONTHS + 1)
        )

    forecast_chart_points = None
    if forecast is not None:
        revenues = [month.revenue for month in forecast]
        minimum_revenue = min(revenues)
        revenue_span = max(revenues) - minimum_revenue
        forecast_chart_points = tuple(
            DashboardChartPoint(
                month=month.month,
                x=int(
                    (
                        Decimal(index)
                        * ONE_HUNDRED
                        / Decimal(max(len(forecast) - 1, 1))
                    ).to_integral_value(rounding=ROUND_HALF_UP)
                ),
                y=(
                    50
                    if revenue_span == ZERO
                    else 90
                    - int(
                        (
                            (month.revenue - minimum_revenue)
                            / revenue_span
                            * Decimal(80)
                        ).to_integral_value(rounding=ROUND_HALF_UP)
                    )
                ),
            )
            for index, month in enumerate(forecast)
        )

    startup_capex_share = None
    startup_other_share = None
    if (
        startup_total is not None
        and startup_total > ZERO
        and startup_capex is not None
        and startup_other is not None
        and startup_capex + startup_other == startup_total
    ):
        startup_capex_share = int(
            (startup_capex / startup_total * ONE_HUNDRED).to_integral_value(
                rounding=ROUND_HALF_UP
            )
        )
        startup_other_share = 100 - startup_capex_share

    health_monthly = (
        planned_revenue
        if planned_revenue is not None
        else actual_months[-1].revenue
        if actual_months
        else None
    )
    if monthly_burn is None:
        monthly_costs = (
            planned_expenses
            if planned_expenses is not None
            else actual_months[-1].expenses
            if actual_months
            else None
        )
        if monthly_costs is not None and health_monthly is not None:
            monthly_burn = max(monthly_costs - health_monthly, ZERO)
    if annual_debt_service is None and loan_principal == ZERO:
        annual_debt_service = ZERO

    health_missing_fields = []
    if cash_balance is None:
        health_missing_fields.append("cash_balance")
    if monthly_burn is None:
        health_missing_fields.append("monthly_burn")
    if health_monthly is None:
        health_missing_fields.append("monthly_revenue")
    if (
        monthly_cost_of_goods is None
        or health_monthly is None
        or monthly_cost_of_goods > health_monthly
    ):
        health_missing_fields.append("gross_profit")
    if monthly_fixed_costs is None:
        health_missing_fields.append("monthly_fixed_costs")
    if annual_operating_cash_flow is None:
        health_missing_fields.append("annual_operating_cash_flow")
    if annual_debt_service is None:
        health_missing_fields.append("annual_debt_service")
    if monthly_payroll is None:
        health_missing_fields.append("monthly_payroll")
    if monthly_rent is None:
        health_missing_fields.append("monthly_rent")

    health_result = None
    if not health_missing_fields:
        health_result = calculate_health_check(
            HealthCheckInput(
                cash_balance=cash_balance,
                monthly_burn=monthly_burn,
                monthly_revenue=health_monthly,
                gross_profit=health_monthly - monthly_cost_of_goods,
                monthly_fixed_costs=monthly_fixed_costs,
                annual_operating_cash_flow=annual_operating_cash_flow,
                annual_debt_service=annual_debt_service,
                monthly_payroll=monthly_payroll,
                monthly_rent=monthly_rent,
                sector_id=data.sector_id,
                break_even_revenue=break_even,
            )
        )

    missing_fields: list[str] = []
    if not actual_months:
        missing_fields.extend(["actual_income", "actual_expenses"])
    if forecast is None:
        missing_fields.append("revenue_forecast")
    if revenue_growth is None:
        missing_fields.append("revenue_growth")
    if break_even is None:
        missing_fields.append("break_even")
    if startup_total is None:
        missing_fields.append("startup_budget")
    if startup_capex is None or startup_other is None:
        missing_fields.append("startup_budget_split")
    if loan_principal is None:
        missing_fields.append("loan_data")
    if market_size is None:
        missing_fields.append("market_size")
    if health_result is None:
        missing_fields.extend(["health_score", "risk_assessment"])

    return BusinessDashboardResult(
        actual_start_month=actual_start_month,
        actual_end_date=data.as_of.isoformat(),
        actual_revenue=actual_revenue,
        actual_expenses=actual_expenses,
        actual_profit=actual_profit,
        actual_months=actual_months,
        forecast_months=forecast,
        forecast_chart_points=forecast_chart_points,
        actual_bars=actual_bars,
        forecast_source=forecast_source,
        revenue_growth_percent=revenue_growth,
        break_even_revenue=break_even,
        startup_total=startup_total,
        startup_capex=startup_capex,
        startup_other=startup_other,
        startup_capex_share_percent=startup_capex_share,
        startup_other_share_percent=startup_other_share,
        loan_principal=loan_principal,
        loan_monthly_payment=loan_payment,
        annual_debt_service=annual_debt_service,
        market_size=market_size,
        health_score=health_result.overall_score if health_result else None,
        health_status=health_result.status if health_result else None,
        health_benchmark_verified=(
            health_result.benchmark_verified if health_result else None
        ),
        health_benchmark_source=(
            health_result.benchmark_source if health_result else None
        ),
        health_ring_dash_offset_percent=(
            100
            - int(health_result.overall_score.to_integral_value(rounding=ROUND_HALF_UP))
            if health_result
            else None
        ),
        health_missing_fields=tuple(health_missing_fields),
        missing_fields=tuple(dict.fromkeys(missing_fields)),
        formulas={
            "actuals": (
                "revenue = sum(income entries); expenses = sum(expense entries); "
                "profit = revenue - expenses"
            ),
            "forecast": "each forecast month repeats the latest saved-plan baseline, or the latest recorded month; no growth is assumed",
            "growth": "((latest recorded month revenue - prior consecutive month revenue) / prior month revenue) * 100",
            "break_even": "provided by the saved plan's finance-engine calculation",
            "startup_budget": "saved-plan total, capex, and other startup inputs; other = total - capex when supplied",
            "loan": "saved-plan principal and payment calculations",
            "health": "health score is shown only when all required user inputs are present; see finance_engine.health_check",
            "chart_scaling": "visual chart heights and shares are normalized in the finance engine; they do not alter the underlying amounts",
        },
    )


def calculate_dashboard_comparison(
    items: tuple[DashboardComparisonInput, ...],
) -> tuple[DashboardComparison, ...]:
    if not isinstance(items, tuple):
        raise TypeError("items must be a tuple")
    values = tuple(
        _validate_amount(item.actual_revenue, "actual_revenue")
        for item in items
    )
    maximum = max((value for value in values if value is not None), default=ZERO)
    return tuple(
        DashboardComparison(
            business_id=item.business_id,
            business_name=item.business_name,
            actual_revenue=value,
            width_percent=(
                int(
                    (value / maximum * ONE_HUNDRED).to_integral_value(
                        rounding=ROUND_HALF_UP
                    )
                )
                if value is not None and maximum > ZERO
                else 0
            ),
        )
        for item, value in zip(items, values, strict=True)
    )


__all__ = [
    "BusinessDashboardInput",
    "BusinessDashboardResult",
    "DashboardActualBars",
    "DashboardChartPoint",
    "DashboardComparison",
    "DashboardComparisonInput",
    "DashboardLedgerEntry",
    "DashboardMonth",
    "calculate_business_dashboard",
]
