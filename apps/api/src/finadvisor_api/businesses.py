from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from finance_engine.business_dashboard import (
    BusinessDashboardInput,
    BusinessDashboardResult,
    DashboardComparisonInput,
    DashboardLedgerEntry,
    DashboardMonth,
    calculate_business_dashboard,
    calculate_dashboard_comparison,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import get_db
from finadvisor_api.models import Business, LedgerEntry, SavedBusinessPlan, User
from finadvisor_api.plan_limits import limits_for_plan
from finadvisor_api.sectors import find_sector

router = APIRouter(prefix="/businesses", tags=["businesses"])


class BusinessCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    sector_id: str = Field(min_length=1, max_length=64)
    stage: Literal["idea", "running"] = "idea"
    short_description: str | None = Field(default=None, max_length=2000)
    location: str = Field(default="", max_length=300)
    currency: str = Field(default="UZS", pattern=r"^[A-Za-z]{3}$")

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class BusinessUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=200)
    sector_id: str | None = Field(default=None, min_length=1, max_length=64)
    stage: Literal["idea", "running"] | None = None
    short_description: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=300)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    sector_id: str
    stage: Literal["idea", "running"]
    short_description: str | None
    location: str
    currency: str
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


def require_owned_business(
    db: Session,
    business_id: str | None,
    owner_id: str,
) -> Business | None:
    if business_id is None:
        return None
    business = db.scalar(
        select(Business).where(
            Business.id == business_id,
            Business.owner_id == owner_id,
            Business.archived_at.is_(None),
        )
    )
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="businesses.business_not_found",
        )
    return business


def _require_owner(user: User) -> None:
    if user.role != "tadbirkor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="businesses.owner_required",
        )


def _get_business(db: Session, business_id: str, owner_id: str) -> Business:
    business = db.scalar(
        select(Business).where(
            Business.id == business_id,
            Business.owner_id == owner_id,
        )
    )
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="businesses.business_not_found",
        )
    return business


def _validate_sector(sector_id: str) -> None:
    if find_sector(sector_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="businesses.invalid_sector",
        )


def _saved_plan_amount(
    containers: tuple[dict[str, object], ...],
    keys: tuple[str, ...],
    *,
    allow_negative: bool = False,
) -> Decimal | None:
    raw = next(
        (
            container[key]
            for container in containers
            for key in keys
            if key in container and container[key] is not None
        ),
        None,
    )
    if raw is None:
        return None
    if isinstance(raw, float):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="businesses.dashboard_plan_data_invalid",
        )
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="businesses.dashboard_plan_data_invalid",
        ) from error
    if not value.is_finite() or (not allow_negative and value < 0):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="businesses.dashboard_plan_data_invalid",
        )
    return value


