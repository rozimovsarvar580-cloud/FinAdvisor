from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import auth as auth_module
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import AdvisorReport, User
from finadvisor_api.weekly_digest import run_weekly_digests


class RecordingNotifier:
    requires_unsubscribe = True
    requires_chat_id = False

    def __init__(self) -> None:
        self.sent: list[dict[str, object]] = []

    def send_digest(self, **message: object) -> None:
        self.sent.append(message)

    def send_alert(self, **message: str) -> None:
        return None


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("JWT_SECRET", "weekly-digest-test-secret-at-least-32-bytes")
    monkeypatch.setenv("NEXTAUTH_URL", "https://app.example.test")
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


def register(
    client: TestClient, email: str, role: str = "tadbirkor"
) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": "Digest owner",
            "password": "StrongPass123!",
            "role": role,
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def add_financial_report(
    client: TestClient,
    email: str,
    *,
    created_at: datetime,
    score: str = "82.5",
    actions: tuple[str, ...] = ("Review costs", "Check cash flow", "Update prices"),
) -> None:
    with client.app.state.sessions() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        db.add(
            AdvisorReport(
                user_id=user.id,
                type="financial_management",
                input={"health_check": {"overall_score": score}},
                output={
                    "recommendations": [{"title": action} for action in actions]
                },
                sources=[],
                assumptions=[],
                created_at=created_at,
            )
        )
        db.commit()


def test_digest_preferences_are_owner_scoped_and_unsubscribe_is_one_click(
    client: TestClient,
) -> None:
    owner_auth = register(client, "digest-owner@example.com")
    accountant_auth = register(
        client, "digest-accountant@example.com", role="buxgalter"
    )
    assert client.get(
        "/weekly-digest/preferences", headers=owner_auth
    ).json() == {"opt_in": False}
    assert (
        client.put(
            "/weekly-digest/preferences",
            headers=accountant_auth,
            json={"opt_in": True},
        ).status_code
        == 403
    )

    enabled = client.put(
        "/weekly-digest/preferences",
        headers=owner_auth,
        json={"opt_in": True},
    )
    assert enabled.status_code == 200
    assert enabled.json() == {"opt_in": True}

    now = datetime(2026, 12, 14, 12, tzinfo=UTC)
    add_financial_report(
        client,
        "digest-owner@example.com",
        created_at=now - timedelta(hours=1),
    )
    notifier = RecordingNotifier()
    with client.app.state.sessions() as db:
        result = run_weekly_digests(db, now=now, notifier=notifier)
    assert (result.sent, result.skipped) == (1, 0)
    assert len(notifier.sent) == 1
    digest = notifier.sent[0]
    assert (digest["email"], digest["locale"], digest["health_score"]) == (
        "digest-owner@example.com",
        "uz",
        "82.5",
    )
    assert digest["actions"] == ("Review costs", "Check cash flow", "Update prices")
    assert "weekly-digest/unsubscribe?token=" in str(digest["unsubscribe_url"])
    token = parse_qs(urlsplit(str(digest["unsubscribe_url"])).query)["token"][0]

    unsubscribed = client.get(
        "/weekly-digest/unsubscribe", params={"token": token}
    )
    assert unsubscribed.status_code == 200
    assert unsubscribed.json() == {"status": "unsubscribed"}
    assert client.get(
        "/weekly-digest/preferences", headers=owner_auth
    ).json() == {"opt_in": False}
    assert client.post(
        "/weekly-digest/unsubscribe", params={"token": token}
    ).json() == {"status": "unsubscribed"}
    assert "api/weekly-digest/unsubscribe?token=" in str(digest["one_click_url"])


def test_weekly_job_uses_a_fake_clock_and_sends_only_once_per_week(
    client: TestClient,
) -> None:
    owner_auth = register(client, "weekly-once@example.com")
    client.put(
        "/weekly-digest/preferences",
        headers=owner_auth,
        json={"opt_in": True},
    )
    now = datetime(2026, 12, 16, 9, tzinfo=UTC)
    add_financial_report(
        client,
        "weekly-once@example.com",
        created_at=now - timedelta(days=1),
    )
    notifier = RecordingNotifier()
    with client.app.state.sessions() as db:
        first = run_weekly_digests(
            db, now=now, notifier=notifier
        )
        second = run_weekly_digests(
            db, now=now + timedelta(days=1), notifier=notifier
        )

    assert first.sent == 1
    assert second.sent == 0
    assert second.skipped == 1
    assert len(notifier.sent) == 1


@pytest.mark.parametrize(
    ("score", "actions"),
    [
        ("not-a-score", ("One", "Two", "Three")),
        ("101", ("One", "Two", "Three")),
        ("50", ("Only one",)),
    ],
)
def test_weekly_job_skips_reports_without_three_valid_digest_items(
    client: TestClient, score: str, actions: tuple[str, ...]
) -> None:
    owner_auth = register(client, f"invalid-{score}@example.com")
    client.put(
        "/weekly-digest/preferences",
        headers=owner_auth,
        json={"opt_in": True},
    )
    now = datetime(2026, 12, 14, 12, tzinfo=UTC)
    add_financial_report(
        client,
        f"invalid-{score}@example.com",
        created_at=now - timedelta(hours=1),
        score=score,
        actions=actions,
    )
    notifier = RecordingNotifier()
    with client.app.state.sessions() as db:
        result = run_weekly_digests(
            db, now=now, notifier=notifier
        )

    assert result.sent == 0
    assert result.skipped == 1
    assert notifier.sent == []


def test_weekly_job_skips_missing_or_stale_reports(client: TestClient) -> None:
    owner_auth = register(client, "no-report@example.com")
    client.put(
        "/weekly-digest/preferences",
        headers=owner_auth,
        json={"opt_in": True},
    )
    now = datetime(2026, 12, 14, 12, tzinfo=UTC)
    add_financial_report(
        client,
        "no-report@example.com",
        created_at=now - timedelta(days=8),
    )
    with client.app.state.sessions() as db:
        result = run_weekly_digests(
            db, now=now, notifier=RecordingNotifier()
        )

    assert (result.sent, result.skipped) == (0, 1)


def test_weekly_job_requires_timezone_aware_clock(client: TestClient) -> None:
    naive_now = datetime(2026, 12, 14, 12, tzinfo=UTC).replace(tzinfo=None)
    with client.app.state.sessions() as db, pytest.raises(
        ValueError, match="timezone-aware"
    ):
        run_weekly_digests(db, now=naive_now)


def test_invalid_unsubscribe_token_is_rejected(client: TestClient) -> None:
    response = client.get(
        "/weekly-digest/unsubscribe", params={"token": "not-a-valid-token"}
    )

    assert response.status_code == 400
