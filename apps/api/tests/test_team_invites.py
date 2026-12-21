from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import auth as auth_module
from finadvisor_api import team as team_module
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import User


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-at-least-32-bytes-long")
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
        test_client.app.state.sent_team_invites = []

        def capture_invite(email: str, locale: str, inviter: str, token: str) -> None:
            test_client.app.state.sent_team_invites.append(
                {"email": email, "locale": locale, "inviter": inviter, "token": token}
            )

        monkeypatch.setattr(team_module, "send_team_invite_email", capture_invite)
        try:
            yield test_client
        finally:
            app.dependency_overrides.clear()
            Base.metadata.drop_all(engine)
            engine.dispose()


def register(
    client: TestClient, email: str, role: str = "tadbirkor"
) -> tuple[dict[str, str], str]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": email.split("@")[0],
            "password": "StrongPass123!",
            "role": role,
        },
    )
    assert response.status_code == 201
    return (
        {"Authorization": f"Bearer {response.json()['access_token']}"},
        response.json()["user"]["id"],
    )


def set_plan(client: TestClient, email: str, plan: str) -> None:
    with client.app.state.sessions() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user.subscription_plan = plan
        db.commit()


def test_plan_limits_apply_and_owner_can_revoke_pending_invites(
    client: TestClient,
) -> None:
    owner_auth, _ = register(client, "free-owner@example.com")
    free_invite = client.post(
        "/team/invitations",
        headers=owner_auth,
        json={"email": "accountant@example.com"},
    )
    assert free_invite.status_code == 403
    assert free_invite.json()["detail"]["code"] == "team.seat_limit_reached"

    set_plan(client, "free-owner@example.com", "business")
    invited = client.post(
        "/team/invitations",
        headers=owner_auth,
        json={"email": "accountant@example.com"},
    )
    assert invited.status_code == 201
    assert invited.json()["role"] == "buxgalter"
    assert "token" not in invited.json()
    assert client.app.state.sent_team_invites[0]["email"] == "accountant@example.com"

    pending = client.get("/team/invitations", headers=owner_auth)
    assert pending.status_code == 200
    assert pending.json()["seat_limit"] == 3
    assert pending.json()["used_seats"] == 2
    assert pending.json()["items"][0]["status"] == "pending"

    revoked = client.delete(
        f"/team/invitations/{invited.json()['id']}", headers=owner_auth
    )
    assert revoked.status_code == 200
    assert revoked.json() == {"status": "revoked"}
    assert (
        client.post(
            "/team/invitations/accept",
            headers=register(client, "accountant@example.com", "buxgalter")[0],
            json={"token": client.app.state.sent_team_invites[0]["token"]},
        ).status_code
        == 410
    )


def test_accountant_acceptance_shares_owner_accounting_and_revocation_unlinks(
    client: TestClient,
) -> None:
    owner_auth, _ = register(client, "business-owner@example.com")
    set_plan(client, "business-owner@example.com", "business")
    accountant_auth, _ = register(client, "accountant@example.com", "buxgalter")
    invite = client.post(
        "/team/invitations",
        headers=owner_auth,
        json={"email": "accountant@example.com"},
    )
    assert invite.status_code == 201
    token = client.app.state.sent_team_invites[0]["token"]

    unrelated_auth, _ = register(client, "unrelated@example.com", "buxgalter")
    assert (
        client.post(
            "/team/invitations/accept",
            headers=unrelated_auth,
            json={"token": token},
        ).status_code
        == 403
    )
    accepted = client.post(
        "/team/invitations/accept",
        headers=accountant_auth,
        json={"token": token},
    )
    assert accepted.status_code == 200
    assert accepted.json() == {"status": "accepted"}

    owner_sale = client.post(
        "/accounting/sync/sales",
        headers=accountant_auth,
        json={
            "client_id": "shared-sale",
            "data": {"date": "2026-12-12", "amount": "1250"},
        },
    )
    assert owner_sale.status_code == 200
    assert client.get("/accounting/sales", headers=owner_auth).json()["items"][0][
        "data"
    ]["amount"] == "1250"

    revoked = client.delete(
        f"/team/invitations/{invite.json()['id']}", headers=owner_auth
    )
    assert revoked.status_code == 200
    assert client.get("/accounting/sales", headers=accountant_auth).json()["items"] == []
    assert (
        client.post(
            "/team/invitations/accept",
            headers=accountant_auth,
            json={"token": token},
        ).status_code
        == 410
    )


def test_pending_invitations_reserve_seats_and_role_is_owner_only(
    client: TestClient,
) -> None:
    accountant_auth, _ = register(client, "not-an-owner@example.com", "buxgalter")
    assert client.get("/team/invitations", headers=accountant_auth).status_code == 403

    owner_auth, _ = register(client, "seat-owner@example.com")
    set_plan(client, "seat-owner@example.com", "business")
    first = client.post(
        "/team/invitations",
        headers=owner_auth,
        json={"email": "first@example.com"},
    )
    second = client.post(
        "/team/invitations",
        headers=owner_auth,
        json={"email": "second@example.com"},
    )
    third = client.post(
        "/team/invitations",
        headers=owner_auth,
        json={"email": "third@example.com"},
    )
    assert first.status_code == second.status_code == 201
    assert third.status_code == 403
