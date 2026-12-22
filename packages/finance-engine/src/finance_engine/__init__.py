"""Financial calculation primitives for FinAdvisor."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .admin_metrics import (
    RecurringRevenueMinor,
    calculate_cancellation_rate_percent,
    normalize_recurring_revenue_minor,
    sum_decimal_amounts,
    sum_minor_units,
)
from .business_dashboard import (
    BusinessDashboardInput,
    BusinessDashboardResult,
    DashboardActualBars,
    DashboardChartPoint,
    DashboardComparison,
    DashboardComparisonInput,
    DashboardLedgerEntry,
    DashboardMonth,
    calculate_business_dashboard,
    calculate_dashboard_comparison,
)
from .capex import CapexInput, CapexItem, CapexResult, calculate_capex
from .cashflow_forecast import (
    BudgetVsActualInput,
    BudgetVsActualResult,
    CashFlowForecastInput,
    CashFlowForecastResult,
    CashFlowScenario,
    CashFlowWeek,
    calculate_13_week_cashflow_forecast,
    calculate_budget_vs_actual,
    calculate_cashflow_forecast,
)
from .financial_advice import (
    FinancialAdviceAction,
    FinancialManagementAdviceInput,
    FinancialManagementAdviceResult,
    calculate_financial_management_advice,
    load_tax_calendar,
)
from .health_check import (
    HealthCheckInput,
    HealthCheckResult,
    HealthMetric,
    calculate_health_check,
    load_health_benchmarks,
)
from .marketing_budget import (
    MarketingBudgetSplit,
    MarketingChannelAllocation,
    MarketingChannelInput,
    calculate_marketing_budget_split,
)
from .metrics import (
    BreakEvenInput,
    BreakEvenResult,
    PaybackInput,
    PaybackResult,
    calculate_break_even,
    calculate_payback,
)
from .money import (
    decimal_amount_to_string,
    decimal_to_minor_units,
    usd_price_to_minor_units,
)
from .multi_sector_model import (
    BreakEvenAnalysis,
    CapacityUtilizationRevenue,
    CapitalExpense,
    CostOfGoods,
    HeadcountCost,
    HourlyServiceRevenue,
    LoanRequest,
    MonthlyCashFlow,
    MonthlyProfitAndLoss,
    MultiSectorModelInput,
    MultiSectorModelResult,
    OperatingExpense,
    ProjectBasedRevenue,
    RecurringRevenue,
    UnitSalesRevenue,
    calculate_multi_sector_model,
)
from .pricing_margin import (
    BreakEvenVolumeInput,
    BreakEvenVolumeResult,
    MinimumViablePriceInput,
    MinimumViablePriceResult,
    PriceChangeWhatIfInput,
    PriceChangeWhatIfResult,
    ProductMarginInput,
    ProductMarginResult,
    calculate_break_even_volume,
    calculate_minimum_viable_price,
    calculate_price_change_what_if,
    calculate_product_margin,
)
from .projections import (
    PeriodProjection,
    RevenueProjectionInput,
    RevenueProjectionResult,
    SensitivityScenario,
    calculate_revenue_projection,
)
from .revenue_profit import (
    RevenueProfitInput,
    RevenueProfitResult,
    RevenueStream,
    calculate_revenue_profit,
)
from .sectors import (
    REQUIRED_SECTOR_IDS,
    SectorDefinition,
    load_sectors,
)
from .startup_cost import (
    STARTUP_COST_CATEGORIES,
    StartupCostCategory,
    StartupCostEstimate,
    StartupCostItem,
    StartupCostLine,
    estimate_startup_cost,
)

CommissionTier = Literal["first_100m", "next_900m", "above_1b"]


@dataclass(frozen=True)
class CommissionBand:
    tier: CommissionTier
    revenue_portion: Decimal
    rate: Decimal
    commission: Decimal


@dataclass(frozen=True)
class CommissionResult:
    annual_revenue: Decimal
    total_commission: Decimal
    bands: tuple[CommissionBand, ...]


def calculate_progressive_commission(annual_revenue: Decimal) -> CommissionResult:
    if not annual_revenue.is_finite() or annual_revenue < 0:
        raise ValueError("Annual revenue must be a finite, non-negative amount")

    first_limit = Decimal(100000000)
    second_limit = Decimal(1000000000)
    tier_rules: tuple[tuple[CommissionTier, Decimal, Decimal | None, Decimal], ...] = (
        ("first_100m", Decimal(0), first_limit, Decimal("0.04")),
        ("next_900m", first_limit, second_limit, Decimal("0.02")),
        ("above_1b", second_limit, None, Decimal("0.01")),
    )

    bands_list: list[CommissionBand] = []
    for tier, lower_bound, upper_bound, rate in tier_rules:
        if annual_revenue <= lower_bound:
            revenue_portion = Decimal(0)
        elif upper_bound is None:
            revenue_portion = annual_revenue - lower_bound
        else:
            revenue_portion = min(annual_revenue, upper_bound) - lower_bound
        bands_list.append(
            CommissionBand(
                tier=tier,
                revenue_portion=revenue_portion,
                rate=rate,
                commission=revenue_portion * rate,
            )
        )
    bands = tuple(bands_list)

    return CommissionResult(
        annual_revenue=annual_revenue,
        total_commission=sum(
            (band.commission for band in bands),
            start=Decimal(0),
        ),
        bands=bands,
    )


__all__ = [
    "REQUIRED_SECTOR_IDS",
    "STARTUP_COST_CATEGORIES",
    "BreakEvenAnalysis",
    "BreakEvenInput",
    "BreakEvenResult",
    "BreakEvenVolumeInput",
    "BreakEvenVolumeResult",
    "BudgetVsActualInput",
    "BudgetVsActualResult",
    "BusinessDashboardInput",
    "BusinessDashboardResult",
    "CapacityUtilizationRevenue",
    "CapexInput",
    "CapexItem",
    "CapexResult",
    "CapitalExpense",
    "CashFlowForecastInput",
    "CashFlowForecastResult",
    "CashFlowScenario",
    "CashFlowWeek",
    "CommissionBand",
    "CommissionResult",
    "CommissionTier",
    "CostOfGoods",
    "DashboardActualBars",
    "DashboardChartPoint",
    "DashboardComparison",
    "DashboardComparisonInput",
    "DashboardLedgerEntry",
    "DashboardMonth",
    "FinancialAdviceAction",
    "FinancialManagementAdviceInput",
    "FinancialManagementAdviceResult",
    "HeadcountCost",
    "HealthCheckInput",
    "HealthCheckResult",
    "HealthMetric",
    "HourlyServiceRevenue",
    "LoanRequest",
    "MarketingBudgetSplit",
    "MarketingChannelAllocation",
    "MarketingChannelInput",
    "MinimumViablePriceInput",
    "MinimumViablePriceResult",
    "MonthlyCashFlow",
    "MonthlyProfitAndLoss",
    "MultiSectorModelInput",
    "MultiSectorModelResult",
    "OperatingExpense",
    "PaybackInput",
    "PaybackResult",
    "PeriodProjection",
    "PriceChangeWhatIfInput",
    "PriceChangeWhatIfResult",
    "ProductMarginInput",
    "ProductMarginResult",
    "ProjectBasedRevenue",
    "RecurringRevenue",
    "RecurringRevenueMinor",
    "RevenueProfitInput",
    "RevenueProfitResult",
    "RevenueProjectionInput",
    "RevenueProjectionResult",
    "RevenueStream",
    "SectorDefinition",
    "SensitivityScenario",
    "StartupCostCategory",
    "StartupCostEstimate",
    "StartupCostItem",
    "StartupCostLine",
    "UnitSalesRevenue",
    "calculate_13_week_cashflow_forecast",
    "calculate_break_even",
    "calculate_break_even_volume",
    "calculate_budget_vs_actual",
    "calculate_business_dashboard",
    "calculate_cancellation_rate_percent",
    "calculate_capex",
    "calculate_cashflow_forecast",
    "calculate_dashboard_comparison",
    "calculate_financial_management_advice",
    "calculate_health_check",
    "calculate_marketing_budget_split",
    "calculate_minimum_viable_price",
    "calculate_multi_sector_model",
    "calculate_payback",
    "calculate_price_change_what_if",
    "calculate_product_margin",
    "calculate_progressive_commission",
    "calculate_revenue_profit",
    "calculate_revenue_projection",
    "decimal_amount_to_string",
    "decimal_to_minor_units",
    "estimate_startup_cost",
    "load_health_benchmarks",
    "load_sectors",
    "load_tax_calendar",
    "normalize_recurring_revenue_minor",
    "sum_decimal_amounts",
    "sum_minor_units",
    "usd_price_to_minor_units",
]
