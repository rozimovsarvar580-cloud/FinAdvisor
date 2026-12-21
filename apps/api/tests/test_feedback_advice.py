import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import feedback_advice, feedback_analysis
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import AdvisorReport, FeedbackImport, FeedbackItem, User

client = TestClient(app)
COMPETITOR_REPORT_ID = "feedback-advice-competitor-report"
COMPETITOR_ID = "feedback-advice-competitor"


@pytest.fixture
def advice_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, ...]]:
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
        id="feedback-advice-owner",
        email="feedback-advice-owner@example.com",
        name="Feedback Advice Owner",
        role="tadbirkor",
    )
    other_owner = User(
        id="feedback-advice-other",
        email="feedback-advice-other@example.com",
        name="Other Feedback Owner",
        role="tadbirkor",
    )
    with session_factory() as db:
        db.add_all([owner, other_owner])
        db.flush()
        feedback_import = FeedbackImport(
            id="feedback-advice-import",
            owner_id=owner.id,
            source_format="text",
            original_content="Customer feedback",
        )
        db.add(feedback_import)
        db.add_all(
            [
                FeedbackItem(
                    id="feedback-advice-item-1",
                    import_id=feedback_import.id,
                    owner_id=owner.id,
                    sanitized_text="The wait is long; please improve service.",
                    redacted_types=[],
                ),
                FeedbackItem(
                    id="feedback-advice-item-2",
                    import_id=feedback_import.id,
                    owner_id=owner.id,
                    sanitized_text="The queue is slow and makes ordering difficult.",
                    redacted_types=[],
                ),
            ]
        )
        db.add(
            AdvisorReport(
                id=COMPETITOR_REPORT_ID,
                user_id=owner.id,
                type="competitor_advice",
                input={},
                output={
                    "data_gaps": [
                        {
                            "competitor_id": COMPETITOR_ID,
                            "dimension": "service",
                            "missing_business_data": True,
                            "missing_competitor_data": False,
                        },
                        {
                            "competitor_id": COMPETITOR_ID,
                            "dimension": "price",
                            "missing_business_data": False,
                            "missing_competitor_data": False,
                        },
                    ]
                },
                sources=[],
                assumptions=[],
            )
        )
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    @contextmanager
    def skip_usage_recording(*args, **kwargs):
        yield

    classification_contexts: list[dict[str, object]] = []
    advice_contexts: list[dict[str, object]] = []

    async def fake_classify(prompt: str, context: dict[str, object]) -> str:
        classification_contexts.append(context)
        return json.dumps(
            {
                "classifications": [
                    {
                        "item_id": item["item_id"],
                        "theme": "wait_time",
                        "sentiment": "negative",
                        "request_type": "service",
                        "free_tags": ["queue"],
                    }
                    for item in context["items"]
                ]
            }
        )

    async def fake_advice(prompt: str, context: dict[str, object]) -> str:
        advice_contexts.append(context)
        return json.dumps(_advice_draft())

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    for module in (feedback_analysis, feedback_advice):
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
    monkeypatch.setattr(feedback_advice, "generate", fake_advice)
    yield (
        session_factory,
        owner,
        other_owner,
        classification_contexts,
        advice_contexts,
    )
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _advice_draft() -> dict[str, object]:
    return {
        "actions": [
            {
                "category": "service",
                "feedback_themes": ["wait_time"],
                "action": "Review the order handoff process.",
                "expected_effect": "A clearer handoff may reduce perceived waiting; this is a hypothesis.",
                "cheap_pilot": "Test a visible pickup queue with one small group.",
                "metric": "Customer-reported wait experience",
                "competitor_gaps": [
                    {
                        "competitor_id": COMPETITOR_ID,
                        "dimension": "service",
                    }
                ],
            },
            {
                "category": "product",
                "feedback_themes": ["wait_time"],
                "action": "Offer a simpler advance-order option.",
                "expected_effect": "Advance ordering may improve convenience; this is a hypothesis.",
                "cheap_pilot": "Trial a manual pre-order list with regular customers.",
                "metric": "Completed advance orders",
                "competitor_gaps": [],
            },
            {
                "category": "marketing",
                "feedback_themes": ["wait_time"],
                "action": "Explain the pickup process in customer-facing materials.",
                "expected_effect": "Clear instructions may reduce uncertainty; this is a hypothesis.",
                "cheap_pilot": "Test one short instruction card at the counter.",
                "metric": "Questions about pickup",
                "competitor_gaps": [],
            },
        ]
    }


