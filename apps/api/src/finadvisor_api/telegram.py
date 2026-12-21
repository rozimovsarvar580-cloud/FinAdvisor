from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, StrictInt, StrictStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
from finadvisor_api.config import get_settings
from finadvisor_api.database import get_db
from finadvisor_api.models import User

router = APIRouter(prefix="/notifications/telegram", tags=["notifications"])
_BOT_USERNAME = re.compile(r"^[A-Za-z0-9_]{5,32}$")
_START_PAYLOAD = re.compile(r"^[A-Za-z0-9_-]{32,64}$")
_LINK_LIFETIME = timedelta(minutes=10)


class TelegramChat(BaseModel):
    id: StrictInt
    type: StrictStr


class TelegramMessage(BaseModel):
    text: StrictStr | None = None
    chat: TelegramChat


class TelegramUpdate(BaseModel):
    message: TelegramMessage | None = None


def _bot_configured() -> bool:
    settings = get_settings()
    return bool(
        settings.telegram_bot_token
        and settings.telegram_bot_username
        and _BOT_USERNAME.fullmatch(settings.telegram_bot_username)
        and settings.telegram_webhook_secret
    )


def _owner(user: User) -> None:
    if user.role != "tadbirkor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="telegram.owner_required",
        )


@router.get("/status")
def telegram_status(
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, bool | str]:
    _owner(user)
    settings = get_settings()
    enabled = _bot_configured()
    return {
        "enabled": enabled,
        "connected": user.telegram_chat_id is not None,
        "provider": settings.notifier_provider,
    }


@router.post("/link")
def create_telegram_link(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    _owner(user)
    settings = get_settings()
    if not _bot_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="telegram.unavailable",
        )
    token = secrets.token_urlsafe(24)
    user.telegram_link_token_hash = hashlib.sha256(token.encode()).hexdigest()
    user.telegram_link_expires_at = datetime.now(UTC) + _LINK_LIFETIME
    db.commit()
    url = (
        f"https://t.me/{settings.telegram_bot_username}?"
        f"{urlencode({'start': token})}"
    )
    return {"url": url}


@router.delete("/link")
def unlink_telegram(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, bool]:
    _owner(user)
    user.telegram_chat_id = None
    user.telegram_link_token_hash = None
    user.telegram_link_expires_at = None
    db.commit()
    return {"connected": False}


@router.post("/webhook")
def telegram_webhook(
    payload: TelegramUpdate,
    db: Annotated[Session, Depends(get_db)],
    secret_header: Annotated[
        str | None, Header(alias="X-Telegram-Bot-Api-Secret-Token")
    ] = None,
) -> dict[str, bool]:
    settings = get_settings()
    configured_secret = settings.telegram_webhook_secret
    if not settings.telegram_bot_token or not configured_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="telegram.webhook_unavailable",
        )
    if secret_header is None or not hmac.compare_digest(
        secret_header, configured_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="telegram.invalid_webhook_secret",
        )
    message = payload.message
    if message is None or message.chat.type != "private" or not message.text:
        return {"ok": True}
    command, separator, token = message.text.strip().partition(" ")
    if command != "/start" or not separator or not _START_PAYLOAD.fullmatch(token):
        return {"ok": True}
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(UTC)
    user = db.scalar(
        select(User).where(
            User.telegram_link_token_hash == token_hash,
            User.telegram_link_expires_at > now,
        )
    )
    if user is None:
        return {"ok": True}
    user.telegram_chat_id = str(message.chat.id)
    user.telegram_link_token_hash = None
    user.telegram_link_expires_at = None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="telegram.chat_already_linked",
        ) from None
    return {"ok": True}
