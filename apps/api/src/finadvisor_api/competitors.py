from datetime import datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finadvisor_api.advisor import _require_owner
from finadvisor_api.auth import get_current_user
from finadvisor_api.calc_schemas import NonNegativeDecimal, StrictInput
from finadvisor_api.database import get_db
from finadvisor_api.models import Competitor, User
from finadvisor_api.research import (
    ResearchProvider,
    ResearchProviderError,
    enforce_research_rate_limit,
    get_research_provider,
    is_public_research_url,
)
from finadvisor_api.schemas import AdvisorSource

router = APIRouter(prefix="/advisor/competitors", tags=["advisor"])
MAX_SUGGESTIONS = 10
CompetitorText = Annotated[str, Field(min_length=1, max_length=1000)]


class CompetitorPricePoint(StrictInput):
    item: str = Field(min_length=1, max_length=200)
    amount: NonNegativeDecimal
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    source_url: str | None = Field(default=None, max_length=2048)

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str | None) -> str | None:
        if value is not None and not is_public_research_url(value):
            raise ValueError("Source URL must be a public HTTPS URL")
        return value


class CompetitorCreateRequest(StrictInput):
    name: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=2048)
    location: str = Field(min_length=1, max_length=300)
    offer: str = Field(min_length=1, max_length=500)
    price_points: list[CompetitorPricePoint] = Field(default_factory=list, max_length=50)
    strengths: list[CompetitorText] = Field(default_factory=list, max_length=30)
    weaknesses: list[CompetitorText] = Field(default_factory=list, max_length=30)
    notes: str = Field(default="", max_length=4000)
    source_refs: list[AdvisorSource] = Field(default_factory=list, max_length=30)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        if not is_public_research_url(value):
            raise ValueError("Competitor URL must be a public HTTPS URL")
        return value

    @field_validator("source_refs")
    @classmethod
    def validate_sources(cls, value: list[AdvisorSource]) -> list[AdvisorSource]:
        if any(not is_public_research_url(source.url) for source in value):
            raise ValueError("Source URLs must be public HTTPS URLs")
        return value

    @model_validator(mode="after")
    def validate_price_sources(self) -> "CompetitorCreateRequest":
        source_urls = {source.url for source in self.source_refs}
        if any(
            point.source_url is not None and point.source_url not in source_urls
            for point in self.price_points
        ):
            raise ValueError("Price point sources must be included in source_refs")
        return self


class CompetitorUpdateRequest(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    url: str | None = Field(default=None, min_length=1, max_length=2048)
    location: str | None = Field(default=None, min_length=1, max_length=300)
    offer: str | None = Field(default=None, min_length=1, max_length=500)
    price_points: list[CompetitorPricePoint] | None = Field(default=None, max_length=50)
    strengths: list[CompetitorText] | None = Field(default=None, max_length=30)
    weaknesses: list[CompetitorText] | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=4000)
    source_refs: list[AdvisorSource] | None = Field(default=None, max_length=30)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value is not None and not is_public_research_url(value):
            raise ValueError("Competitor URL must be a public HTTPS URL")
        return value

    @field_validator("source_refs")
    @classmethod
    def validate_sources(
        cls, value: list[AdvisorSource] | None
    ) -> list[AdvisorSource] | None:
        if value is not None and any(
            not is_public_research_url(source.url) for source in value
        ):
            raise ValueError("Source URLs must be public HTTPS URLs")
        return value

    @model_validator(mode="after")
    def validate_patch(self) -> "CompetitorUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Competitor fields cannot be null")
        updated_sources = self.source_refs
        updated_prices = self.price_points
        if updated_sources is not None and updated_prices is not None:
            source_urls = {source.url for source in updated_sources}
            if any(
                point.source_url is not None and point.source_url not in source_urls
                for point in updated_prices
            ):
                raise ValueError("Price point sources must be included in source_refs")
        return self


class CompetitorSuggestionRequest(StrictInput):
    sector: str = Field(min_length=2, max_length=160)
    location: str = Field(min_length=2, max_length=160)


