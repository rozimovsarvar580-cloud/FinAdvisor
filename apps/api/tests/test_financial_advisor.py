
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import advisor
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import SavedBusinessPlan, User

client = TestClient(app)


@pytest.fixture
def advisor_database(monkeypatch: pytest.MonkeyPatch):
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
        id="financial-advisor-owner",
        email="financial-advisor@example.com",
        name="Financial Advisor",
        role="tadbirkor",
        subscription_plan="business",
    )
    plan = SavedBusinessPlan(
        id="financial-plan",
        owner_id=owner.id,
        business_name="Test Cafe",
        location="Tashkent",
        sector_id="restaurant_cafe",
        inputs={
            "average_check": "50000",
            "daily_customers": "20",
            "operating_days_per_month": 30,
            "monthly_rent": "1000000",
            "monthly_utilities": "500000",
            "variable_cost_ratio_percent": "35",
            "target_monthly_profit": "500000",
        },
        request_payload={},
        generated_plan={
            "calculations": {
                "monthly_revenue": "3000000",
                "monthly_fixed_costs": "1500000",
                "target_monthly_revenue": "2307692",
            }
        },
    )
    with session_factory() as db:
        db.add_all([owner, plan])
        db.commit()

    def override_db():
        with session_factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    yield session_factory
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_financial_advisor_stream_uses_owner_context(monkeypatch, advisor_database) -> None:
    captured: dict[str, object] = {}

    async def fake_stream(prompt: str, context: dict[str, object]):
        captured["prompt"] = prompt
        captured["context"] = context
        yield "Use "
        yield "your supplied numbers."

    monkeypatch.setattr(advisor, "stream", fake_stream)

    response = client.post(
        "/advisor/chat/stream",
        json={
            "locale": "en",
            "message": "What is my margin and should I hire?",
            "plan_id": "financial-plan",
        },
    )

    assert response.status_code == 200
    assert "Use " in response.text
    assert "Never promise outcomes" in captured["prompt"]
    context = captured["context"]
    assert context["plan"]["sector_id"] == "restaurant_cafe"
    assert context["what_if"]["calculation_owner"] == "finance_engine"
    assert "accounting_data" in context["missing_data"]


def test_financial_advisor_what_if_is_engine_computed(advisor_database) -> None:
    response = client.post(
        "/advisor/what-if",
        json={
            "plan_id": "financial-plan",
            "revenue_change_percent": "10",
            "variable_cost_change_points": "-5",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["inputs"]["revenue_change_percent"] == "10"
    assert body["inputs"]["variable_cost_ratio_percent"] == "30"
    assert body["inputs"]["daily_revenue"] == "110000"
    assert body["baseline"]["monthly_revenue"] == "3000000"
    assert body["scenario"]["monthly_revenue"] == "3300000"
    assert body["scenario"]["monthly_profit"] == "810000"
    assert body["assumptions"]


def test_financial_advisor_what_if_asks_for_missing_data(advisor_database) -> None:
    response = client.post(
        "/advisor/what-if",
        json={"revenue_change_percent": "10"},
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "advisor.what_if_missing_data"
