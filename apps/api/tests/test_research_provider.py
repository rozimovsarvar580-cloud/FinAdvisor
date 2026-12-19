import asyncio
import json
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import research
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import ResearchCacheEntry, User

client = TestClient(app)


@pytest.fixture
def research_database(monkeypatch: pytest.MonkeyPatch):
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
        id="research-owner",
        email="research-owner@example.com",
        name="Research Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    other = User(
        id="research-other",
        email="research-other@example.com",
        name="Research Other",
        role="tadbirkor",
        subscription_plan="business",
    )
    with session_factory() as db:
        db.add_all([owner, other])
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    source = research.ResearchSource(
        url="https://example.com/market",
        title="Market report",
        content="Source-provided market information.",
        retrieved_at=datetime.now(UTC),
    )
    provider = research.FakeResearchProvider([source])
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    monkeypatch.setitem(app.dependency_overrides, research.get_research_provider, lambda: provider)
    monkeypatch.setattr(research.rate_limiter, "allow", lambda *args, **kwargs: True)
    yield session_factory, owner, other, provider
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_search_caches_results_and_scopes_cache_to_owner(research_database, monkeypatch):
    session_factory, _owner, other, provider = research_database

    first = client.post(
        "/research/search",
        json={"query": "restaurant market", "max_results": 3},
    )
    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert first.json()["items"][0]["url"] == "https://example.com/market"
    assert "retrieved_at" in first.json()["items"][0]

    with session_factory() as db:
        stored = db.scalar(select(ResearchCacheEntry))
        assert stored is not None
        assert stored.owner_id == "research-owner"
        assert stored.results[0]["url"] == "https://example.com/market"

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other)
    other_owner = client.post(
        "/research/search",
        json={"query": "restaurant market", "max_results": 3},
    )
    assert other_owner.status_code == 200
    assert other_owner.json()["cached"] is False
    assert len(provider.search_calls) == 2

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: _owner)
    cached = client.post(
        "/research/search",
        json={"query": "RESTAURANT MARKET", "max_results": 3},
    )
    assert cached.status_code == 200
    assert cached.json()["cached"] is True
    assert len(provider.search_calls) == 2


def test_fetch_rejects_non_public_urls(research_database):
    _session_factory, _owner, _other, provider = research_database

    response = client.post("/research/fetch", json={"url": "http://127.0.0.1/admin"})

    assert response.status_code == 422
    assert response.json()["detail"] == "research.invalid_url"
    assert provider.fetch_calls == []


def test_fetch_caches_extracted_page(research_database):
    _session_factory, _owner, _other, provider = research_database
    request = {"url": "https://example.com/market"}

    first = client.post("/research/fetch", json=request)
    second = client.post("/research/fetch", json=request)

    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert first.json()["item"]["url"] == request["url"]
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert len(provider.fetch_calls) == 1


def test_unconfigured_provider_returns_unavailable(research_database, monkeypatch, tmp_path):
    monkeypatch.setitem(
        app.dependency_overrides,
        research.get_research_provider,
        research.get_research_provider,
    )
    monkeypatch.setattr(research, "AI_CONFIG_PATH", tmp_path / "missing-config.json")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    response = client.post("/research/search", json={"query": "market"})

    assert response.status_code == 503
    assert response.json()["detail"] == "research.not_configured"


def test_tavily_environment_key_is_used_when_config_file_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(research, "AI_CONFIG_PATH", tmp_path / "missing-config.json")
    monkeypatch.setenv("TAVILY_API_KEY", "environment-test-key")

    provider = research.get_research_provider()

    assert isinstance(provider, research.TavilyResearchProvider)


def test_rate_limit_returns_retry_after(research_database, monkeypatch):
    monkeypatch.setattr(research.rate_limiter, "allow", lambda *args, **kwargs: False)

    response = client.post("/research/search", json={"query": "market"})

    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.json()["detail"] == "research.rate_limited"


def test_admin_research_status_requires_admin(research_database):
    response = client.get("/admin/research-status")

    assert response.status_code == 403


def test_admin_research_status_exposes_only_connection_state(
    research_database,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    _session_factory, owner, _other, _provider = research_database
    owner.role = "admin"
    config_path = tmp_path / "ai.config.json"
    config_path.write_text(
        json.dumps({"research": {"provider": "tavily", "api_key": "test-key-only"}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(research, "AI_CONFIG_PATH", config_path)

    response = client.get("/admin/research-status")

    assert response.status_code == 200
    assert response.json() == {"connected": True}


def test_provider_failure_does_not_expose_provider_error(research_database, monkeypatch):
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

    response = client.post("/research/search", json={"query": "market"})

    assert response.status_code == 502
    assert response.json()["detail"] == "research.provider_failed"
    assert "synthetic-test-key" not in response.text


def test_tavily_adapter_sends_key_server_side_and_parses_results(monkeypatch):
    requests: list[dict[str, object]] = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {
                        "url": "https://example.com/report",
                        "title": "Report",
                        "content": "Published report content",
                    }
                ]
            }

    class FakeAsyncClient:
        def __init__(self, timeout: float):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def post(self, url: str, json: dict[str, object]):
            requests.append({"url": url, "json": json})
            return FakeResponse()

    monkeypatch.setattr(research.httpx, "AsyncClient", FakeAsyncClient)
    provider = research.TavilyResearchProvider("synthetic-test-key")

    sources = asyncio.run(provider.search("market report", 2))

    assert requests[0]["url"] == "https://api.tavily.com/search"
    assert requests[0]["json"]["api_key"] == "synthetic-test-key"
    assert sources[0].title == "Report"
    assert sources[0].content == "Published report content"
