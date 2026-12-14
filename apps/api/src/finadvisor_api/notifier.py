from __future__ import annotations

from typing import Protocol

import httpx

from finadvisor_api.config import Settings, get_settings
from finadvisor_api.email_sender import (
    EmailDeliveryError,
    send_marketplace_email,
    send_weekly_digest_email,
    weekly_digest_telegram_text,
)


class NotificationDeliveryError(EmailDeliveryError):
    pass


class Notifier(Protocol):
    requires_unsubscribe: bool
    requires_chat_id: bool

    def send_digest(
        self,
        *,
        email: str,
        chat_id: str | None,
        locale: str,
        health_score: str,
        actions: tuple[str, str, str],
        unsubscribe_url: str,
        one_click_url: str,
    ) -> None: ...

    def send_alert(
        self,
        *,
        email: str,
        chat_id: str | None,
        locale: str,
        subject: str,
        body: str,
    ) -> None: ...


class EmailNotifier:
    requires_unsubscribe = True
    requires_chat_id = False

    def send_digest(
        self,
        *,
        email: str,
        chat_id: str | None,
        locale: str,
        health_score: str,
        actions: tuple[str, str, str],
        unsubscribe_url: str,
        one_click_url: str,
    ) -> None:
        send_weekly_digest_email(
            email,
            locale,
            health_score,
            actions,
            unsubscribe_url,
            one_click_url,
        )

    def send_alert(
        self,
        *,
        email: str,
        chat_id: str | None,
        locale: str,
        subject: str,
        body: str,
    ) -> None:
        send_marketplace_email(email, locale, subject, body)


class TelegramNotifier:
    requires_unsubscribe = False
    requires_chat_id = True

    def __init__(self, bot_token: str) -> None:
        self._bot_token = bot_token

    def _send_message(self, chat_id: str | None, text: str) -> None:
        if chat_id is None:
            raise NotificationDeliveryError("Telegram chat is not linked")
        try:
            response = httpx.post(
                f"https://api.telegram.org/bot{self._bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": text},
                timeout=10,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise NotificationDeliveryError("Telegram message delivery failed") from error
        if not isinstance(payload, dict) or payload.get("ok") is not True:
            raise NotificationDeliveryError("Telegram message delivery failed")

    def send_digest(
        self,
        *,
        email: str,
        chat_id: str | None,
        locale: str,
        health_score: str,
        actions: tuple[str, str, str],
        unsubscribe_url: str,
        one_click_url: str,
    ) -> None:
        self._send_message(
            chat_id,
            weekly_digest_telegram_text(locale, health_score, actions),
        )

    def send_alert(
        self,
        *,
        email: str,
        chat_id: str | None,
        locale: str,
        subject: str,
        body: str,
    ) -> None:
        self._send_message(chat_id, f"{subject}\n\n{body}")


def get_notifier(settings: Settings | None = None) -> Notifier | None:
    configuration = settings or get_settings()
    if configuration.notifier_provider == "disabled":
        return None
    if configuration.notifier_provider == "email":
        return EmailNotifier()
    if configuration.notifier_provider == "telegram":
        if not configuration.telegram_bot_token:
            return None
        return TelegramNotifier(configuration.telegram_bot_token)
    raise ValueError("Unsupported notification provider")


def notify_user_alert(
    *,
    email: str,
    chat_id: str | None,
    locale: str,
    subject: str,
    body: str,
) -> bool:
    notifier = get_notifier()
    if notifier is None:
        return False
    notifier.send_alert(
        email=email,
        chat_id=chat_id,
        locale=locale,
        subject=subject,
        body=body,
    )
    return True
