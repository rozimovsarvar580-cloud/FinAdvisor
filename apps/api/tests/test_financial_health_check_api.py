import pytest
from fastapi.testclient import TestClient

from finadvisor_api import calculations
from finadvisor_api.auth import get_current_user
from finadvisor_api.main import app
from finadvisor_api.models import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def authenticated_business_user(monkeypatch: pytest.MonkeyPatch) -> None:
    user = User(
        id="health-business-user",
        email="health-business@example.com",
        name="Health Business",
        role="tadbirkor",
        subscription_plan="business",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)


def test_health_check_api_returns_metrics_and_ai_explanation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        assert "Do not calculate" in prompt
        assert context["health_check"]["sector_id"] == "restaurant_cafe"
        return "The supplied figures indicate a strong liquidity position."

    monkeypatch.setattr(calculations, "generate", fake_generate)
    response = client.post(
        "/calc/health-check",
        json={
            "sector_id": "restaurant_cafe",
            "locale": "en",
            "cash_balance": "600",
            "monthly_burn": "100",
            "monthly_revenue": "1000",
            "gross_profit": "400",
            "monthly_fixed_costs": "200",
            "annual_operating_cash_flow": "120",
            "annual_debt_service": "100",
            "monthly_payroll": "200",
            "monthly_rent": "100",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["calculation_type"] == "health-check"
    assert len(body["result"]["metrics"]) == 6
    assert body["result"]["benchmark_verified"] is False
    assert body["ai_explanation"]
