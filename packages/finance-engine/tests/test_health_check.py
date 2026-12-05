from decimal import Decimal

import pytest

from finance_engine.health_check import (
    HealthCheckInput,
    calculate_health_check,
    load_health_benchmarks,
)


def test_health_check_scores_all_six_metrics_with_decimal_math() -> None:
    result = calculate_health_check(
        HealthCheckInput(
            sector_id="restaurant_cafe",
            cash_balance=Decimal(600),
            monthly_burn=Decimal(100),
            monthly_revenue=Decimal(1000),
            gross_profit=Decimal(400),
            monthly_fixed_costs=Decimal(200),
            annual_operating_cash_flow=Decimal(120),
            annual_debt_service=Decimal(100),
            monthly_payroll=Decimal(200),
            monthly_rent=Decimal(100),
        )
    )

    assert result.liquidity_runway_months == Decimal("6.00")
    assert result.gross_margin_percent == Decimal("40.00")
    assert result.break_even_buffer_percent == Decimal("50.00")
    assert result.dscr == Decimal("1.20")
    assert result.payroll_ratio_percent == Decimal("20.00")
    assert result.rent_ratio_percent == Decimal("10.00")
    assert len(result.metrics) == 6
    assert result.overall_score == Decimal("95.83")


def test_health_check_handles_no_debt_and_negative_cash_flow() -> None:
    no_debt = calculate_health_check(
        HealthCheckInput(
            cash_balance=Decimal(30),
            monthly_burn=Decimal(10),
            monthly_revenue=Decimal(100),
            gross_profit=Decimal(20),
            monthly_fixed_costs=Decimal(30),
            annual_operating_cash_flow=Decimal(-10),
            annual_debt_service=Decimal(0),
            monthly_payroll=Decimal(50),
            monthly_rent=Decimal(20),
        )
    )
    assert no_debt.dscr == Decimal(999)

    negative = calculate_health_check(
        HealthCheckInput(
            cash_balance=Decimal(10),
            monthly_burn=Decimal(100),
            monthly_revenue=Decimal(100),
            gross_profit=Decimal(10),
            monthly_fixed_costs=Decimal(100),
            annual_operating_cash_flow=Decimal(-50),
            annual_debt_service=Decimal(100),
            monthly_payroll=Decimal(50),
            monthly_rent=Decimal(30),
        )
    )
    assert negative.status in {"weak", "watch"}
    assert negative.dscr == Decimal("-0.50")


def test_health_check_rejects_invalid_money_inputs() -> None:
    with pytest.raises(ValueError):
        calculate_health_check(
            HealthCheckInput(
                cash_balance=Decimal(-1),
                monthly_burn=Decimal(100),
                monthly_revenue=Decimal(100),
                gross_profit=Decimal(10),
                monthly_fixed_costs=Decimal(100),
                annual_operating_cash_flow=Decimal(100),
                annual_debt_service=Decimal(100),
                monthly_payroll=Decimal(10),
                monthly_rent=Decimal(10),
            )
        )


def test_benchmarks_are_placeholder_and_unverified() -> None:
    benchmarks = load_health_benchmarks()
    assert benchmarks["verified"] is False
    assert "TODO(VERIFY)" in str(benchmarks["source_url"])
