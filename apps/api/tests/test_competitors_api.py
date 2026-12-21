from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import research
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import Competitor, User

client = TestClient(app)
SOURCE_URL = "https://example.com/cafe-alpha"


@pytest.fixture
def competitors_database(monkeypatch: pytest.MonkeyPatch):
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
        id="competitor-owner",
        email="competitor-owner@example.com",
        name="Competitor Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    other = User(
        id="competitor-other",
        email="competitor-other@example.com",
        name="Competitor Other",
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
        url=SOURCE_URL,
        title="Cafe Alpha",
        content="Cafe Alpha offers a lunch menu.",
        retrieved_at=datetime(2026, 12, 10, tzinfo=UTC),
    )
    provider = research.FakeResearchProvider([source])
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    monkeypatch.setitem(
        app.dependency_overrides,
        research.get_research_provider,
        lambda: provider,
    )
    monkeypatch.setattr(research.rate_limiter, "allow", lambda *args, **kwargs: True)
    yield session_factory, owner, other, provider
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _competitor_payload() -> dict[str, object]:
    return {
        "name": "Cafe Alpha",
        "url": SOURCE_URL,
        "location": "Tashkent",
        "offer": "Lunch menu",
        "price_points": [
            {
                "item": "Lunch set",
                "amount": "45000.00",
                "currency": "UZS",
                "source_url": SOURCE_URL,
            }
        ],
        "strengths": ["Visible lunch offer"],
        "weaknesses": [],
        "notes": "Observed from the supplied source.",
        "source_refs": [
            {
                "url": SOURCE_URL,
                "title": "Cafe Alpha",
                "retrieved_at": "2026-12-10T00:00:00Z",
            }
        ],
    }


def test_competitor_crud_is_owner_scoped(competitors_database, monkeypatch):
    session_factory, owner, other, _provider = competitors_database
    created = client.post("/advisor/competitors", json=_competitor_payload())

    assert created.status_code == 201
    competitor_id = created.json()["id"]
    assert created.json()["price_points"][0]["amount"] == "45000.00"
    assert created.json()["source_refs"][0]["url"] == SOURCE_URL

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other)
    assert client.get("/advisor/competitors").json() == {"items": []}
    assert client.get(f"/advisor/competitors/{competitor_id}").status_code == 404
    assert client.patch(
        f"/advisor/competitors/{competitor_id}", json={"notes": "changed"}
    ).status_code == 404
    assert client.delete(f"/advisor/competitors/{competitor_id}").status_code == 404

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    listed = client.get("/advisor/competitors")
    assert [item["id"] for item in listed.json()["items"]] == [competitor_id]
    updated = client.patch(
        f"/advisor/competitors/{competitor_id}",
        json={"notes": "Updated after review"},
    )
    assert updated.status_code == 200
    assert updated.json()["notes"] == "Updated after review"
    deleted = client.delete(f"/advisor/competitors/{competitor_id}")
    assert deleted.status_code == 204

    with session_factory() as db:
        assert db.scalar(select(func.count(Competitor.id))) == 0


def test_suggestions_require_explicit_create_to_persist(competitors_database):
    session_factory, _owner, _other, provider = competitors_database

    suggested = client.post(
        "/advisor/competitors/suggestions",
        json={"sector": "restaurant", "location": "Tashkent"},
    )

    assert suggested.status_code == 200
    suggestion = suggested.json()["items"][0]
    assert suggestion["name"] == "Cafe Alpha"
    assert suggestion["source_refs"][0]["url"] == SOURCE_URL
    assert len(provider.search_calls) == 1
    with session_factory() as db:
        assert db.scalar(select(func.count(Competitor.id))) == 0

    confirmation = _competitor_payload()
    confirmation.update(
        {
            "name": suggestion["name"],
            "url": suggestion["url"],
            "location": suggestion["location"],
            "source_refs": suggestion["source_refs"],
        }
    )
    saved = client.post("/advisor/competitors", json=confirmation)

    assert saved.status_code == 201
    with session_factory() as db:
        assert db.scalar(select(func.count(Competitor.id))) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {**_competitor_payload(), "url": "http://127.0.0.1/private"},
        {
            **_competitor_payload(),
            "price_points": [
                {
                    "item": "Lunch set",
                    "amount": 45000.0,
                    "currency": "UZS",
                    "source_url": SOURCE_URL,
                }
            ],
        },
        {
            **_competitor_payload(),
            "price_points": [
                {
                    "item": "Lunch set",
                    "amount": "45000",
                    "currency": "UZS",
                    "source_url": "https://example.com/not-cited",
                }
            ],
        },
    ],
)
def test_competitor_create_validates_urls_decimal_strings_and_citations(
    competitors_database,
    payload,
):
    response = client.post("/advisor/competitors", json=payload)

    assert response.status_code == 422
