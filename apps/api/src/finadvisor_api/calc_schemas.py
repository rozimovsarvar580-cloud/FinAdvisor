from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal, TypeAlias

from pydantic import AliasChoices, BaseModel, BeforeValidator, ConfigDict, Field


def _parse_decimal_string(value: object) -> Decimal:
    if not isinstance(value, str):
        raise ValueError("Decimal values must be provided as strings")  # noqa: TRY004
    try:
        amount = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("Value must be a valid decimal string") from error
    if not amount.is_finite():
        raise ValueError("Decimal values must be finite")
    return amount


DecimalString: TypeAlias = Annotated[Decimal, BeforeValidator(_parse_decimal_string)]
NonNegativeDecimal: TypeAlias = Annotated[DecimalString, Field(ge=0)]
PercentDecimal: TypeAlias = Annotated[DecimalString, Field(ge=0, lt=100)]
SignedDecimal: TypeAlias = DecimalString


class StrictInput(BaseModel):
    model_config = ConfigDict(strict=True, str_strip_whitespace=True)


class LoanInput(StrictInput):
    principal: NonNegativeDecimal
    annual_interest_rate_percent: NonNegativeDecimal
    term_months: int = Field(gt=0, le=600)


class CapexItemInput(StrictInput):
    name: str = Field(min_length=1, max_length=200)
    quantity: NonNegativeDecimal
    unit_cost: NonNegativeDecimal


class CapexInput(StrictInput):
    items: list[CapexItemInput] = Field(max_length=500)


class StaffPositionInput(StrictInput):
    role: str = Field(min_length=1, max_length=200)
    employee_count: int = Field(ge=0, le=100_000)
    monthly_salary: NonNegativeDecimal


class PayrollInput(StrictInput):
    positions: list[StaffPositionInput] = Field(max_length=500)


class StartupCostItemInput(StrictInput):
    category: Literal[
        "rent_deposit",
        "renovation",
        "kitchen_equipment",
        "furniture",
        "licenses",
        "initial_stock",
        "marketing",
        "reserve",
    ]
    name: str = Field(min_length=1, max_length=200)
    quantity: NonNegativeDecimal
    unit_cost: NonNegativeDecimal


class StartupCostInput(StrictInput):
    items: list[StartupCostItemInput] = Field(max_length=500)


class LoanAffordabilityInput(StrictInput):
    method: Literal["annuity", "differential"]
    monthly_available_cash: SignedDecimal
    principal: NonNegativeDecimal
    annual_interest_rate_percent: NonNegativeDecimal
    term_months: int = Field(gt=0, le=600)


class RevenueProjectionInput(StrictInput):
    daily_revenue: NonNegativeDecimal
    monthly_fixed_costs: NonNegativeDecimal
    variable_cost_ratio_percent: PercentDecimal
    operating_days_per_week: int = Field(ge=1, le=7)
    operating_days_per_month: int = Field(ge=1, le=31)
    operating_days_per_year: int = Field(ge=1, le=366)
    target_monthly_profit: SignedDecimal
    revenue_sensitivity_percentages: list[SignedDecimal] = Field(max_length=20)
    variable_cost_sensitivity_points: list[SignedDecimal] = Field(max_length=20)


class TaxComparisonInput(StrictInput):
    annual_revenue: NonNegativeDecimal
    annual_expenses: NonNegativeDecimal


class BreakEvenInput(StrictInput):
    fixed_costs: NonNegativeDecimal
    variable_cost_ratio_percent: PercentDecimal


class PaybackInput(StrictInput):
    initial_investment: NonNegativeDecimal
    monthly_net_cash_flow: SignedDecimal


class DscrInput(StrictInput):
    annual_operating_cash_flow: SignedDecimal
    annual_debt_service: NonNegativeDecimal


class ReverseRevenueInput(StrictInput):
    target_profit: SignedDecimal
    fixed_costs: NonNegativeDecimal
    variable_cost_ratio_percent: PercentDecimal


class HealthCheckInput(StrictInput):
    sector_id: str = "restaurant_cafe"
    locale: Literal["uz", "ru", "en"] = "en"
    cash_balance: NonNegativeDecimal = Field(validation_alias=AliasChoices("cash_balance", "cash"))
    monthly_burn: NonNegativeDecimal = Field(
        validation_alias=AliasChoices("monthly_burn", "monthly_cash_outflow", "monthly_expenses")
    )
    monthly_revenue: NonNegativeDecimal = Field(
        validation_alias=AliasChoices("monthly_revenue", "revenue")
    )
    gross_profit: NonNegativeDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("gross_profit", "monthly_gross_profit"),
    )
    cost_of_goods_sold: NonNegativeDecimal = Field(
        default=0,
        validation_alias=AliasChoices("cost_of_goods_sold", "cogs"),
    )
    monthly_fixed_costs: NonNegativeDecimal = Field(
        validation_alias=AliasChoices(
            "monthly_fixed_costs",
            "fixed_monthly_costs",
            "fixed_costs",
        )
    )
    annual_operating_cash_flow: SignedDecimal = Field(
        validation_alias=AliasChoices(
            "annual_operating_cash_flow",
            "operating_cash_flow",
            "annual_cash_flow",
        )
    )
    annual_debt_service: NonNegativeDecimal = Field(
        validation_alias=AliasChoices("annual_debt_service", "debt_service")
    )
    monthly_payroll: NonNegativeDecimal = Field(
        validation_alias=AliasChoices("monthly_payroll", "payroll")
    )
    monthly_rent: NonNegativeDecimal = Field(validation_alias=AliasChoices("monthly_rent", "rent"))
    break_even_revenue: NonNegativeDecimal | None = Field(
        default=None,
        validation_alias=AliasChoices("break_even_revenue", "break_even"),
    )