def _business_dashboard(
    db: Session,
    user: User,
    business: Business,
) -> tuple[dict[str, object], BusinessDashboardResult]:
    entries = db.scalars(
        select(LedgerEntry).where(
            LedgerEntry.owner_id == user.id,
            LedgerEntry.business_id == business.id,
        )
    ).all()
    plan = db.scalar(
        select(SavedBusinessPlan)
        .where(
            SavedBusinessPlan.owner_id == user.id,
            SavedBusinessPlan.business_id == business.id,
        )
        .order_by(SavedBusinessPlan.created_at.desc())
        .limit(1)
    )

    calculations: dict[str, object] = {}
    inputs: dict[str, object] = {}
    request_payload: dict[str, object] = {}
    if plan is not None:
        raw_calculations = plan.generated_plan.get("calculations", {})
        if not isinstance(raw_calculations, dict):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="businesses.dashboard_plan_data_invalid",
            )
        calculations = raw_calculations
        inputs = plan.inputs
        request_payload = plan.request_payload

    containers = (calculations, inputs, request_payload)
    monthly_revenue = _saved_plan_amount(
        containers, ("monthly_revenue", "planned_monthly_revenue")
    )
    monthly_expenses = _saved_plan_amount(
        containers,
        ("monthly_expenses", "monthly_operating_expenses", "planned_monthly_expenses"),
    )
    monthly_profit = _saved_plan_amount(
        containers, ("monthly_operating_profit", "planned_monthly_profit"),
        allow_negative=True,
    )
    input_containers = (inputs, request_payload)
    result = calculate_business_dashboard(
        BusinessDashboardInput(
            as_of=datetime.now(UTC).date(),
            ledger_entries=tuple(
                DashboardLedgerEntry(
                    entry_date=entry.entry_date,
                    category=entry.category,
                    amount=entry.amount,
                )
                for entry in entries
            ),
            planned_monthly_revenue=monthly_revenue,
            planned_monthly_expenses=monthly_expenses,
            planned_monthly_profit=monthly_profit,
            break_even_revenue=_saved_plan_amount(
                containers, ("break_even_revenue", "monthly_break_even_revenue")
            ),
            startup_total=_saved_plan_amount(
                containers, ("total_startup_cost", "startup_total")
            ),
            startup_capex=_saved_plan_amount(
                containers, ("startup_capex", "capex_total")
            ),
            startup_other=_saved_plan_amount(
                input_containers, ("other_startup_cost", "startup_other")
            ),
            loan_principal=_saved_plan_amount(
                input_containers, ("loan_amount", "loan_principal")
            ),
            loan_monthly_payment=_saved_plan_amount(
                containers, ("loan_first_payment", "loan_monthly_payment")
            ),
            annual_debt_service=_saved_plan_amount(
                containers, ("annual_debt_service",)
            ),
            market_size=_saved_plan_amount(
                input_containers, ("market_size", "estimated_market_size")
            ),
            cash_balance=_saved_plan_amount(
                input_containers, ("cash_balance", "opening_cash")
            ),
            monthly_burn=_saved_plan_amount(
                input_containers, ("monthly_burn",)
            ),
            monthly_cost_of_goods=_saved_plan_amount(
                containers, ("monthly_cost_of_goods", "monthly_variable_cost")
            ),
            monthly_fixed_costs=_saved_plan_amount(
                containers, ("monthly_fixed_costs",)
            ),
            annual_operating_cash_flow=_saved_plan_amount(
                containers, ("annual_operating_cash_flow",), allow_negative=True
            ),
            monthly_payroll=_saved_plan_amount(
                containers, ("monthly_payroll",)
            ),
            monthly_rent=_saved_plan_amount(input_containers, ("monthly_rent",)),
            sector_id=business.sector_id,
        )
    )

    def amount(value: Decimal | None) -> str | None:
        return format(value, "f") if value is not None else None

    def month_data(month: DashboardMonth) -> dict[str, str | None]:
        return {
            "month": month.month,
            "revenue": amount(month.revenue),
            "expenses": amount(month.expenses),
            "profit": amount(month.profit),
        }

    forecast_months = (
        [month_data(month) for month in result.forecast_months]
        if result.forecast_months is not None
        else None
    )
    response = {
        "business_id": business.id,
        "business_name": business.name,
        "sector_id": business.sector_id,
        "currency": "UZS",
        "actuals": {
            "start_month": result.actual_start_month,
            "end_date": result.actual_end_date,
            "revenue": amount(result.actual_revenue),
            "expenses": amount(result.actual_expenses),
            "profit": amount(result.actual_profit),
            "months": [month_data(month) for month in result.actual_months],
        },
        "forecast": {
            "months": forecast_months,
            "source": result.forecast_source,
            "revenue_growth_percent": amount(result.revenue_growth_percent),
        },
        "charts": {
            "forecast": (
                [
                    {
                        "month": point.month,
                        "x": point.x,
                        "y": point.y,
                        "revenue": amount(
                            result.forecast_months[index].revenue
                        ),
                    }
                    for index, point in enumerate(result.forecast_chart_points)
                ]
                if result.forecast_chart_points is not None
                and result.forecast_months is not None
                else None
            ),
            "actuals": [
                {
                    "month": bar.month,
                    "revenue_height": bar.revenue_height,
                    "expenses_height": bar.expenses_height,
                }
                for bar in result.actual_bars
            ],
            "startup_budget": {
                "capex_share_percent": result.startup_capex_share_percent,
                "other_share_percent": result.startup_other_share_percent,
            },
        },
        "startup_budget": {
            "total": amount(result.startup_total),
            "equipment_and_capex": amount(result.startup_capex),
            "other": amount(result.startup_other),
        },
        "break_even_revenue": amount(result.break_even_revenue),
        "loans": {
            "principal": amount(result.loan_principal),
            "monthly_payment": amount(result.loan_monthly_payment),
            "annual_debt_service": amount(result.annual_debt_service),
        },
        "health": {
            "score": amount(result.health_score),
            "status": result.health_status or "insufficient_data",
            "market_size": {
                "value": amount(result.market_size),
                "source": "user_input" if result.market_size is not None else None,
                "verified": False,
            },
            "risk": result.health_status or "not_assessed",
            "profitability": amount(result.actual_profit),
            "benchmark_verified": result.health_benchmark_verified,
            "benchmark_source": result.health_benchmark_source,
            "ring_dash_offset_percent": result.health_ring_dash_offset_percent,
            "missing_fields": list(result.health_missing_fields),
        },
        "missing_fields": list(result.missing_fields),
        "formulas": result.formulas,
    }
    return response, result


