from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from finadvisor_api.calc_schemas import (
    CapexItemInput,
    NonNegativeDecimal,
    PercentDecimal,
    SignedDecimal,
    StaffPositionInput,
    StrictInput,
)

ClarificationText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2_000),
]


class PlanGenerateRequest(StrictInput):
    locale: Literal["uz", "ru", "en"]
    business_id: str | None = Field(default=None, min_length=1, max_length=36)
    sector_id: str = Field(default="restaurant_cafe", min_length=1, max_length=64)
    inputs: dict[str, object] = Field(default_factory=dict)
    business_name: str = Field(min_length=1, max_length=200)
    restaurant_format: Literal["cafe", "family", "fast_casual", "fine_dining"]
    location: str = Field(min_length=1, max_length=300)
    seats: int = Field(ge=1, le=10_000)
    menu_summary: str = Field(min_length=1, max_length=5_000)
    average_check: NonNegativeDecimal
    daily_customers: int = Field(ge=0, le=100_000)
    operating_days_per_month: int = Field(ge=1, le=31)
    monthly_rent: NonNegativeDecimal
    monthly_utilities: NonNegativeDecimal
    variable_cost_ratio_percent: PercentDecimal
    staff: list[StaffPositionInput] = Field(max_length=100)
    equipment: list[CapexItemInput] = Field(max_length=200)
    other_startup_cost: NonNegativeDecimal
    loan_amount: NonNegativeDecimal
    annual_interest_rate_percent: NonNegativeDecimal
    loan_term_months: int = Field(ge=0, le=600)
    target_monthly_profit: SignedDecimal


class PlanSection(StrictInput):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=10_000)


class GeneratedPlanContent(StrictInput):
    summary: str = Field(min_length=1, max_length=5_000)
    sections: list[PlanSection] = Field(min_length=1, max_length=20)


class PlanCalculations(StrictInput):
    monthly_revenue: str
    monthly_payroll: str
    startup_capex: str
    total_startup_cost: str
    monthly_fixed_costs: str
    monthly_variable_cost: str
    monthly_operating_profit: str
    annual_operating_profit: str
    break_even_revenue: str
    target_monthly_revenue: str
    loan_first_payment: str | None
    loan_total_payment: str | None
    loan_total_interest: str | None
    loan_term_months: int | None
    annual_debt_service: str | None
    dscr: str | None


class PlanGenerateResponse(StrictInput):
    summary: str
    sections: list[PlanSection]
    markdown: str
    calculations: PlanCalculations
    assumptions: PlanGenerateRequest
<<<<<<< HEAD
=======


class SectorPlanGenerateRequest(StrictInput):
    locale: Literal["uz", "ru", "en"]
    business_id: str | None = Field(default=None, min_length=1, max_length=36)
    business_name: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=300)
    sector_id: str = Field(min_length=1, max_length=64)
    inputs: dict[str, object] = Field(default_factory=dict)
    clarification_answers: list[ClarificationText] = Field(
        default_factory=list,
        max_length=5,
    )


class SectorPlanCalculations(StrictInput):
    monthly_revenue: str | None
    monthly_cost_of_goods: str | None
    monthly_operating_expenses: str | None
    monthly_payroll: str | None
    monthly_operating_profit: str | None
    annual_operating_profit: str | None
    break_even_revenue: str | None
    formula: str | None


class SectorGeneratedPlanContent(StrictInput):
    summary: str = Field(min_length=1, max_length=5_000)
    sections: list[PlanSection] = Field(min_length=1, max_length=20)
    clarifying_questions: list[ClarificationText] = Field(max_length=5)
    stated_assumptions: list[ClarificationText] = Field(min_length=1, max_length=20)


class SectorPlanGenerateResponse(StrictInput):
    summary: str
    sections: list[PlanSection]
    markdown: str
    calculations: SectorPlanCalculations
    assumptions: SectorPlanGenerateRequest
    clarifying_questions: list[ClarificationText]
    stated_assumptions: list[ClarificationText]
>>>>>>> loop/work


class SavedPlanSummary(StrictInput):
    id: str
    business_id: str | None = None
    business_name: str
    location: str
    sector_id: str
    inputs: dict[str, object]
    created_at: datetime


<<<<<<< HEAD
=======
class SectorPlanCreateRequest(StrictInput):
    business_id: str | None = Field(default=None, min_length=1, max_length=36)
    business_name: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=300)
    sector_id: str = Field(min_length=1, max_length=64)
    inputs: dict[str, object] = Field(default_factory=dict)


class SectorPlanCreateResponse(StrictInput):
    id: str
    business_id: str | None = None
    business_name: str
    location: str
    sector_id: str
    inputs: dict[str, object]
    created_at: datetime


>>>>>>> loop/work
class PlanVersionSnapshot(StrictInput):
    version: int = Field(ge=1)
    created_at: datetime
    summary: str
    sections: list[PlanSection]
    markdown: str


class PlanVersionHistoryResponse(StrictInput):
    current_version: int = Field(ge=1)
    versions: list[PlanVersionSnapshot]
    share_enabled: bool


class PlanShareResponse(StrictInput):
    token: str = Field(min_length=40, max_length=50)


class SavedPlanGenerateResponse(PlanGenerateResponse):
    plan_id: str
<<<<<<< HEAD
    version: int = Field(ge=1)


=======
    business_id: str | None = None
    version: int = Field(ge=1)


class SavedPlanDetailsResponse(StrictInput):
    plan_id: str
    business_id: str | None = None
    business_name: str
    location: str
    sector_id: str
    inputs: dict[str, object]
    created_at: datetime
    generated_plan: SavedPlanGenerateResponse | None


>>>>>>> loop/work
CalculatorType = Literal[
    "annuity",
    "differential",
    "capex",
    "payroll",
    "tax-comparison",
    "break-even",
    "payback",
    "dscr",
    "reverse-revenue",
    "startup-cost",
    "loan-affordability",
    "revenue-projection",
]


class SaveCalculatorRequest(StrictInput):
    calculation_type: CalculatorType
    inputs: dict[str, object]


class SavedCalculatorResult(StrictInput):
    calculation_type: CalculatorType
    saved_at: datetime
    calculation: dict[str, object]


class SaveCalculatorResponse(StrictInput):
    plan_id: str
    result: SavedCalculatorResult


class PublicPlanDetails(StrictInput):
    plan_id: str
    business_name: str
    location: str
    created_at: datetime
    plan: PlanGenerateResponse


class InvestorQuestionAnswer(StrictInput):
    question: str = Field(min_length=1, max_length=2_000)
    answer: str = Field(min_length=1, max_length=5_000)


class InvestorQAContent(StrictInput):
    items: list[InvestorQuestionAnswer] = Field(min_length=5, max_length=10)


class InvestorQAResponse(InvestorQAContent):
    plan_id: str
