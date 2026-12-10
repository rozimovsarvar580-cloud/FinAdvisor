import json
from contextlib import contextmanager
from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import market_brief, research
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import AdvisorReport, User

client = TestClient(app)
SOURCE_URL = "https://example.com/market-survey"


@pytest.fixture
def market_brief_database(monkeypatch: pytest.MonkeyPatch):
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
        id="market-brief-owner",
        email="market-brief-owner@example.com",
        name="Market Brief Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    with session_factory() as db:
        db.add(owner)
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    source = research.ResearchSource(
        url=SOURCE_URL,
        title="Market survey",
        content="A 2024 survey reported typical spending of 25000 UZS.",
        retrieved_at=datetime(2026, 12, 10, tzinfo=UTC),
    )
    provider = research.FakeResearchProvider([source])

    @contextmanager
    def skip_usage_recording(*args, **kwargs):
        yield

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        return json.dumps(_draft_payload())

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    monkeypatch.setitem(
        app.dependency_overrides,
        research.get_research_provider,
        lambda: provider,
    )
    monkeypatch.setattr(
        market_brief,
        "reserve_ai_request",
        lambda *_args: date(2026, 12, 10),
    )
    monkeypatch.setattr(market_brief, "capture_user_ai_usage", skip_usage_recording)
    monkeypatch.setattr(
        market_brief,
        "get_ai_provider_status",
        lambda: SimpleNamespace(model="test-model"),
    )
    monkeypatch.setattr(market_brief, "generate", fake_generate)
    yield session_factory, owner, provider
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _draft_payload() -> dict[str, object]:
    return {
        "market_overview": [
            {
                "text": "A 2024 survey reported typical spending of 25000 UZS.",
                "source_urls": [SOURCE_URL],
            },
            {
                "text": "Demand may respond to weekday traffic.",
                "source_urls": [],
            },
            {
                "text": "Demand may grow by 18 percent.",
                "source_urls": ["https://invented.example/fake"],
            },
        ],
        "demand_drivers": [],
        "customer_segments": [],
        "channels": [],
        "price_ranges_seen": [],
        "regulations_to_check": [],
        "risks": [],
        "opportunities": [],
    }


def _request() -> dict[str, str]:
    return {
        "locale": "en",
        "sector": "restaurant",
        "location": "Tashkent",
        "target_customer": "office workers",
        "offer": "weekday lunch menu",
    }


def test_market_brief_sources_and_labels_unsupported_claims(market_brief_database):
    session_factory, _owner, provider = market_brief_database

    response = client.post("/advisor/market-brief", json=_request())

    assert response.status_code == 201
    output = response.json()["output"]
    assert output["research_available"] is True
    sourced = output["market_overview"][0]
    assert sourced["is_assumption"] is False
    assert sourced["sources"][0]["url"] == SOURCE_URL
    assert sourced["sources"][0]["retrieved_at"] == "2026-12-10T00:00:00Z"
    unsupported = output["market_overview"][1]
    assert unsupported["is_assumption"] is True
    assert unsupported["sources"] == []
    assert len(output["market_overview"]) == 2
    assert all("18 percent" not in claim["text"] for claim in output["market_overview"])
    assert provider.search_calls[0][1] == market_brief.MAX_SEARCH_RESULTS
    assert "Tashkent" in provider.search_calls[0][0]

    with session_factory() as db:
        stored = db.scalar(
            select(AdvisorReport).where(AdvisorReport.type == "market_brief")
        )
        assert stored is not None
        assert stored.user_id == "market-brief-owner"
        assert stored.assumptions == ["Demand may respond to weekday traffic."]


def test_market_brief_without_provider_uses_only_assumptions(
    market_brief_database,
    monkeypatch: pytest.MonkeyPatch,
):
    _session_factory, _owner, provider = market_brief_database
    monkeypatch.setitem(
        app.dependency_overrides,
        research.get_research_provider,
        lambda: None,
    )

    response = client.post("/advisor/market-brief", json=_request())

    assert response.status_code == 201
    output = response.json()["output"]
    assert output["research_available"] is False
    assert output["notice_key"] == "market_brief.research_not_configured"
    assert all(
        claim["is_assumption"] and not claim["sources"]
        for claim in output["market_overview"]
    )
    assert provider.search_calls == []


def test_market_brief_requires_business_owner(market_brief_database, monkeypatch):
    _session_factory, owner, _provider = market_brief_database
    owner.role = "buxgalter"

    response = client.post("/advisor/market-brief", json=_request())

    assert response.status_code == 403
    assert response.json()["detail"] == "advisor.owner_required"


def test_market_brief_hides_research_provider_errors(
    market_brief_database,
    monkeypatch: pytest.MonkeyPatch,
):
    class FailingProvider:
        async def search(self, query: str, max_results: int):
            raise research.ResearchProviderError("synthetic-test-key")

        async def fetch_page(self, url: str):
            raise research.ResearchProviderError("synthetic-test-key")

    monkeypatch.setitem(
        app.dependency_overrides,
        research.get_research_provider,
        lambda: FailingProvider(),
    )

    response = client.post("/advisor/market-brief", json=_request())

    assert response.status_code == 502
    assert response.json()["detail"] == "market_brief.research_unavailable"
    assert "synthetic-test-key" not in response.text
