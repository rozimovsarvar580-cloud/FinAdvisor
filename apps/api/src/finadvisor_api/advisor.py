from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finadvisor_api.advisor_report import (
    render_advisor_report_markdown,
    render_advisor_report_pdf,
)
from finadvisor_api.ai_metering import reserve_advisor_report, reserve_ai_request
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import get_db
from finadvisor_api.models import (
    AdvisorReport as AdvisorReportRecord,
)
from finadvisor_api.models import (
    AdvisorSession,
    SavedBusinessPlan,
    User,
)
from finadvisor_api.schemas import (
    AdvisorReport,
    AdvisorReportCreateRequest,
    AdvisorReportResponse,
    AdvisorSessionCreateRequest,
    AdvisorSessionResponse,
)

router = APIRouter(prefix="/advisor", tags=["advisor"])


def _require_owner(user: User) -> None:
    if user.role not in {"tadbirkor", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="advisor.owner_required",
        )


def _owned_plan(db: Session, user: User, plan_id: str | None) -> SavedBusinessPlan | None:
    if plan_id is None:
        return None
    plan = db.scalar(
        select(SavedBusinessPlan).where(
            SavedBusinessPlan.id == plan_id,
            SavedBusinessPlan.owner_id == user.id,
        )
    )
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="advisor.plan_not_found",
        )
    return plan


@router.post("/reports", response_model=AdvisorReportResponse, status_code=status.HTTP_201_CREATED)
def create_advisor_report(
    payload: AdvisorReportCreateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdvisorReportRecord:
    _require_owner(user)
    _owned_plan(db, user, payload.plan_id)
    reserve_advisor_report(db, user)
    reserve_ai_request(db, user)

    report = AdvisorReportRecord(
        user_id=user.id,
        plan_id=payload.plan_id,
        type=payload.type,
        input=payload.input,
        output=payload.output,
        sources=payload.sources,
        assumptions=payload.assumptions,
    )
    db.add(report)
    try:
        db.commit()
        db.refresh(report)
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="advisor.report_create_failed",
        ) from error
    return report


@router.get("/reports", response_model=dict[str, list[AdvisorReportResponse]])
def list_advisor_reports(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    plan_id: str | None = Query(default=None, max_length=64),
    type: str | None = Query(default=None, max_length=64),
    report_type: str | None = Query(default=None, max_length=64),
) -> dict[str, list[AdvisorReportRecord]]:
    _require_owner(user)
    statement = select(AdvisorReportRecord).where(AdvisorReportRecord.user_id == user.id)
    if plan_id is not None:
        statement = statement.where(AdvisorReportRecord.plan_id == plan_id)
    selected_type = type or report_type
    if selected_type is not None:
        statement = statement.where(AdvisorReportRecord.type == selected_type)
    reports = db.scalars(statement.order_by(AdvisorReportRecord.created_at.desc())).all()
    return {"items": list(reports)}


@router.get("/reports/{report_id}", response_model=AdvisorReportResponse)
def read_advisor_report(
    report_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdvisorReportRecord:
    _require_owner(user)
    report = db.scalar(
        select(AdvisorReportRecord).where(
            AdvisorReportRecord.id == report_id,
            AdvisorReportRecord.user_id == user.id,
        )
    )
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="advisor.report_not_found",
        )
    return report


def _owned_renderable_report(
    report_id: str,
    locale: Literal["uz", "ru", "en"],
    user: User,
    db: Session,
) -> tuple[AdvisorReport, str]:
    _require_owner(user)
    report = db.scalar(
        select(AdvisorReportRecord).where(
            AdvisorReportRecord.id == report_id,
            AdvisorReportRecord.user_id == user.id,
        )
    )
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="advisor.report_not_found",
        )
    try:
        rendered = AdvisorReport.model_validate(report.output)
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="advisor.report_output_invalid",
        ) from error
    return rendered, locale


@router.get("/reports/{report_id}/markdown")
@router.get("/reports/{report_id}/export/markdown")
def export_advisor_report_markdown(
    report_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    locale: Literal["uz", "ru", "en"] = "uz",
) -> Response:
    report, selected_locale = _owned_renderable_report(report_id, locale, user, db)
    markdown = render_advisor_report_markdown(report, selected_locale)
    return Response(
        content=markdown,
        media_type="text/markdown",
        headers={"Content-Disposition": 'inline; filename="advisor-report.md"', "Cache-Control": "no-store"},
    )


@router.get("/reports/{report_id}/pdf")
@router.get("/reports/{report_id}/export/pdf")
def export_advisor_report_pdf(
    report_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    locale: Literal["uz", "ru", "en"] = "uz",
) -> Response:
    report, selected_locale = _owned_renderable_report(report_id, locale, user, db)
    pdf = render_advisor_report_pdf(report, selected_locale)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="advisor-report.pdf"', "Cache-Control": "no-store"},
    )


@router.post("/sessions", response_model=AdvisorSessionResponse, status_code=status.HTTP_201_CREATED)
def create_advisor_session(
    payload: AdvisorSessionCreateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdvisorSession:
    _require_owner(user)
    _owned_plan(db, user, payload.plan_id)
    session = AdvisorSession(
        user_id=user.id,
        plan_id=payload.plan_id,
        title=payload.title,
    )
    db.add(session)
    try:
        db.commit()
        db.refresh(session)
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="advisor.session_create_failed",
        ) from error
    return session


@router.get("/sessions", response_model=dict[str, list[AdvisorSessionResponse]])
def list_advisor_sessions(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, list[AdvisorSession]]:
    _require_owner(user)
    sessions = db.scalars(
        select(AdvisorSession)
        .where(AdvisorSession.user_id == user.id)
        .order_by(AdvisorSession.updated_at.desc())
    ).all()
    return {"items": list(sessions)}