@router.post(
    "",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_business(
    payload: BusinessCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BusinessResponse:
    _require_owner(user)
    _validate_sector(payload.sector_id)
    locked_user = db.scalar(
        select(User).where(User.id == user.id).with_for_update()
    )
    if locked_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="businesses.owner_not_found",
        )
    try:
        business_limit = limits_for_plan(locked_user.subscription_plan).businesses
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="plans.invalid_subscription_plan",
        ) from error
    active_business_count = db.scalar(
        select(func.count())
        .select_from(Business)
        .where(
            Business.owner_id == locked_user.id,
            Business.archived_at.is_(None),
        )
    )
    if active_business_count is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="businesses.count_failed",
        )
    if active_business_count >= business_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "businesses.limit_reached",
                "limit": business_limit,
                "upgrade_hint": {
                    "free": "pro",
                    "pro": "business",
                    "business": None,
                }[locked_user.subscription_plan],
            },
        )

    business = Business(
        id=str(uuid4()),
        owner_id=locked_user.id,
        name=payload.name,
        sector_id=payload.sector_id,
        stage=payload.stage,
        short_description=payload.short_description,
        location=payload.location,
        currency=payload.currency,
    )
    db.add(business)
    db.commit()
    db.refresh(business)
    return BusinessResponse.model_validate(business)


@router.get("", response_model=list[BusinessResponse])
def list_businesses(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    include_archived: bool = Query(default=False),
) -> list[BusinessResponse]:
    _require_owner(user)
    query = select(Business).where(Business.owner_id == user.id)
    if not include_archived:
        query = query.where(Business.archived_at.is_(None))
    businesses = db.scalars(query.order_by(Business.created_at.desc())).all()
    return [BusinessResponse.model_validate(business) for business in businesses]


@router.get("/dashboard")
def businesses_dashboard(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _require_owner(user)
    businesses = db.scalars(
        select(Business)
        .where(Business.owner_id == user.id, Business.archived_at.is_(None))
        .order_by(Business.created_at.desc())
    ).all()
    dashboards = [
        _business_dashboard(db, user, business) for business in businesses
    ]
    comparison = calculate_dashboard_comparison(
        tuple(
            DashboardComparisonInput(
                business_id=business.id,
                business_name=business.name,
                actual_revenue=result.actual_revenue,
            )
            for business, (_, result) in zip(businesses, dashboards, strict=True)
        )
    )
    return {
        "items": [dashboard for dashboard, _ in dashboards],
        "comparison": [
            {
                "business_id": item.business_id,
                "business_name": item.business_name,
                "actual_revenue": (
                    format(item.actual_revenue, "f")
                    if item.actual_revenue is not None
                    else None
                ),
                "width_percent": item.width_percent,
            }
            for item in comparison
        ],
        "count": len(businesses),
    }


@router.get("/{business_id}/dashboard")
def business_dashboard(
    business_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    _require_owner(user)
    business = require_owned_business(db, business_id, user.id)
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="businesses.business_not_found",
        )
    return _business_dashboard(db, user, business)[0]


@router.get("/{business_id}", response_model=BusinessResponse)
def get_business(
    business_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BusinessResponse:
    _require_owner(user)
    return BusinessResponse.model_validate(_get_business(db, business_id, user.id))


@router.patch("/{business_id}", response_model=BusinessResponse)
def update_business(
    business_id: str,
    payload: BusinessUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BusinessResponse:
    _require_owner(user)
    business = _get_business(db, business_id, user.id)
    if business.archived_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="businesses.business_archived",
        )
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="businesses.no_changes",
        )
    for field in ("name", "sector_id", "stage", "location", "currency"):
        if field in changes and changes[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="businesses.invalid_update",
            )
    if "sector_id" in changes:
        _validate_sector(changes["sector_id"])
    for field, value in changes.items():
        setattr(business, field, value)
    business.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(business)
    return BusinessResponse.model_validate(business)


@router.post("/{business_id}/archive", response_model=BusinessResponse)
def archive_business(
    business_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> BusinessResponse:
    _require_owner(user)
    business = _get_business(db, business_id, user.id)
    if business.archived_at is None:
        business.archived_at = datetime.now(UTC)
        business.updated_at = business.archived_at
        db.commit()
        db.refresh(business)
    return BusinessResponse.model_validate(business)
