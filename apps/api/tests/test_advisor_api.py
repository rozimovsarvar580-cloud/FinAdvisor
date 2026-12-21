import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import AdvisorReport, SavedBusinessPlan, User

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
        id="advisor-owner",
        email="advisor-owner@example.com",
        name="Advisor Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    other = User(
        id="advisor-other",
        email="advisor-other@example.com",
        name="Advisor Other",
        role="tadbirkor",
        subscription_plan="business",
    )
    with session_factory() as db:
        db.add_all([owner, other])
        db.add(
            SavedBusinessPlan(
                id="owner-plan",
                owner_id=owner.id,
                business_name="Owner Business",
                location="Tashkent",
                sector_id="restaurant_cafe",
                request_payload={},
                generated_plan={},
            )
        )
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    yield session_factory, owner, other
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _payload(report_type: str = "financial_health") -> dict[str, object]:
    return {
        "plan_id": "owner-plan",
        "type": report_type,
        "input": {"revenue": "100"},
        "output": {"summary": "Review the supplied data"},
        "sources": [],
        "assumptions": ["Revenue is monthly"],
    }


def test_create_list_and_read_advisor_reports(advisor_database) -> None:
    session_factory, _owner, _other = advisor_database
    created = client.post("/advisor/reports", json=_payload())
    assert created.status_code == 201
    report_id = created.json()["id"]
    assert created.json()["plan_id"] == "owner-plan"
    assert created.json()["type"] == "financial_health"

    listed = client.get("/advisor/reports")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [report_id]

    read = client.get(f"/advisor/reports/{report_id}")
    assert read.status_code == 200
    assert read.json()["output"]["summary"] == "Review the supplied data"

    with session_factory() as db:
        report = db.scalar(select(AdvisorReport).where(AdvisorReport.id == report_id))
        assert report is not None
        assert report.user_id == "advisor-owner"


def test_advisor_report_list_supports_a_bounded_limit(advisor_database) -> None:
    for _index in range(3):
        created = client.post("/advisor/reports", json=_payload())
        assert created.status_code == 201

    limited = client.get("/advisor/reports?type=financial_health&limit=2")
    assert limited.status_code == 200
    assert len(limited.json()["items"]) == 2

    unbounded = client.get("/advisor/reports?type=financial_health")
    assert unbounded.status_code == 200
    assert len(unbounded.json()["items"]) == 3


def test_report_read_is_owner_scoped(advisor_database, monkeypatch) -> None:
    _session_factory, _owner, other = advisor_database
    created = client.post("/advisor/reports", json=_payload())
    report_id = created.json()["id"]

    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other)
    listed = client.get("/advisor/reports")
    assert listed.json() == {"items": []}
    read = client.get(f"/advisor/reports/{report_id}")
    assert read.status_code == 404


def test_free_advisor_report_lifetime_limit(advisor_database) -> None:
    _session_factory, owner, _other = advisor_database
    owner.subscription_plan = "free"
    for _index in range(2):
        response = client.post("/advisor/reports", json=_payload())
        assert response.status_code == 201

    limited = client.post("/advisor/reports", json=_payload())
    assert limited.status_code == 403
    assert limited.json()["detail"]["code"] == "advisor.report_limit_reached"


def test_advisor_sessions_are_owner_scoped(advisor_database) -> None:
    created = client.post(
        "/advisor/sessions",
        json={"plan_id": "owner-plan", "title": "Financial review"},
    )
    assert created.status_code == 201
    assert created.json()["title"] == "Financial review"

    listed = client.get("/advisor/sessions")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1
