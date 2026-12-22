import pytest
from fastapi.testclient import TestClient

from finadvisor_api.ai_client import AIProviderStatus
from finadvisor_api.auth import get_current_user
from finadvisor_api.main import app
from finadvisor_api.models import User

client = TestClient(app)


@pytest.fixture
def authenticated_user(monkeypatch: pytest.MonkeyPatch) -> None:
    user = User(
        id="ai-status-user",
        email="ai-status@example.com",
        name="AI Status User",
        role="tadbirkor",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)


def test_ai_status_reports_live_provider_state(
    authenticated_user: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "finadvisor_api.ai_status.get_ai_provider_status",
        lambda: AIProviderStatus(
            connected=True,
            provider="gemini",
            model="configured-model",
        ),
    )

    response = client.get("/ai/status")

    assert response.status_code == 200
    assert response.json() == {
        "connected": True,
        "provider": "gemini",
        "model": "configured-model",
    }


def test_ai_status_requires_authentication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delitem(app.dependency_overrides, get_current_user, raising=False)

    response = client.get("/ai/status")

    assert response.status_code == 401
