import json
from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import surveys
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import CustomerSurvey, CustomerSurveyResponse, User

client = TestClient(app)


@pytest.fixture
def survey_database(monkeypatch: pytest.MonkeyPatch):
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
        id="survey-owner",
        email="survey-owner@example.com",
        name="Survey Owner",
        role="tadbirkor",
    )
    other_owner = User(
        id="survey-other-owner",
        email="survey-other-owner@example.com",
        name="Other Survey Owner",
        role="tadbirkor",
    )
    with session_factory() as db:
        db.add_all([owner, other_owner])
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    @contextmanager
    def skip_usage_recording(*args, **kwargs):
        yield

    generated_contexts: list[dict[str, object]] = []

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        generated_contexts.append(context)
        return json.dumps(_draft_payload())

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    monkeypatch.setattr(surveys, "reserve_ai_request", lambda *_args: date(2026, 12, 10))
    monkeypatch.setattr(surveys, "capture_user_ai_usage", skip_usage_recording)
    monkeypatch.setattr(
        surveys,
        "get_ai_provider_status",
        lambda: SimpleNamespace(model="test-model"),
    )
    monkeypatch.setattr(surveys, "generate", fake_generate)
    monkeypatch.setattr(surveys.rate_limiter, "allow", lambda *args, **kwargs: True)
    yield session_factory, owner, other_owner, generated_contexts
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _draft_payload() -> dict[str, object]:
    return {
        "questions": [
            {"text": "What do you value most about this offer?"},
            {"text": "What would make your experience better?"},
            {"text": "How did you hear about this business?"},
        ]
    }


def _create_request() -> dict[str, object]:
    return {
        "locale": "en",
        "title": "Lunch feedback",
        "description": "Help us improve the lunch experience.",
        "questions": [
            {"text": "What did you like about your lunch?"},
            {"text": "What would you change about the experience?"},
        ],
    }


def _create_survey() -> dict[str, object]:
    response = client.post("/surveys", json=_create_request())
    assert response.status_code == 201
    return response.json()


def test_ai_drafts_questions_without_saving_and_uses_requested_locale(
    survey_database,
):
    session_factory, _owner, _other_owner, generated_contexts = survey_database

    response = client.post(
        "/advisor/surveys/draft",
        json={
            "locale": "ru",
            "sector": "restaurant",
            "target_customer": "local families",
            "offer": "weekday lunch",
        },
    )

    assert response.status_code == 200
    assert response.json()["locale"] == "ru"
    assert response.json()["saved"] is False
    assert len(response.json()["questions"]) == 3
    assert generated_contexts[-1]["locale"] == "ru"
    with session_factory() as db:
        assert db.scalar(select(func.count(CustomerSurvey.id))) == 0


def test_survey_create_shares_public_link_and_qr_code(survey_database):
    response = client.post("/surveys", json=_create_request())

    assert response.status_code == 201
    survey = response.json()
    assert survey["public_id"]
    assert survey["public_url"].endswith(
        f"/surveys/public/{survey['public_id']}"
    )
    assert "<svg" in survey["qr_code_svg"]
    assert survey["privacy_notice_key"] == "customerSurvey.privacyNotice"
    assert len(survey["questions"]) == 2
    assert survey["response_count"] == 0


def test_public_responses_are_anonymous_and_appear_in_owner_dashboard(
    survey_database,
):
    session_factory, _owner, _other_owner, _generated_contexts = survey_database
    survey = _create_survey()
    public = client.get(f"/surveys/public/{survey['public_id']}")

    assert public.status_code == 200
    assert public.json()["privacy_notice_key"] == "customerSurvey.privacyNotice"
    assert "owner_id" not in public.json()
    question_id = public.json()["questions"][0]["id"]
    submitted = client.post(
        f"/surveys/public/{survey['public_id']}/responses",
        json={
            "answers": [{"question_id": question_id, "answer": "Friendly service"}]
        },
    )
    assert submitted.status_code == 201
    assert submitted.json() == {"submitted": True}

    dashboard = client.get(f"/surveys/{survey['id']}/responses")
    assert dashboard.status_code == 200
    assert dashboard.json()["items"][0]["answers"][0]["answer"] == "Friendly service"
    listing = client.get("/surveys")
    assert listing.json()["items"][0]["response_count"] == 1

    with session_factory() as db:
        stored = db.scalar(select(CustomerSurveyResponse))
        assert stored is not None
        assert stored.survey_id == survey["id"]
        assert not hasattr(stored, "owner_id")
        assert not hasattr(stored, "ip_address")


def test_survey_dashboard_is_owner_scoped(
    survey_database,
    monkeypatch: pytest.MonkeyPatch,
):
    _session_factory, _owner, other_owner, _generated_contexts = survey_database
    survey = _create_survey()
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other_owner)

    response = client.get(f"/surveys/{survey['id']}/responses")

    assert response.status_code == 404
    assert response.json()["detail"] == "survey.not_found"


def test_public_survey_rate_limit_and_honeypot_block_spam(
    survey_database,
    monkeypatch: pytest.MonkeyPatch,
):
    session_factory, _owner, _other_owner, _generated_contexts = survey_database
    survey = _create_survey()
    response_url = f"/surveys/public/{survey['public_id']}/responses"
    question_id = survey["questions"][0]["id"]
    payload = {
        "answers": [{"question_id": question_id, "answer": "Good"}]
    }

    monkeypatch.setattr(surveys.rate_limiter, "allow", lambda *_args, **_kwargs: False)
    limited = client.post(response_url, json=payload)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "3600"

    monkeypatch.setattr(surveys.rate_limiter, "allow", lambda *_args, **_kwargs: True)
    spam = client.post(response_url, json={**payload, "website": "spam"})
    assert spam.status_code == 422
    assert spam.json()["detail"] == "survey.invalid_submission"
    with session_factory() as db:
        assert db.scalar(select(func.count(CustomerSurveyResponse.id))) == 0


def test_survey_rejects_unknown_answers_and_personal_information_questions(
    survey_database,
):
    survey = _create_survey()
    invalid_answer = client.post(
        f"/surveys/public/{survey['public_id']}/responses",
        json={
            "answers": [
                {"question_id": "not-a-question", "answer": "Some answer"}
            ]
        },
    )
    assert invalid_answer.status_code == 422
    assert invalid_answer.json()["detail"] == "survey.invalid_submission"

    with pytest.raises(ValueError):
        surveys.SurveyQuestionText.model_validate(
            {"text": "What is your phone number?"}
        )


def test_survey_draft_rejects_ai_questions_that_request_personal_data(
    survey_database,
    monkeypatch: pytest.MonkeyPatch,
):
    async def invalid_generate(prompt: str, context: dict[str, object]) -> str:
        return json.dumps(
            {
                "questions": [
                    {"text": "What is your phone number?"},
                    {"text": "What do you like?"},
                    {"text": "What can improve?"},
                ]
            }
        )

    monkeypatch.setattr(surveys, "generate", invalid_generate)

    response = client.post(
        "/advisor/surveys/draft",
        json={
            "locale": "en",
            "sector": "restaurant",
            "target_customer": "office workers",
            "offer": "weekday lunch",
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "survey.invalid_ai_response"
