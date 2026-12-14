from __future__ import annotations

import base64
import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
from finadvisor_api.config import get_settings
from finadvisor_api.database import SessionLocal, get_db
from finadvisor_api.models import AdvisorReport, User
from finadvisor_api.notifier import Notifier, get_notifier

router = APIRouter(prefix="/weekly-digest", tags=["weekly-digest"])
_WHITESPACE = re.compile(r"\s+")


class WeeklyDigestPreferenceRequest(BaseModel):
    opt_in: StrictBool


@dataclass(frozen=True)
class WeeklyDigestRunResult:
    sent: int
    skipped: int


def _week_start(now: datetime) -> datetime:
    start_date = now.date() - timedelta(days=now.weekday())
    return datetime.combine(start_date, time.min, tzinfo=UTC)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _unsubscribe_token(user_id: str, secret: str) -> str:
    signature = hmac.new(
        secret.encode("utf-8"), user_id.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    payload = f"{user_id}.{signature}".encode()
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _user_id_from_unsubscribe_token(token: str, secret: str) -> str | None:
    try:
        payload = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode(
            "utf-8"
        )
        user_id, provided_signature = payload.rsplit(".", 1)
    except (ValueError, UnicodeDecodeError):
        return None
    expected_signature = hmac.new(
        secret.encode("utf-8"), user_id.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return user_id if hmac.compare_digest(provided_signature, expected_signature) else None


def _digest_content(report: AdvisorReport) -> tuple[str, tuple[str, str, str]] | None:
    health = report.input.get("health_check")
    output = report.output
    if not isinstance(health, dict) or not isinstance(output, dict):
        return None
    raw_score = health.get("overall_score")
    try:
        score = Decimal(str(raw_score))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not score.is_finite() or not Decimal(0) <= score <= Decimal(100):
        return None
    raw_recommendations = output.get("recommendations")
    if not isinstance(raw_recommendations, list):
        return None
    actions: list[str] = []
    for recommendation in raw_recommendations:
        if not isinstance(recommendation, dict):
            continue
        title = recommendation.get("title")
        if isinstance(title, str) and title.strip():
            actions.append(_WHITESPACE.sub(" ", title).strip()[:500])
        if len(actions) == 3:
            break
    if len(actions) != 3:
        return None
    return str(raw_score), (actions[0], actions[1], actions[2])


def _email_unsubscribe_urls(user: User, token: str) -> tuple[str, str]:
    settings = get_settings()
    base_url = (settings.nextauth_url or "http://localhost:3000").rstrip("/")
    query = urlencode({"token": token})
    page_url = f"{base_url}/{user.locale}/weekly-digest/unsubscribe?{query}"
    one_click_url = f"{base_url}/api/weekly-digest/unsubscribe?{query}"
    return page_url, one_click_url


def run_weekly_digests(
    db: Session,
    *,
    now: datetime,
    notifier: Notifier | None = None,
) -> WeeklyDigestRunResult:
    if now.tzinfo is None:
        raise ValueError("Weekly digest job clock must be timezone-aware")
    now = now.astimezone(UTC)
    week_start = _week_start(now)
    settings = get_settings()

    users = db.scalars(
        select(User).where(
            User.weekly_digest_opt_in.is_(True),
            User.role == "tadbirkor",
            User.is_suspended.is_(False),
            User.deletion_requested_at.is_(None),
        )
    ).all()
    notifier = notifier or get_notifier(settings)
    if notifier is None:
        return WeeklyDigestRunResult(sent=0, skipped=len(users))
    if notifier.requires_unsubscribe and not settings.jwt_secret:
        raise RuntimeError("JWT_SECRET must be configured for weekly digest links")

    sent = 0
    skipped = 0
    for user in users:
        last_sent_at = user.weekly_digest_last_sent_at
        if last_sent_at is not None and _as_utc(last_sent_at) >= week_start:
            skipped += 1
            continue
        report = db.scalar(
            select(AdvisorReport)
            .where(
                AdvisorReport.user_id == user.id,
                AdvisorReport.type == "financial_management",
                AdvisorReport.created_at >= week_start,
                AdvisorReport.created_at <= now,
            )
            .order_by(AdvisorReport.created_at.desc())
            .limit(1)
        )
        digest = _digest_content(report) if report is not None else None
        if digest is None or (
            notifier.requires_chat_id and user.telegram_chat_id is None
        ):
            skipped += 1
            continue
        health_score, actions = digest
        page_url = ""
        one_click_url = ""
        if notifier.requires_unsubscribe:
            token = _unsubscribe_token(user.id, settings.jwt_secret or "")
            page_url, one_click_url = _email_unsubscribe_urls(user, token)
        notifier.send_digest(
            email=user.email,
            chat_id=user.telegram_chat_id,
            locale=user.locale,
            health_score=health_score,
            actions=actions,
            unsubscribe_url=page_url,
            one_click_url=one_click_url,
        )
        user.weekly_digest_last_sent_at = now
        db.commit()
        sent += 1
    return WeeklyDigestRunResult(sent=sent, skipped=skipped)


@router.get("/preferences")
def get_weekly_digest_preferences(
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, bool]:
    if user.role != "tadbirkor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="weekly_digest.owner_required",
        )
    return {"opt_in": user.weekly_digest_opt_in}


@router.put("/preferences")
def update_weekly_digest_preferences(
    payload: WeeklyDigestPreferenceRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, bool]:
    if user.role != "tadbirkor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="weekly_digest.owner_required",
        )
    user.weekly_digest_opt_in = payload.opt_in
    db.commit()
    return {"opt_in": user.weekly_digest_opt_in}


def _unsubscribe(
    token: str,
    db: Session,
) -> dict[str, str]:
    settings = get_settings()
    if not settings.jwt_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="weekly_digest.unsubscribe_unavailable",
        )
    user_id = _user_id_from_unsubscribe_token(token, settings.jwt_secret)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="weekly_digest.invalid_unsubscribe_link",
        )
    user = db.get(User, user_id)
    if user is not None and user.weekly_digest_opt_in:
        user.weekly_digest_opt_in = False
        db.commit()
    return {"status": "unsubscribed"}


@router.api_route("/unsubscribe", methods=["GET", "POST"])
def unsubscribe_weekly_digest(
    token: Annotated[str, Query(min_length=1, max_length=512)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    return _unsubscribe(token, db)


def main() -> None:
    now = datetime.now(UTC)
    with SessionLocal() as db:
        result = run_weekly_digests(db, now=now)
    print(
        "Weekly digest complete: "
        f"sent={result.sent}, skipped={result.skipped}"
    )


if __name__ == "__main__":
    main()