class ExplanationResponse(BaseModel):
    formula: str
    inputs: dict[str, str]


class CalculationExplanationInput(StrictInput):
    formula: str = Field(min_length=1, max_length=2000)
    inputs: dict[str, str] = Field(max_length=32)
    locale: Literal["uz", "ru", "en"]


class LoanPaymentResponse(BaseModel):
    month: int
    payment: str
    principal: str
    interest: str
    remaining_balance: str


class LoanResultResponse(BaseModel):
    method: Literal["annuity", "differential"]
    principal: str
    annual_interest_rate_percent: str
    term_months: int
    first_payment: str
    total_payment: str
    total_interest: str
    payments: list[LoanPaymentResponse]


class AnnuityResponse(BaseModel):
    calculation_type: Literal["annuity"]
    result: LoanResultResponse
    explanation: ExplanationResponse


class DifferentialResponse(BaseModel):
    calculation_type: Literal["differential"]
    result: LoanResultResponse
    explanation: ExplanationResponse


class CapexLineResponse(BaseModel):
    name: str
    quantity: str
    unit_cost: str
    total_cost: str


class CapexResultResponse(BaseModel):
    items: list[CapexLineResponse]
    total_cost: str


class CapexResponse(BaseModel):
    calculation_type: Literal["capex"]
    result: CapexResultResponse
    explanation: ExplanationResponse


class PayrollPositionResponse(BaseModel):
    role: str
    employee_count: int
    monthly_salary: str
    monthly_payroll: str


class PayrollContributionResponse(BaseModel):
    key: str
    rate: str | None
    monthly_amount: str | None
    annual_amount: str | None
    source_url: str
    effective_date: str
    verified: bool


class PayrollResultResponse(BaseModel):
    employee_count: int
    monthly_payroll: str
    annual_payroll: str
    employer_contributions: list[PayrollContributionResponse]
    monthly_employer_contributions: str | None
    annual_employer_contributions: str | None
    monthly_total_employer_cost: str | None
    annual_total_employer_cost: str | None
    contributions_complete: bool
    contributions_verified: bool
    positions: list[PayrollPositionResponse]


class PayrollResponse(BaseModel):
    calculation_type: Literal["payroll"]
    result: PayrollResultResponse
    explanation: ExplanationResponse


class TaxRegimeResponse(BaseModel):
    regime: str
    taxable_base: str
    rate: str
    tax_amount: str
    profit_after_tax: str
    source_article: str
    source_name: str
    source_url: str
    effective_from: str
    published_at: str
    eligibility_note: str
    verified: bool
    verified_by: str | None


class TaxRuleProvenanceResponse(BaseModel):
    key: str
    rate: str | None
    source_url: str
    effective_date: str
    verified: bool
    verified_by: str | None


class TaxRulesResponse(BaseModel):
    source_name: str
    rules: list[TaxRuleProvenanceResponse]


class TaxResultResponse(BaseModel):
    annual_revenue: str
    annual_expenses: str
    pretax_profit: str
    regimes: list[TaxRegimeResponse]


class TaxResponse(BaseModel):
    calculation_type: Literal["tax-comparison"]
    result: TaxResultResponse
    explanation: ExplanationResponse


class BreakEvenResultResponse(BaseModel):
    break_even_revenue: str
    contribution_margin_ratio: str


class BreakEvenResponse(BaseModel):
    calculation_type: Literal["break-even"]
    result: BreakEvenResultResponse
    explanation: ExplanationResponse


class PaybackResultResponse(BaseModel):
    months_to_payback: str | None


class PaybackResponse(BaseModel):
    calculation_type: Literal["payback"]
    result: PaybackResultResponse
    explanation: ExplanationResponse


class DscrResultResponse(BaseModel):
    dscr: str


class DscrResponse(BaseModel):
    calculation_type: Literal["dscr"]
    result: DscrResultResponse
    explanation: ExplanationResponse


class ReverseRevenueResultResponse(BaseModel):
    required_revenue: str
    contribution_margin_ratio: str


class ReverseRevenueResponse(BaseModel):
    calculation_type: Literal["reverse-revenue"]
    result: ReverseRevenueResultResponse
    explanation: ExplanationResponse


