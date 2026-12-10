import pytest
from fastapi.testclient import TestClient

from finadvisor_api.auth import get_current_user
from finadvisor_api.main import app
from finadvisor_api.models import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def authenticated_business_user(monkeypatch: pytest.MonkeyPatch) -> None:
    user = User(
        id="pricing-business-user",
        email="pricing-business@example.com",
        name="Pricing Business",
        role="tadbirkor",
        subscription_plan="business",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)


def test_pricing_margin_api_returns_all_analysis_sections() -> None:
    response = client.post(
        "/calc/pricing-margin",
        json={
            "selling_price": "120",
            "variable_cost_per_unit": "75",
            "fixed_costs": "400",
            "units": "100",
            "proposed_price": "130",
            "target_profit": "100",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["calculation_type"] == "pricing-margin"
    assert body["result"]["product_margin"]["contribution_margin"] == "45.00"
    assert body["result"]["price_change"]["profit_change"] == "1000.00"
    assert body["result"]["break_even_volume"]["break_even_units"] == "9"
    assert body["result"]["minimum_viable_price"]["minimum_viable_price"] == "80.00"


def test_pricing_margin_api_rejects_selling_price_below_variable_cost() -> None:
    response = client.post(
        "/calc/pricing-margin",
        json={
            "selling_price": "50",
            "variable_cost_per_unit": "60",
            "fixed_costs": "100",
            "units": "10",
        },
    )

    assert response.status_code == 422