class CompetitorSuggestion(BaseModel):
    name: str
    url: str
    location: str
    source_refs: list[AdvisorSource]


class CompetitorSuggestionsResponse(BaseModel):
    items: list[CompetitorSuggestion]


class CompetitorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    url: str
    location: str
    offer: str
    price_points: list[CompetitorPricePoint]
    strengths: list[CompetitorText]
    weaknesses: list[CompetitorText]
    notes: str
    source_refs: list[AdvisorSource]
    created_at: datetime
    updated_at: datetime


def _owned_competitor(db: Session, user: User, competitor_id: str) -> Competitor:
    competitor = db.scalar(
        select(Competitor).where(
            Competitor.id == competitor_id,
            Competitor.owner_id == user.id,
        )
    )
    if competitor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="advisor.competitor_not_found",
        )
    return competitor


@router.post("/suggestions", response_model=CompetitorSuggestionsResponse)
async def suggest_competitors(
    payload: CompetitorSuggestionRequest,
    user: Annotated[User, Depends(get_current_user)],
    provider: Annotated[ResearchProvider | None, Depends(get_research_provider)],
) -> CompetitorSuggestionsResponse:
    _require_owner(user)
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="research.not_configured",
        )
    enforce_research_rate_limit(user)
    query = f"{payload.sector} {payload.location} businesses competitors"
    try:
        results = await provider.search(query, MAX_SUGGESTIONS)
    except ResearchProviderError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="research.provider_failed",
        ) from None

    suggestions = []
    seen_urls: set[str] = set()
    for source in results:
        if source.url in seen_urls or not is_public_research_url(source.url):
            continue
        seen_urls.add(source.url)
        suggestions.append(
            CompetitorSuggestion(
                name=source.title[:200],
                url=source.url,
                location=payload.location,
                source_refs=[
                    AdvisorSource(
                        url=source.url,
                        title=source.title,
                        retrieved_at=source.retrieved_at,
                    )
                ],
            )
        )
    return CompetitorSuggestionsResponse(items=suggestions)


@router.get("", response_model=dict[str, list[CompetitorResponse]])
def list_competitors(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> dict[str, list[CompetitorResponse]]:
    _require_owner(user)
    records = db.scalars(
        select(Competitor)
        .where(Competitor.owner_id == user.id)
        .order_by(Competitor.created_at.desc())
        .limit(limit)
    ).all()
    return {"items": [CompetitorResponse.model_validate(item) for item in records]}


@router.post("", response_model=CompetitorResponse, status_code=status.HTTP_201_CREATED)
def create_competitor(
    payload: CompetitorCreateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Competitor:
    _require_owner(user)
    record = Competitor(
        id=str(uuid4()),
        owner_id=user.id,
        **payload.model_dump(mode="json"),
    )
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="advisor.competitor_create_failed",
        ) from None
    return record


@router.get("/{competitor_id}", response_model=CompetitorResponse)
def get_competitor(
    competitor_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Competitor:
    _require_owner(user)
    return _owned_competitor(db, user, competitor_id)


@router.patch("/{competitor_id}", response_model=CompetitorResponse)
def update_competitor(
    competitor_id: str,
    payload: CompetitorUpdateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Competitor:
    _require_owner(user)
    record = _owned_competitor(db, user, competitor_id)
    changes = payload.model_dump(exclude_unset=True, mode="json")
    price_points = changes.get("price_points", record.price_points)
    source_refs = changes.get("source_refs", record.source_refs)
    source_urls = {
        source["url"] for source in source_refs if isinstance(source, dict)
    }
    if any(
        point.get("source_url") is not None
        and point.get("source_url") not in source_urls
        for point in price_points
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="advisor.competitor_source_mismatch",
        )
    for field, value in changes.items():
        setattr(record, field, value)
    try:
        db.commit()
        db.refresh(record)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="advisor.competitor_update_failed",
        ) from None
    return record


@router.delete("/{competitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_competitor(
    competitor_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    _require_owner(user)
    record = _owned_competitor(db, user, competitor_id)
    db.delete(record)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="advisor.competitor_delete_failed",
        ) from None