def _request() -> dict[str, object]:
    return {
        "locale": "en",
        "competitor_advice_report_id": COMPETITOR_REPORT_ID,
    }


def test_customer_improvements_are_hypotheses_with_pilots_and_metrics(
    advice_database,
):
    _session_factory, _owner, _other_owner, analysis_contexts, advice_contexts = (
        advice_database
    )

    response = client.post(
        "/feedback/imports/feedback-advice-import/improvement-advice",
        json=_request(),
    )

    assert response.status_code == 200
    result = response.json()["advice"]
    assert result["analysis"]["top_pain_points"][0]["count"] == 2
    assert len(result["actions"]) == 3
    first = result["actions"][0]
    assert first["expected_effect_basis_key"] == "feedbackAdvice.hypothesis"
    assert "hypothesis" in first["expected_effect"]
    assert first["cheap_pilot"]
    assert first["metric"]
    assert first["supporting_feedback_count"] == 2
    assert first["competitor_gaps"] == [
        {"competitor_id": COMPETITOR_ID, "dimension": "service"}
    ]
    assert advice_contexts[0]["competitor_gaps"] == [
        {"competitor_id": COMPETITOR_ID, "dimension": "service"}
    ]
    assert analysis_contexts[0]["items"][0]["text"].startswith("The wait")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("action", "This guarantees that service will improve."),
        ("metric", "Increase results by 20 percent."),
    ],
)
def test_feedback_advice_rejects_promises_and_invented_numbers(
    advice_database,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: str,
):
    async def invalid_advice(prompt: str, context: dict[str, object]) -> str:
        draft = _advice_draft()
        draft["actions"][0][field] = value
        return json.dumps(draft)

    monkeypatch.setattr(feedback_advice, "generate", invalid_advice)

    response = client.post(
        "/feedback/imports/feedback-advice-import/improvement-advice",
        json=_request(),
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "feedback_advice.invalid_ai_response"


def test_feedback_advice_rejects_unavailable_competitor_gap_references(
    advice_database,
    monkeypatch: pytest.MonkeyPatch,
):
    async def invalid_advice(prompt: str, context: dict[str, object]) -> str:
        draft = _advice_draft()
        draft["actions"][0]["competitor_gaps"] = [
            {"competitor_id": "invented-id", "dimension": "service"}
        ]
        return json.dumps(draft)

    monkeypatch.setattr(feedback_advice, "generate", invalid_advice)

    response = client.post(
        "/feedback/imports/feedback-advice-import/improvement-advice",
        json=_request(),
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "feedback_advice.invalid_ai_response"


def test_feedback_advice_hides_other_owners_competitor_report(
    advice_database,
    monkeypatch: pytest.MonkeyPatch,
):
    _session_factory, _owner, other_owner, _analysis_contexts, advice_contexts = (
        advice_database
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other_owner)

    response = client.post(
        "/feedback/imports/feedback-advice-import/improvement-advice",
        json=_request(),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "feedback.import_not_found"
    assert advice_contexts == []


def test_feedback_advice_rejects_other_owner_competitor_gap_report(
    advice_database,
    monkeypatch: pytest.MonkeyPatch,
):
    session_factory, _owner, other_owner, _analysis_contexts, advice_contexts = (
        advice_database
    )
    with session_factory() as db:
        report = db.get(AdvisorReport, COMPETITOR_REPORT_ID)
        assert report is not None
        report.user_id = other_owner.id
        db.commit()

    response = client.post(
        "/feedback/imports/feedback-advice-import/improvement-advice",
        json=_request(),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "feedback_advice.competitor_report_not_found"
    )
    assert advice_contexts == []
