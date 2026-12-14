from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import auth as auth_module
from finadvisor_api.config import load_settings
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import User
from finadvisor_api.notifier import (
    EmailNotifier,
    NotificationDeliveryError,
    TelegramNotifier,
    get_notifier,
)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("JWT_SECRET", "telegram-test-secret-at-least-32-bytes")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-bot-token")
    monkeypatch.setenv("TELEGRAM_BOT_USERNAME", "finadvisor_test_bot")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "telegram-webhook-secret")
    monkeypatch.setattr(auth_module, "send_auth_email", lambda *args: None)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        test_client.app.state.sessions = sessions
        try:
            yield test_client
        finally:
            app.dependency_overrides.clear()
            Base.metadata.drop_all(engine)
            engine.dispose()


def register(client: TestClient, email: str, role: str = "tadbirkor") -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": "Telegram owner",
            "password": "StrongPass123!",
            "role": role,
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_notifier_selection_disables_telegram_without_a_bot_token() -> None:
    settings = load_settings({"NOTIFIER_PROVIDER": "telegram"})

    assert get_notifier(settings) is None
    assert isinstance(
        get_notifier(
            load_settings(
                {
                    "NOTIFIER_PROVIDER": "email",
                    "TELEGRAM_BOT_TOKEN": "unused-placeholder",
                }
            )
        ),
        EmailNotifier,
    )


def test_email_notifier_preserves_digest_and_alert_delivery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent_digest: list[tuple[object, ...]] = []
    sent_alert: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        "finadvisor_api.notifier.send_weekly_digest_email",
        lambda *args: sent_digest.append(args),
    )
    monkeypatch.setattr(
        "finadvisor_api.notifier.send_marketplace_email",
        lambda *args: sent_alert.append(args),
    )

    notifier = EmailNotifier()
    notifier.send_digest(
        email="owner@example.test",
        chat_id=None,
        locale="ru",
        health_score="76",
        actions=("One", "Two", "Three"),
        unsubscribe_url="https://app.example.test/unsubscribe",
        one_click_url="https://app.example.test/api/unsubscribe",
    )
    notifier.send_alert(
        email="owner@example.test",
        chat_id=None,
        locale="ru",
        subject="Сбой оплаты",
        body="Проверьте способ оплаты.",
    )

    assert sent_digest == [
        (
            "owner@example.test",
            "ru",
            "76",
            ("One", "Two", "Three"),
            "https://app.example.test/unsubscribe",
            "https://app.example.test/api/unsubscribe",
        )
    ]
    assert sent_alert == [
        (
            "owner@example.test",
            "ru",
            "Сбой оплаты",
            "Проверьте способ оплаты.",
        )
    ]


