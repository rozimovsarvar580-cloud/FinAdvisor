from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import get_db
from finadvisor_api.models import Business, User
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
