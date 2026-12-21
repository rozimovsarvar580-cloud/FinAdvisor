import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import feedback_analysis, growth_plan
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import (
    AdvisorReport,
    AgentCommand,
    AgentDevice,
    FeedbackImport,
    FeedbackItem,
    User,
)

client = TestClient(app)
FINANCE_REPORT_ID = "growth-finance-report"
MARKET_REPORT_ID = "growth-market-report"
COMPETITOR_REPORT_ID = "growth-competitor-report"
FEEDBACK_IMPORT_ID = "growth-feedback-import"


@pytest.fixture
def growth_plan_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, ...]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    owner = User(
        id="growth-plan-owner",
        email="growth-plan-owner@example.com",
        name="Growth Plan Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    other_owner = User(
        id="growth-plan-other",
        email="growth-plan-other@example.com",
        name="Other Growth Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    with session_factory() as db:
        db.add_all([owner, other_owner])
        db.flush()
        db.add_all(
            [
                AdvisorReport(
                    id=FINANCE_REPORT_ID,
                    user_id=owner.id,
                    type="financial_management",
                    input={},
                    output={"summary": "Review the owner's supplied budget assumptions."},
                    sources=[],
                    assumptions=[],
                ),
                AdvisorReport(
                    id=MARKET_REPORT_ID,
                    user_id=owner.id,
                    type="market_brief",
                    input={},
                    output={"market_overview": [], "opportunities": []},
                    sources=[],
                    assumptions=[],
                ),
                AdvisorReport(
                    id=COMPETITOR_REPORT_ID,
                    user_id=owner.id,
                    type="competitor_advice",
                    input={},
                    output={"data_gaps": [], "improvement_backlog": []},
                    sources=[],
                    assumptions=[],
                ),
            ]
        )
        db.add(
            FeedbackImport(
                id=FEEDBACK_IMPORT_ID,
                owner_id=owner.id,
                source_format="text",
                original_content="Customer feedback",
            )
        )
        db.add_all(
            [
                FeedbackItem(
                    id="growth-feedback-item-1",
                    import_id=FEEDBACK_IMPORT_ID,
                    owner_id=owner.id,
                    sanitized_text="Customers ask for more convenient ordering.",
                    redacted_types=[],
                ),
                FeedbackItem(
                    id="growth-feedback-item-2",
                    import_id=FEEDBACK_IMPORT_ID,
                    owner_id=owner.id,
                    sanitized_text="Online ordering would help customers.",
                    redacted_types=[],
                ),
            ]
        )
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    @contextmanager
    def skip_usage_recording(*args, **kwargs):
        yield

    async def fake_classify(prompt: str, context: dict[str, object]) -> str:
        return json.dumps(
            {
                "classifications": [
                    {
                        "item_id": item["item_id"],
                        "theme": "ordering_delivery",
                        "sentiment": "negative",
                        "request_type": "convenience",
                        "free_tags": ["online ordering"],
                    }
                    for item in context["items"]
                ]
            }
        )

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        return json.dumps(_growth_draft())

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    for module in (feedback_analysis, growth_plan):
        monkeypatch.setattr(
            module,
            "reserve_ai_request",
            lambda *_args: date(2026, 12, 10),
        )
        monkeypatch.setattr(module, "capture_user_ai_usage", skip_usage_recording)
        monkeypatch.setattr(
            module,
            "get_ai_provider_status",
            lambda: SimpleNamespace(model="test-model"),
        )
    monkeypatch.setattr(feedback_analysis, "generate", fake_classify)
    monkeypatch.setattr(growth_plan, "generate", fake_generate)
    yield session_factory, owner, other_owner
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _growth_draft() -> dict[str, object]:
    return {
        "summary": "Validate the offer before preparing a careful launch.",
        "actions": [
            {
                "phase": "validation",
                "day": 7,
                "category": "product",
                "title": "Check the proposed offer",
                "action": "Ask a small group of target customers for feedback.",
                "responsible_role": "owner",
                "metric": "Relevant customer feedback",
            },
            {
                "phase": "validation",
                "day": 18,
                "category": "finance",
                "title": "Review the budget assumptions",
                "action": "Compare the supplied cost assumptions with current quotes.",
                "responsible_role": "accountant",
                "metric": "Budget assumptions reviewed",
            },
            {
                "phase": "launch",
                "day": 42,
                "category": "operations",
                "title": "Prepare the launch workflow",
                "action": "Test the opening workflow with the operating team.",
                "responsible_role": "manager",
                "metric": "Workflow issues identified",
            },
            {
                "phase": "launch",
                "day": 76,
                "category": "marketing",
                "title": "Review launch feedback",
                "action": "Collect customer feedback and decide which pilot to continue.",
                "responsible_role": "marketing",
                "metric": "Customer responses reviewed",
            },
        ],
    }


def _request() -> dict[str, object]:
    return {
        "mode": "start_business",
        "locale": "en",
        "start_date": "2027-01-04",
        "finance_report_id": FINANCE_REPORT_ID,
        "market_report_id": MARKET_REPORT_ID,
        "competitor_report_id": COMPETITOR_REPORT_ID,
        "feedback_import_id": FEEDBACK_IMPORT_ID,
        "responsible_roles": ["owner", "accountant", "manager", "marketing"],
    }


def _create_plan() -> dict[str, object]:
    response = client.post("/advisor/growth-plans", json=_request())
    assert response.status_code == 201
    return response.json()


def test_growth_plan_combines_owner_reports_and_calculates_dates(
    growth_plan_database,
):
    session_factory, _owner, _other_owner = growth_plan_database

    response = client.post("/advisor/growth-plans", json=_request())

    assert response.status_code == 201
    report_id = response.json()["id"]
    output = response.json()["output"]
    assert output["mode"] == "start_business"
    assert output["start_date"] == "2027-01-04"
    assert output["end_date"] == "2027-04-03"
    assert output["source_report_ids"] == {
        "finance": FINANCE_REPORT_ID,
        "market": MARKET_REPORT_ID,
        "competitor": COMPETITOR_REPORT_ID,
        "feedback": FEEDBACK_IMPORT_ID,
    }
    assert [action["phase"] for action in output["actions"]] == [
        "validation",
        "validation",
        "launch",
        "launch",
    ]
    assert output["actions"][0]["due_date"] == "2027-01-10"
    assert output["actions"][0]["responsible_role"] == "owner"
    assert output["actions"][0]["status"] == "not_started"
    with session_factory() as db:
        report = db.scalar(
            select(AdvisorReport).where(
                AdvisorReport.id == report_id,
                AdvisorReport.type == "growth_plan",
            )
        )
        assert report is not None
        assert report.user_id == "growth-plan-owner"


def test_growth_plan_tracks_actions_and_weekly_reviews(growth_plan_database):
    _session_factory, _owner, _other_owner = growth_plan_database
    plan = _create_plan()
    report_id = plan["id"]
    action_id = plan["output"]["actions"][0]["id"]

    updated = client.patch(
        f"/advisor/growth-plans/{report_id}/actions/{action_id}",
        json={"status": "in_progress", "progress_note": "Customer interviews started."},
    )
    assert updated.status_code == 200
    assert updated.json()["output"]["actions"][0]["status"] == "in_progress"

    review_payload = {
        "week_start": "2027-01-04",
        "wins": ["Initial customer conversations completed."],
        "blockers": [],
        "next_week_focus": "Continue validating the offer.",
        "metric_observations": [
            {"metric": "Relevant customer feedback", "observed_value": "Several comments"}
        ],
    }
    review = client.post(
        f"/advisor/growth-plans/{report_id}/weekly-reviews",
        json=review_payload,
    )
    assert review.status_code == 201
    assert review.json()["output"]["weekly_reviews"][0]["week_start"] == "2027-01-04"

    duplicate = client.post(
        f"/advisor/growth-plans/{report_id}/weekly-reviews",
        json=review_payload,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "growth_plan.review_already_exists"


def test_growth_plan_is_owner_scoped(growth_plan_database, monkeypatch: pytest.MonkeyPatch):
    _session_factory, _owner, other_owner = growth_plan_database
    plan = _create_plan()
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other_owner)

    response = client.get(f"/advisor/growth-plans/{plan['id']}")

    assert response.status_code == 404
    assert response.json()["detail"] == "growth_plan.not_found"


def test_growth_plan_rejects_foreign_source_reports(growth_plan_database):
    payload = _request()
    payload["finance_report_id"] = "not-owned-finance-report"

    response = client.post("/advisor/growth-plans", json=payload)

    assert response.status_code == 404
    assert response.json()["detail"] == "growth_plan.source_report_not_found"


def test_start_business_plan_requires_validation_before_launch(
    growth_plan_database,
    monkeypatch: pytest.MonkeyPatch,
):
    draft = _growth_draft()
    draft["actions"][0]["day"] = 60
    draft["actions"][2]["day"] = 40
    monkeypatch.setattr(
        growth_plan,
        "generate",
        lambda *_args: _json_async(draft),
    )

    response = client.post("/advisor/growth-plans", json=_request())

    assert response.status_code == 502
    assert response.json()["detail"] == "growth_plan.invalid_ai_response"


def test_grow_business_plan_uses_growth_actions_only(
    growth_plan_database,
    monkeypatch: pytest.MonkeyPatch,
):
    draft = _growth_draft()
    for action in draft["actions"]:
        action["phase"] = "growth"
    monkeypatch.setattr(
        growth_plan,
        "generate",
        lambda *_args: _json_async(draft),
    )
    payload = _request()
    payload["mode"] = "grow_business"

    response = client.post("/advisor/growth-plans", json=payload)

    assert response.status_code == 201
    assert {action["phase"] for action in response.json()["output"]["actions"]} == {
        "growth"
    }


async def _json_async(value: dict[str, object]) -> str:
    return json.dumps(value)


def test_agent_synergy_queues_owner_growth_plan(growth_plan_database):
    session_factory, _owner, _other_owner = growth_plan_database
    plan = _create_plan()

    response = client.post(
        f"/advisor/growth-plans/{plan['id']}/agent-synergy",
        json={},
    )

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    with session_factory() as db:
        command = db.scalar(
            select(AgentCommand).where(
                AgentCommand.id == response.json()["command_id"]
            )
        )
        assert command is not None
        assert command.owner_email == "growth-plan-owner@example.com"
        assert command.name == "generate_growth_plan"
        assert command.input_data["growth_plan_report_id"] == plan["id"]


def test_agent_synergy_requires_an_owner_scoped_device(growth_plan_database):
    session_factory, _owner, _other_owner = growth_plan_database
    plan = _create_plan()
    with session_factory() as db:
        db.add_all(
            [
                AgentDevice(
                    id="growth-plan-owner-device",
                    owner_email="growth-plan-owner@example.com",
                    name="Owner device",
                ),
                AgentDevice(
                    id="growth-plan-other-device",
                    owner_email="growth-plan-other@example.com",
                    name="Other device",
                ),
            ]
        )
        db.commit()

    allowed = client.post(
        f"/advisor/growth-plans/{plan['id']}/agent-synergy",
        json={"device_id": "growth-plan-owner-device"},
    )
    denied = client.post(
        f"/advisor/growth-plans/{plan['id']}/agent-synergy",
        json={"device_id": "growth-plan-other-device"},
    )

    assert allowed.status_code == 202
    assert denied.status_code == 404
    assert denied.json()["detail"] == "agent.device_not_found"


def test_agent_synergy_requires_business_plan_feature(
    growth_plan_database,
):
    _session_factory, owner, _other_owner = growth_plan_database
    plan = _create_plan()
    owner.subscription_plan = "pro"

    response = client.post(
        f"/advisor/growth-plans/{plan['id']}/agent-synergy",
        json={},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["feature"] == "agent_synergy"
