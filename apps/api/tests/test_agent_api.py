import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import auth as auth_module
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import User


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-at-least-32-bytes-long")
    monkeypatch.setattr(auth_module, "send_auth_email", lambda *args: None)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app.state.test_session_factory = testing_session_local

    def override_get_db():
        with testing_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def register_user(
    client: TestClient,
    email: str,
    role: str = "tadbirkor",
) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": "Restaurant Owner",
            "password": "StrongPass123!",
            "role": role,
        },
    )
    assert response.status_code == 201
    with client.app.state.test_session_factory() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user.subscription_plan = "business"
        db.commit()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_agent_routes_require_a_valid_user_session(client: TestClient) -> None:
    assert client.get("/agent/devices").status_code == 401
    assert client.get("/agent/commands").status_code == 401
    assert client.post("/agent/devices", json={"name": "Office PC"}).status_code == 401
    assert (
        client.post(
            "/agent/commands/sync-statement",
            json={"device_id": "device-unknown"},
        ).status_code
        == 401
    )


def test_devices_and_sync_commands_persist_and_are_owner_scoped(
    client: TestClient,
) -> None:
    owner_headers = register_user(client, "owner@example.com")
    other_headers = register_user(client, "other@example.com")

    device_response = client.post(
        "/agent/devices",
        json={"name": "  Office PC  "},
        headers=owner_headers,
    )
    assert device_response.status_code == 201
    device = device_response.json()
    assert device["name"] == "Office PC"

    command_response = client.post(
        "/agent/commands/sync-statement",
        json={"device_id": device["id"]},
        headers=owner_headers,
    )
    assert command_response.status_code == 202
    command = command_response.json()
    assert command["name"] == "sync_statement"
    assert command["status"] == "queued"

    history = client.get("/agent/commands", headers=owner_headers)
    assert [item["id"] for item in history.json()["items"]] == [command["id"]]
    assert client.get("/agent/devices", headers=other_headers).json()["items"] == []

    cross_owner_sync = client.post(
        "/agent/commands/sync-statement",
        json={"device_id": device["id"]},
        headers=other_headers,
    )
    assert cross_owner_sync.status_code == 404


def test_only_business_owners_and_accountants_can_register_devices(
    client: TestClient,
) -> None:
    investor_headers = register_user(client, "investor@example.com", role="investor")

    response = client.post(
        "/agent/devices",
        json={"name": "Personal PC"},
        headers=investor_headers,
    )
    assert response.status_code == 403


