import csv
import io
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finadvisor_api.advisor import _require_owner
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import get_db
from finadvisor_api.models import FeedbackImport, FeedbackItem, User
from finadvisor_api.pii_scrubbing import PII_COLUMN_TYPES, scrub_pii_text

router = APIRouter(prefix="/feedback", tags=["feedback"])

MAX_IMPORT_CHARS = 250_000
MAX_FEEDBACK_ITEMS = 500
MAX_FEEDBACK_TEXT_CHARS = 5_000

_TEXT_COLUMNS = ("text", "review", "comment", "feedback")
_PII_COLUMNS = PII_COLUMN_TYPES


class FeedbackImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    source_format: Literal["text", "csv"]
    content: str = Field(min_length=1, max_length=MAX_IMPORT_CHARS)


class FeedbackItemResult(BaseModel):
    text: str
    redacted_types: list[Literal["email", "phone", "handle", "name"]]


class FeedbackImportResponse(BaseModel):
    id: str
    source_format: Literal["text", "csv"]
    items: list[FeedbackItemResult]
    item_count: int
    created_at: datetime


class FeedbackImportListItem(BaseModel):
    id: str
    source_format: Literal["text", "csv"]
    item_count: int
    created_at: datetime


class FeedbackImportListResponse(BaseModel):
    items: list[FeedbackImportListItem]


class FeedbackOriginalResponse(BaseModel):
    id: str
    source_format: Literal["text", "csv"]
    original_content: str
    created_at: datetime


class FeedbackSanitizedItemsResponse(BaseModel):
    items: list[FeedbackItemResult]


def scrub_feedback_text(
    text: str,
    known_pii: list[tuple[str, str]] | None = None,
) -> FeedbackItemResult:
    sanitized, redacted_types = scrub_pii_text(text, known_pii)
    return FeedbackItemResult(text=sanitized, redacted_types=redacted_types)


def _extract_feedback(
    source_format: Literal["text", "csv"],
    content: str,
) -> list[FeedbackItemResult]:
    if source_format == "text":
        rows = [line.strip() for line in content.splitlines() if line.strip()]
        if not rows:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="feedback.no_items",
            )
        if len(rows) > MAX_FEEDBACK_ITEMS:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="feedback.too_many_items",
            )
        result = [scrub_feedback_text(row) for row in rows]
    else:
        reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
        if not reader.fieldnames:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="feedback.invalid_csv",
            )
        normalized_headers = {
            header.strip().casefold(): header
            for header in reader.fieldnames
            if header is not None
        }
        text_header = next(
            (
                normalized_headers[column]
                for column in _TEXT_COLUMNS
                if column in normalized_headers
            ),
            None,
        )
        if text_header is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="feedback.csv_text_column_required",
            )
        result = []
        try:
            for row in reader:
                if None in row:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="feedback.invalid_csv",
                    )
                review = (row.get(text_header) or "").strip()
                if not review:
                    continue
                known_pii = [
                    (value, _PII_COLUMNS[header.strip().casefold()])
                    for header, value in row.items()
                    if (
                        header is not None
                        and header.strip().casefold() in _PII_COLUMNS
                        and value
                    )
                ]
                result.append(scrub_feedback_text(review, known_pii))
                if len(result) > MAX_FEEDBACK_ITEMS:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="feedback.too_many_items",
                    )
        except csv.Error as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="feedback.invalid_csv",
            ) from error
        if not result:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="feedback.no_items",
            )

    if any(len(item.text) > MAX_FEEDBACK_TEXT_CHARS for item in result):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="feedback.item_too_long",
        )
    return result


def _owned_import(
    db: Session,
    user: User,
    import_id: str,
) -> FeedbackImport:
    feedback_import = db.scalar(
        select(FeedbackImport).where(
            FeedbackImport.id == import_id,
            FeedbackImport.owner_id == user.id,
        )
    )
    if feedback_import is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="feedback.import_not_found",
        )
    return feedback_import


def _sanitized_items(
    db: Session,
    feedback_import: FeedbackImport,
) -> list[FeedbackItemResult]:
    items = db.scalars(
        select(FeedbackItem)
        .where(
            FeedbackItem.import_id == feedback_import.id,
            FeedbackItem.owner_id == feedback_import.owner_id,
        )
        .order_by(FeedbackItem.created_at, FeedbackItem.id)
    ).all()
    return [
        FeedbackItemResult(
            text=item.sanitized_text,
            redacted_types=item.redacted_types,
        )
        for item in items
    ]


@router.post("/import", response_model=FeedbackImportResponse, status_code=201)
def import_feedback(
    payload: FeedbackImportRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FeedbackImportResponse:
    _require_owner(user)
    items = _extract_feedback(payload.source_format, payload.content)
    feedback_import = FeedbackImport(
        owner_id=user.id,
        source_format=payload.source_format,
        original_content=payload.content,
    )
    db.add(feedback_import)
    try:
        db.flush()
        db.add_all(
            [
                FeedbackItem(
                    import_id=feedback_import.id,
                    owner_id=user.id,
                    sanitized_text=item.text,
                    redacted_types=item.redacted_types,
                )
                for item in items
            ]
        )
        db.commit()
        db.refresh(feedback_import)
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="feedback.import_failed",
        ) from error
    return FeedbackImportResponse(
        id=feedback_import.id,
        source_format=feedback_import.source_format,
        items=items,
        item_count=len(items),
        created_at=feedback_import.created_at,
    )


@router.get("/imports", response_model=FeedbackImportListResponse)
def list_feedback_imports(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FeedbackImportListResponse:
    _require_owner(user)
    imports = db.scalars(
        select(FeedbackImport)
        .where(FeedbackImport.owner_id == user.id)
        .order_by(FeedbackImport.created_at.desc())
    ).all()
    items = []
    for feedback_import in imports:
        item_count = db.scalar(
            select(func.count(FeedbackItem.id)).where(
                FeedbackItem.import_id == feedback_import.id,
                FeedbackItem.owner_id == user.id,
            )
        )
        items.append(
            FeedbackImportListItem(
                id=feedback_import.id,
                source_format=feedback_import.source_format,
                item_count=item_count or 0,
                created_at=feedback_import.created_at,
            )
        )
    return FeedbackImportListResponse(items=items)


@router.get("/imports/{import_id}/original", response_model=FeedbackOriginalResponse)
def read_feedback_original(
    import_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FeedbackOriginalResponse:
    _require_owner(user)
    feedback_import = _owned_import(db, user, import_id)
    return FeedbackOriginalResponse(
        id=feedback_import.id,
        source_format=feedback_import.source_format,
        original_content=feedback_import.original_content,
        created_at=feedback_import.created_at,
    )


@router.get("/imports/{import_id}/items", response_model=FeedbackSanitizedItemsResponse)
def read_sanitized_feedback(
    import_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FeedbackSanitizedItemsResponse:
    _require_owner(user)
    feedback_import = _owned_import(db, user, import_id)
    return FeedbackSanitizedItemsResponse(
        items=_sanitized_items(db, feedback_import)
    )
