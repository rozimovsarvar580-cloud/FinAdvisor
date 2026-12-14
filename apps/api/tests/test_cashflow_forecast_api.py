from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import AccountingRecord, SavedBusinessPlan, User


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    user = User(
        id="cashflow-owner",
        email="cashflow@example.com",
        name="Cashflow Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    with sessions() as setup_db:
        setup_db.add(user)
        setup_db.commit()
    app.state.test_sessions = sessions

    def override_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id="cashflow-owner",
        email="cashflow@example.com",
        name="Cashflow Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_cashflow_forecast_uses_plan_fallback(client: TestClient) -> None:
    sessions = app.state.test_sessions
    with sessions() as db:
        plan = SavedBusinessPlan(
            id="plan-cashflow",
            owner_id="cashflow-owner",
            business_name="Test Cafe",
            location="Tashkent",
            sector_id="restaurant_cafe",
            inputs={},
            request_payload={"sector_id": "restaurant_cafe", "inputs": {}},
            generated_plan={
                "calculations": {
                    "monthly_revenue": "400",
                    "monthly_fixed_costs": "200",
                    "monthly_variable_cost": "100",
                    "cash_balance": "100",
                }
            },
        )
        db.add(plan)
        db.commit()

    response = client.post("/calc/cashflow-forecast", json={"plan_id": "plan-cashflow"})

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "plan"
    assert body["explanation"]["forecast"]["formula"]
    assert body["explanation"]["forecast"]["inputs"]["weekly_revenue"] == "100.00"
    assert body["explanation"]["budget"]["formula"]
    assert body["budget_vs_actual"]["planned_revenue"] == "400.00"
    assert len(body["forecast"]["best"]["weeks"]) == 13
    assert len(body["forecast"]["expected"]["weeks"]) == 13
    assert len(body["forecast"]["worst"]["weeks"]) == 13


def test_cashflow_forecast_prefers_accounting_data(client: TestClient) -> None:
    sessions = app.state.test_sessions
    with sessions() as db:
        db.add_all(
            [
                AccountingRecord(
                    id="sale-1",
                    owner_id="cashflow-owner",
                    resource="sales",
                    client_id="sale-1",
                    data={"amount": "500"},
                ),
                AccountingRecord(
                    id="expense-1",
                    owner_id="cashflow-owner",
                    resource="expenses",
                    client_id="expense-1",
                    data={"amount": "300"},
                ),
            ]
        )
        db.commit()

    response = client.post(
        "/calc/cashflow-forecast",
        json={"opening_cash": "200", "revenue_sensitivity_percent": "20"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "accounting"
    assert body["budget_vs_actual"]["actual_revenue"] == "500.00"
    assert body["budget_vs_actual"]["actual_expenses"] == "300.00"
