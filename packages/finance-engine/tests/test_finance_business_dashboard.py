from datetime import date
from decimal import Decimal

from finance_engine.business_dashboard import (
    BusinessDashboardInput,
    DashboardComparisonInput,
    DashboardLedgerEntry,
    calculate_business_dashboard,
    calculate_dashboard_comparison,
)


def test_dashboard_projects_only_from_recorded_or_saved_data() -> None:
    result = calculate_business_dashboard(
        BusinessDashboardInput(
            as_of=date(2026, 3, 15),
            ledger_entries=(
                DashboardLedgerEntry(
                    date(2026, 2, 10), "income", Decimal(1000)
                ),
                DashboardLedgerEntry(
                    date(2026, 2, 11), "expense", Decimal(600)
                ),
                DashboardLedgerEntry(
                    date(2026, 3, 10), "income", Decimal(1500)
                ),
                DashboardLedgerEntry(
                    date(2026, 3, 11), "expense", Decimal(900)
                ),
            ),
            planned_monthly_revenue=Decimal(5000),
            planned_monthly_profit=Decimal(1000),
            break_even_revenue=Decimal(3000),
            startup_total=Decimal(10000),
            startup_capex=Decimal(7000),
            startup_other=Decimal(3000),
        )
    )

    assert result.actual_revenue == Decimal("2500.00")
    assert result.actual_expenses == Decimal("1500.00")
    assert result.actual_profit == Decimal("1000.00")
    assert result.revenue_growth_percent == Decimal("50.00")
    assert result.forecast_source == "saved_plan"
    assert result.forecast_months is not None
    assert len(result.forecast_months) == 12
    assert result.forecast_months[0].month == "2026-04"
    assert result.forecast_months[0].expenses == Decimal("4000.00")
    assert result.forecast_months[0].profit == Decimal("1000.00")
    assert result.startup_capex_share_percent == 70
    assert result.startup_other_share_percent == 30
    assert result.actual_bars[-1].revenue_height == 100


def test_comparison_chart_scaling_preserves_missing_data() -> None:
    comparison = calculate_dashboard_comparison(
        (
            DashboardComparisonInput(
                "first", "First business", Decimal(2000)
            ),
            DashboardComparisonInput("second", "Second business", None),
        )
    )

    assert comparison[0].width_percent == 100
    assert comparison[1].actual_revenue is None
    assert comparison[1].width_percent == 0


def test_dashboard_empty_state_does_not_invent_financial_values() -> None:
    result = calculate_business_dashboard(
        BusinessDashboardInput(as_of=date(2026, 3, 15), ledger_entries=())
    )

    assert result.actual_revenue is None
    assert result.actual_expenses is None
    assert result.actual_profit is None
    assert result.forecast_months is None
    assert result.break_even_revenue is None
    assert "actual_income" in result.missing_fields
    assert "revenue_forecast" in result.missing_fields
    assert "market_size" in result.missing_fields


def test_health_score_is_only_calculated_from_complete_inputs() -> None:
    result = calculate_business_dashboard(
        BusinessDashboardInput(
            as_of=date(2026, 3, 15),
            ledger_entries=(),
            planned_monthly_revenue=Decimal(5000),
            planned_monthly_expenses=Decimal(4000),
            break_even_revenue=Decimal(3000),
            annual_debt_service=Decimal(0),
            cash_balance=Decimal(15000),
            monthly_cost_of_goods=Decimal(2000),
            monthly_fixed_costs=Decimal(3000),
            annual_operating_cash_flow=Decimal(12000),
            monthly_payroll=Decimal(1000),
            monthly_rent=Decimal(500),
        )
    )

    assert result.health_score is not None
    assert result.health_status in {"strong", "watch", "weak"}
    assert result.health_missing_fields == ()
    assert result.health_ring_dash_offset_percent is not None
    assert "health_score" not in result.missing_fields
