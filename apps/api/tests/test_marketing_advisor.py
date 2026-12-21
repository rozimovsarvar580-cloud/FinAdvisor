import json
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import marketing_advisor
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import AdvisorReport, User
from finadvisor_api.safety import contains_guarantee_language

client = TestClient(app)


@pytest.fixture
def marketing_advisor_database(monkeypatch: pytest.MonkeyPatch):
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
        id="marketing-advisor-owner",
        email="marketing-advisor-owner@example.com",
        name="Marketing Advisor Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    investor = User(
        id="marketing-advisor-investor",
        email="marketing-advisor-investor@example.com",
        name="Marketing Advisor Investor",
        role="investor",
        subscription_plan="business",
    )
    with session_factory() as db:
        db.add_all([owner, investor])
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    @contextmanager
    def skip_usage_recording(*args, **kwargs):
        yield

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        return json.dumps(_draft_payload())

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    monkeypatch.setattr(
        marketing_advisor,
        "reserve_ai_request",
        lambda *_args: date(2026, 12, 10),
    )
    monkeypatch.setattr(
        marketing_advisor,
        "capture_user_ai_usage",
        skip_usage_recording,
    )
    monkeypatch.setattr(
        marketing_advisor,
        "get_ai_provider_status",
        lambda: SimpleNamespace(model="test-model"),
    )
    monkeypatch.setattr(marketing_advisor, "generate", fake_generate)
    yield session_factory, owner, investor
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _draft_payload() -> dict[str, object]:
    return {
        "positioning": "A neighborhood lunch option focused on dependable service.",
        "value_proposition": "Convenient meals shaped around the needs shared by the owner.",
        "target_segments": ["Nearby office teams"],
        "channel_suggestions": [
            {
                "channel": "Community referrals",
                "rationale": "Test recommendations with nearby customers.",
                "pilot": "Invite a small group to share feedback.",
            }
        ],
        "plan": [
            {
                "days": 30,
                "focus": "Learn which message resonates.",
                "actions": ["Run a small message test."],
            },
            {
                "days": 60,
                "focus": "Refine the best-performing message.",
                "actions": ["Review feedback and adjust the offer."],
            },
            {
                "days": 90,
                "focus": "Decide whether to continue the pilot.",
                "actions": ["Compare measured results with the owner's goals."],
            },
        ],
        "kpis": [
            {
                "name": "Qualified inquiries",
                "definition": "Count inquiries that match the selected customer segment.",
                "review_cadence": "Review regularly during the pilot.",
            }
        ],
        "market_share_hypotheses": [
            {
                "hypothesis": "A clearer lunch offer may attract nearby office teams.",
                "cheap_pilot": "Test the offer with a small opt-in customer group.",
                "metric": "Qualified inquiries",
            }
        ],
    }


def _request() -> dict[str, object]:
    return {
        "locale": "en",
        "business_name": "Lunch House",
        "sector": "restaurant",
        "location": "Tashkent",
        "offer": "Weekday lunch",
        "target_segments": ["Nearby office teams"],
        "total_budget": "90000",
        "currency": "UZS",
        "channels": [
            {
                "channel": "Social",
                "cac": "1000",
                "conversion_rate_percent": "5",
            },
            {
                "channel": "Referral",
                "cac": "2000",
                "conversion_rate_percent": "20",
            },
        ],
    }


def _all_output_strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _all_output_strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _all_output_strings(item)]
    return []