def test_owner_commands_execute_and_return_persisted_results(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from finadvisor_api import agent

    seen: dict[str, object] = {}

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        seen["prompt"] = prompt
        seen["context"] = context
        return "Based on the supplied report, review monthly expenses."

    monkeypatch.setattr(agent, "generate", fake_generate)
    owner_headers = register_user(client, "commands@example.com")
    response = client.post("/agent/commands", headers=owner_headers, json={"name": "explain_this_month"})
    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "completed"
    assert result["result"] == "Based on the supplied report, review monthly expenses."
    history = client.get("/agent/commands", headers=owner_headers).json()["items"]
    assert history[0]["id"] == result["id"]
    assert history[0]["result"] == result["result"]
    assert "accounting_report" in seen["context"]


def test_advisor_commands_use_owner_data_and_persist_summaries(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import UTC, datetime

    from finadvisor_api import agent
    from finadvisor_api.models import (
        AccountingRecord,
        Competitor,
        FeedbackImport,
        FeedbackItem,
    )

    owner_headers = register_user(client, "advisor-owner@example.com")
    register_user(client, "advisor-other@example.com")
    with client.app.state.test_session_factory() as db:
        owner = db.scalar(select(User).where(User.email == "advisor-owner@example.com"))
        other = db.scalar(select(User).where(User.email == "advisor-other@example.com"))
        assert owner is not None
        assert other is not None
        today = datetime.now(UTC).date().isoformat()
        db.add_all(
            [
                AccountingRecord(
                    id="advisor-owner-sale",
                    owner_id=owner.id,
                    resource="sales",
                    client_id="owner-sale",
                    data={"date": today, "amount": "100000"},
                ),
                AccountingRecord(
                    id="advisor-other-sale",
                    owner_id=other.id,
                    resource="sales",
                    client_id="other-sale",
                    data={"date": today, "amount": "900000"},
                ),
                Competitor(
                    id="advisor-owner-competitor",
                    owner_id=owner.id,
                    name="Alpha Business",
                    url="https://example.com/alpha",
                    location="Tashkent",
                    offer="Published offer",
                    notes="Source notes for the owner competitor.",
                    price_points=[],
                    strengths=[],
                    weaknesses=[],
                    source_refs=[],
                ),
                Competitor(
                    id="advisor-other-competitor",
                    owner_id=other.id,
                    name="Other Business",
                    url="https://example.com/other",
                    location="Tashkent",
                    offer="Other offer",
                    notes="Must not be included.",
                    price_points=[],
                    strengths=[],
                    weaknesses=[],
                    source_refs=[],
                ),
                FeedbackImport(
                    id="advisor-owner-feedback",
                    owner_id=owner.id,
                    source_format="text",
                    original_content="Owner feedback",
                ),
                FeedbackItem(
                    id="advisor-owner-feedback-item",
                    import_id="advisor-owner-feedback",
                    owner_id=owner.id,
                    sanitized_text="Customers asked for clearer service updates.",
                ),
                FeedbackImport(
                    id="advisor-other-feedback",
                    owner_id=other.id,
                    source_format="text",
                    original_content="Other feedback",
                ),
                FeedbackItem(
                    id="advisor-other-feedback-item",
                    import_id="advisor-other-feedback",
                    owner_id=other.id,
                    sanitized_text="Other owner's private feedback.",
                ),
            ]
        )
        db.commit()

    captures: list[tuple[str, dict[str, object]]] = []

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        captures.append((prompt, context))
        return "Summary of the supplied owner data."

    monkeypatch.setattr(agent, "generate", fake_generate)

    responses = [
        client.post(
            "/agent/commands",
            headers=owner_headers,
            json={"name": "weekly_health_check", "locale": "en"},
        ),
        client.post(
            "/agent/commands",
            headers=owner_headers,
            json={"name": "competitor_update", "locale": "en"},
        ),
        client.post(
            "/agent/commands",
            headers=owner_headers,
            json={"name": "customer_feedback_summary", "locale": "en"},
        ),
    ]

    assert all(response.status_code == 201 for response in responses)
    assert all(response.json()["status"] == "completed" for response in responses)
    assert all(
        response.json()["result"] == "Summary of the supplied owner data."
        for response in responses
    )
    weekly_context = captures[0][1]
    accounting_report = weekly_context["accounting_report"]
    assert isinstance(accounting_report, dict)
    assert accounting_report["period"] == "week"
    assert accounting_report["revenue"] == "100000.00"
    competitor_context = captures[1][1]
    competitor_data = competitor_context["saved_competitors"]
    assert isinstance(competitor_data, list)
    assert len(competitor_data) == 1
    assert isinstance(competitor_data[0], dict)
    assert competitor_data[0]["url"] == "https://example.com/alpha"
    assert "untrusted data" in captures[1][0]
    feedback_context = captures[2][1]
    assert feedback_context["item_count"] == 1
    feedback_items = feedback_context["feedback_items"]
    assert isinstance(feedback_items, list)
    assert isinstance(feedback_items[0], dict)
    assert feedback_items[0]["text"] == "Customers asked for clearer service updates."
    assert "Other owner's private feedback." not in str(captures)

    history = client.get("/agent/commands", headers=owner_headers).json()["items"]
    assert {item["name"] for item in history} == {
        "weekly_health_check",
        "competitor_update",
        "customer_feedback_summary",
    }
    assert all(item["result"] == "Summary of the supplied owner data." for item in history)


def test_accountant_cannot_issue_owner_commands(client: TestClient) -> None:
    headers = register_user(client, "accountant-command@example.com", role="buxgalter")
    response = client.post("/agent/commands", headers=headers, json={"name": "generate_report"})
    assert response.status_code == 403


def test_device_name_must_contain_non_whitespace_text(client: TestClient) -> None:
    headers = register_user(client, "blank@example.com")

    response = client.post(
        "/agent/devices",
        json={"name": "   "},
        headers=headers,
    )

    assert response.status_code == 422