class StartupCostItemResponse(BaseModel):
    category: str
    name: str
    quantity: str
    unit_cost: str
    total_cost: str


class StartupCostResultResponse(BaseModel):
    items: list[StartupCostItemResponse]
    category_totals: dict[str, str]
    total_cost: str


class StartupCostResponse(BaseModel):
    calculation_type: Literal["startup-cost"]
    result: StartupCostResultResponse
    explanation: ExplanationResponse


class LoanAffordabilityResultResponse(BaseModel):
    affordable: bool
    monthly_available_cash: str
    maximum_monthly_payment: str
    minimum_monthly_surplus: str
    schedule: LoanResultResponse


class LoanAffordabilityResponse(BaseModel):
    calculation_type: Literal["loan-affordability"]
    result: LoanAffordabilityResultResponse
    explanation: ExplanationResponse


class PeriodProjectionResponse(BaseModel):
    operating_days: int
    revenue: str
    variable_costs: str
    fixed_costs: str
    operating_profit: str


class SensitivityScenarioResponse(BaseModel):
    revenue_change_percent: str
    variable_cost_change_points: str
    projected_monthly_profit: str


class RevenueProjectionResultResponse(BaseModel):
    daily: PeriodProjectionResponse
    weekly: PeriodProjectionResponse
    monthly: PeriodProjectionResponse
    yearly: PeriodProjectionResponse
    break_even_revenue_monthly: str
    target_revenue_monthly: str
    sensitivity: list[SensitivityScenarioResponse]


class RevenueProjectionResponse(BaseModel):
    calculation_type: Literal["revenue-projection"]
    result: RevenueProjectionResultResponse
    explanation: ExplanationResponse


<<<<<<< HEAD
=======
class HealthMetricResponse(BaseModel):
    key: str
    value: str
    unit: str
    score: str
    status: str
    benchmark_low: str | None
    benchmark_high: str | None
    verified: bool


class HealthCheckResultResponse(BaseModel):
    sector_id: str
    overall_score: str
    status: str
    liquidity_runway_months: str
    gross_margin_percent: str
    break_even_buffer_percent: str
    dscr: str
    payroll_ratio_percent: str
    rent_ratio_percent: str
    metrics: list[HealthMetricResponse]
    benchmark_source: str
    benchmark_verified: bool


class HealthCheckResponse(BaseModel):
    calculation_type: Literal["health-check"]
    result: HealthCheckResultResponse
    explanation: ExplanationResponse
    ai_explanation: str


class PricingMarginInput(StrictInput):
    selling_price: NonNegativeDecimal = Field(
        validation_alias=AliasChoices("selling_price", "price", "current_price")
    )
    variable_cost_per_unit: NonNegativeDecimal = Field(
        validation_alias=AliasChoices(
            "variable_cost_per_unit",
            "variable_cost",
            "unit_cost",
        )
    )
    fixed_costs: NonNegativeDecimal = Field(default=0)
    units: NonNegativeDecimal = Field(
        default=0,
        validation_alias=AliasChoices("units", "units_sold", "expected_units"),
    )
    proposed_price: NonNegativeDecimal | None = Field(default=None)
    target_profit: SignedDecimal = Field(default=0)


class ProductMarginResultResponse(BaseModel):
    selling_price: str
    variable_cost_per_unit: str
    contribution_margin: str
    margin_percent: str
    markup_percent: str


class PriceChangeWhatIfResultResponse(BaseModel):
    current_price: str
    proposed_price: str
    variable_cost_per_unit: str
    fixed_costs: str
    units: str
    current_profit: str
    proposed_profit: str
    profit_change: str


class BreakEvenVolumeResultResponse(BaseModel):
    break_even_units: str
    break_even_revenue: str
    contribution_margin_per_unit: str


class MinimumViablePriceResultResponse(BaseModel):
    minimum_viable_price: str
    variable_cost_per_unit: str
    fixed_cost_per_unit: str
    target_profit_per_unit: str


class PricingMarginResultResponse(BaseModel):
    product_margin: ProductMarginResultResponse
    price_change: PriceChangeWhatIfResultResponse
    break_even_volume: BreakEvenVolumeResultResponse
    minimum_viable_price: MinimumViablePriceResultResponse


class PricingMarginResponse(BaseModel):
    calculation_type: Literal["pricing-margin"]
    result: PricingMarginResultResponse
    explanation: ExplanationResponse


>>>>>>> loop/work
CalculationResponse: TypeAlias = Annotated[
    AnnuityResponse
    | DifferentialResponse
    | CapexResponse
    | PayrollResponse
    | TaxResponse
    | BreakEvenResponse
    | PaybackResponse
    | DscrResponse
    | ReverseRevenueResponse
    | StartupCostResponse
    | LoanAffordabilityResponse
<<<<<<< HEAD
    | RevenueProjectionResponse,
=======
    | RevenueProjectionResponse
    | HealthCheckResponse
    | PricingMarginResponse,
>>>>>>> loop/work
    Field(discriminator="calculation_type"),
]