def test_marketing_advisor_uses_finance_engine_budget_and_persists_report(
    marketing_advisor_database,
):
    session_factory, _owner, _investor = marketing_advisor_database

    response = client.post("/advisor/marketing-plan", json=_request())

    assert response.status_code == 201
    report = response.json()
    assert report["type"] == "marketing_advisor"
    output = report["output"]
    assert output["allocation_method_key"] == "marketingAdvisor.budgetMethod"
    assert output["currency"] == "UZS"
    assert [phase["days"] for phase in output["plan"]] == [30, 60, 90]
    assert sum(
        Decimal(item["allocation_share_percent"])
        for item in output["budget_split"]
    ) == Decimal(100)
    assert Decimal(output["budget_split"][1]["allocated_budget"]) == (
        Decimal(output["budget_split"][0]["allocated_budget"]) * 2
    )
    assert sum(
        Decimal(item["allocated_budget"]) for item in output["budget_split"]
    ) == Decimal(output["total_budget"])
    generated_prose = {
        key: output[key]
        for key in (
            "positioning",
            "value_proposition",
            "target_segments",
            "channel_suggestions",
            "plan",
            "kpis",
            "market_share_hypotheses",
        )
    }
    assert not any(
        contains_guarantee_language(text)
        or marketing_advisor._NUMBER_PATTERN.search(text)
        for text in _all_output_strings(generated_prose)
    )

    with session_factory() as db:
        stored = db.scalar(
            select(AdvisorReport).where(AdvisorReport.type == "marketing_advisor")
        )
        assert stored is not None
        assert stored.user_id == "marketing-advisor-owner"
        assert stored.assumptions == [
            {"key": "marketingAdvisor.channelAssumptions"},
            {"key": "marketingAdvisor.budgetMethod"},
        ]


def test_marketing_advisor_rejects_guarantee_language(
    marketing_advisor_database,
    monkeypatch: pytest.MonkeyPatch,
):
    async def invalid_generate(prompt: str, context: dict[str, object]) -> str:
        draft = _draft_payload()
        draft["positioning"] = "This approach guarantees growth."
        return json.dumps(draft)

    monkeypatch.setattr(marketing_advisor, "generate", invalid_generate)

    response = client.post("/advisor/marketing-plan", json=_request())

    assert response.status_code == 502
    assert response.json()["detail"] == "marketing_advisor.guarantee_language"


def test_marketing_advisor_rejects_invented_numeric_claims(
    marketing_advisor_database,
    monkeypatch: pytest.MonkeyPatch,
):
    async def invalid_generate(prompt: str, context: dict[str, object]) -> str:
        draft = _draft_payload()
        draft["positioning"] = "This offer can attract 500 new customers."
        return json.dumps(draft)

    monkeypatch.setattr(marketing_advisor, "generate", invalid_generate)

    response = client.post("/advisor/marketing-plan", json=_request())

    assert response.status_code == 502
    assert response.json()["detail"] == "marketing_advisor.unsupported_numeric_claim"


def test_marketing_advisor_requires_an_owner_role(
    marketing_advisor_database,
    monkeypatch: pytest.MonkeyPatch,
):
    _session_factory, _owner, investor = marketing_advisor_database
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: investor)

    response = client.post("/advisor/marketing-plan", json=_request())

    assert response.status_code == 403
    assert response.json()["detail"] == "advisor.owner_required"


def test_marketing_advisor_rejects_duplicate_channels_and_float_money():
    duplicate_channels = _request()
    duplicate_channels["channels"] = [
        {"channel": "Social", "cac": "1", "conversion_rate_percent": "1"},
        {"channel": "social", "cac": "2", "conversion_rate_percent": "2"},
    ]
    with pytest.raises(ValueError):
        marketing_advisor.MarketingAdvisorRequest.model_validate(duplicate_channels)

    float_budget = _request()
    float_budget["total_budget"] = 90000.0
    with pytest.raises(ValueError):
        marketing_advisor.MarketingAdvisorRequest.model_validate(float_budget)


def test_marketing_advisor_rejects_zero_conversion_assumptions(
    marketing_advisor_database,
):
    payload = _request()
    payload["channels"] = [
        {"channel": "Social", "cac": "1000", "conversion_rate_percent": "0"}
    ]

    response = client.post("/advisor/marketing-plan", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "marketing_advisor.invalid_budget_assumptions"