def test_telegram_notifier_sends_message_and_reports_delivery_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[tuple[str, dict[str, str]]] = []

    def post(url: str, *, json: dict[str, str], timeout: int) -> httpx.Response:
        requests.append((url, json))
        return httpx.Response(
            200,
            json={"ok": True},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("finadvisor_api.notifier.httpx.post", post)
    notifier = TelegramNotifier("test-token")
    notifier.send_digest(
        email="owner@example.test",
        chat_id="987654321",
        locale="en",
        health_score="82.5",
        actions=("Review costs", "Check cash flow", "Update prices"),
        unsubscribe_url="",
        one_click_url="",
    )
    assert requests[0][0] == "https://api.telegram.org/bottest-token/sendMessage"
    assert requests[0][1]["chat_id"] == "987654321"
    assert "Financial health score: 82.5" in requests[0][1]["text"]
    assert "Review costs" in requests[0][1]["text"]

    monkeypatch.setattr(
        "finadvisor_api.notifier.httpx.post",
        lambda *args, **kwargs: httpx.Response(
            200,
            json={"ok": False},
            request=httpx.Request("POST", "https://api.telegram.org"),
        ),
    )
    with pytest.raises(NotificationDeliveryError, match="delivery failed"):
        notifier.send_alert(
            email="owner@example.test",
            chat_id="987654321",
            locale="en",
            subject="Account alert",
            body="A prepared alert.",
        )


def test_owner_can_link_and_unlink_only_after_verified_private_start(
    client: TestClient,
) -> None:
    owner_auth = register(client, "telegram-owner@example.com")
    accountant_auth = register(
        client, "telegram-accountant@example.com", role="buxgalter"
    )
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json() == {"enabled": True, "connected": False, "provider": "email"}
    assert client.post(
        "/notifications/telegram/link", headers=accountant_auth
    ).status_code == 403

    link = client.post("/notifications/telegram/link", headers=owner_auth)
    assert link.status_code == 200
    assert link.json()["url"].startswith("https://t.me/finadvisor_test_bot?")
    token = parse_qs(urlsplit(link.json()["url"]).query)["start"][0]
    update = {
        "message": {
            "text": f"/start {token}",
            "chat": {"id": 1234567890123, "type": "private"},
        }
    }

    assert client.post(
        "/notifications/telegram/webhook",
        headers={"X-Telegram-Bot-Api-Secret-Token": "invalid"},
        json=update,
    ).status_code == 403
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json()["connected"] is False
    assert client.post(
        "/notifications/telegram/webhook",
        headers={"X-Telegram-Bot-Api-Secret-Token": "telegram-webhook-secret"},
        json=update,
    ).json() == {"ok": True}
    replay = {
        "message": {
            "text": f"/start {token}",
            "chat": {"id": 987654321, "type": "private"},
        }
    }
    assert client.post(
        "/notifications/telegram/webhook",
        headers={"X-Telegram-Bot-Api-Secret-Token": "telegram-webhook-secret"},
        json=replay,
    ).json() == {"ok": True}
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json()["connected"] is True

    with client.app.state.sessions() as db:
        owner = db.scalar(
            select(User).where(User.email == "telegram-owner@example.com")
        )
        assert owner is not None
        assert owner.telegram_chat_id == "1234567890123"
        assert owner.telegram_link_token_hash is None
        assert owner.telegram_link_expires_at is None

    assert client.delete(
        "/notifications/telegram/link", headers=owner_auth
    ).json() == {"connected": False}
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json()["connected"] is False


def test_telegram_link_requires_bot_configuration_and_ignores_group_start(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner_auth = register(client, "telegram-config@example.com")
    link = client.post("/notifications/telegram/link", headers=owner_auth)
    token = parse_qs(urlsplit(link.json()["url"]).query)["start"][0]
    assert client.post(
        "/notifications/telegram/webhook",
        headers={"X-Telegram-Bot-Api-Secret-Token": "telegram-webhook-secret"},
        json={
            "message": {
                "text": f"/start {token}",
                "chat": {"id": 123456789, "type": "group"},
            }
        },
    ).json() == {"ok": True}
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json()["connected"] is False

    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json()["enabled"] is False
    assert client.post(
        "/notifications/telegram/link", headers=owner_auth
    ).status_code == 503


def test_expired_telegram_link_token_cannot_link_a_chat(client: TestClient) -> None:
    owner_auth = register(client, "telegram-expired@example.com")
    link = client.post("/notifications/telegram/link", headers=owner_auth)
    token = parse_qs(urlsplit(link.json()["url"]).query)["start"][0]
    with client.app.state.sessions() as db:
        owner = db.scalar(
            select(User).where(User.email == "telegram-expired@example.com")
        )
        assert owner is not None
        owner.telegram_link_expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()

    response = client.post(
        "/notifications/telegram/webhook",
        headers={"X-Telegram-Bot-Api-Secret-Token": "telegram-webhook-secret"},
        json={
            "message": {
                "text": f"/start {token}",
                "chat": {"id": 987654321, "type": "private"},
            }
        },
    )

    assert response.json() == {"ok": True}
    assert client.get(
        "/notifications/telegram/status", headers=owner_auth
    ).json()["connected"] is False

