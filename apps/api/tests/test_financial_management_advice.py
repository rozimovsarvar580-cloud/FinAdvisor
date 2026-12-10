import re
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from finance_engine.financial_advice import calculate_financial_management_advice
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import User


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    user = User(
        id="advice-owner",
        email="advice@example.com",
        name="Advice Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    with sessions() as db:
        db.add(user)
        db.commit()

    def override_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id="advice-owner",
        email="advice@example.com",
        name="Advice Owner",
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


def test_financial_advice_combines_all_results_and_cites_numbers() -> None:
    result = calculate_financial_management_advice(
        {
            "health_check": {
                "overall_score": "42.00",
                "liquidity_runway_months": "2.00",
                "gross_margin_percent": "20.00",
                "dscr": "1.10",
                "payroll_ratio_percent": "35.00",
                "rent_ratio_percent": "16.00",
            },
            "budget_vs_actual": {
                "expense_variance": "500.00",
                "expense_variance_percent": "12.00",
                "actual_profit": "-100.00",
            },
            "forecast": {
                "worst": {"closing_cash": "-300.00"},
            },
            "pricing": {
                "product_margin": {"margin_percent": "20.00"},
                "price_change": {
                    "proposed_price": "130.00",
                    "profit_change": "-50.00",
                },
            },
        }
    )

    titles = [action.title for action in result.recommendations]
    assert "Build a 3-month cash reserve" in titles
    assert "Cut or renegotiate overspending" in titles
    assert "Prevent the forecast cash shortfall" in titles
    assert "Adjust prices with the what-if result" in titles
    assert "Review the loan strategy" in titles
    assert "Review the applicable 2026 tax filing and payment calendar" in titles
    assert all(re.search(r"\d", action.why) for action in result.recommendations)


def test_financial_management_advice_persists_typed_report(client: TestClient) -> None:
    response = client.post(
        "/advisor/financial-management",
        json={
            "health_check": {
                "overall_score": "55.00",
                "liquidity_runway_months": "2.50",
                "gross_margin_percent": "18.00",
                "dscr": "1.00",
            },
            "budget_vs_actual": {
                "expense_variance": "100.00",
                "expense_variance_percent": "10.00",
                "actual_profit": "20.00",
            },
            "forecast": {"worst": {"closing_cash": "-50.00"}},
            "pricing": {
                "product_margin": {"margin_percent": "18.00"},
                "price_change": {"proposed_price": "120.00", "profit_change": "25.00"},
            },
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["type"] == "financial_management"
    output = body["output"]
    assert output["confidence"] == "medium"
    assert output["recommendations"]
    assert all(re.search(r"\d", item["why"]) for item in output["recommendations"])
