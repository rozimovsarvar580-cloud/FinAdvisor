import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import auth as auth_module
from finadvisor_api import plans
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
<<<<<<< HEAD
from finadvisor_api.models import User
=======
from finadvisor_api.models import MarketplaceListing, SavedBusinessPlan, User
from finadvisor_api.seed_demo import seed_demo
>>>>>>> loop/work


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-key-at-least-32-bytes-long")
    monkeypatch.setattr(auth_module, "send_auth_email", lambda *args: None)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app.state.test_session_factory = testing_session_local

    def override_get_db():
        with testing_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def register_user(
    client: TestClient,
    email: str,
    role: str = "tadbirkor",
    subscription_plan: str = "pro",
) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": "Business Owner",
            "password": "StrongPass123!",
            "role": role,
        },
    )
    assert response.status_code == 201
    with client.app.state.test_session_factory() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user.subscription_plan = subscription_plan
        db.commit()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def listing_payload(name: str = "Samarqand Oshxona") -> dict[str, object]:
    return {
        "plan_id": name,
        "stage": "pilot",
        "funding_target": "250000000.00",
        "summary": "Owner-provided description of this restaurant project.",
    }


def generate_saved_plan(
    client: TestClient,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    business_name: str,
) -> str:
    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        return (
            '{"summary":"Owner-reviewed plan summary.",'
            '"sections":[{"title":"Operations","content":"Owner-reviewed operations plan."}]}'
        )

    monkeypatch.setattr(plans, "generate", fake_generate)
    payload = {
        "locale": "en",
        "business_name": business_name,
        "restaurant_format": "family",
        "location": "Samarqand",
        "seats": 40,
        "menu_summary": "Local menu details",
        "average_check": "100000",
        "daily_customers": 50,
        "operating_days_per_month": 30,
        "monthly_rent": "10000000",
        "monthly_utilities": "1000000",
        "variable_cost_ratio_percent": "30",
        "staff": [
            {"role": "Cook", "employee_count": 2, "monthly_salary": "3000000"}
        ],
        "equipment": [
            {"name": "Kitchen equipment", "quantity": "1", "unit_cost": "50000000"}
        ],
        "other_startup_cost": "10000000",
        "loan_amount": "0",
        "annual_interest_rate_percent": "0",
        "loan_term_months": 0,
        "target_monthly_profit": "10000000",
    }
    response = client.post(
        "/plans/generate-and-save",
        json=payload,
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["plan_id"]


def test_plan_generation_streams_progress_and_saves_json_and_markdown(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_headers = register_user(client, "streaming-plan-owner@example.com")
    captured: dict[str, object] = {}

    async def fake_stream(prompt: str, context: dict[str, object]):
        captured["prompt"] = prompt
        captured["context"] = context
        yield '{"summary":"Owner-reviewed plan summary.","sections":['
        yield '{"title":"Operations","content":"The restaurant will operate daily."}]}'

    monkeypatch.setattr(plans, "stream", fake_stream)
    payload = {
        "locale": "en",
        "business_name": "Streaming Restaurant",
        "restaurant_format": "family",
        "location": "Tashkent",
        "seats": 40,
        "menu_summary": "Local menu details",
        "average_check": "100000",
        "daily_customers": 50,
        "operating_days_per_month": 30,
        "monthly_rent": "10000000",
        "monthly_utilities": "1000000",
        "variable_cost_ratio_percent": "30",
        "staff": [
            {"role": "Cook", "employee_count": 10, "monthly_salary": "3000000"},
            {"role": "Server", "employee_count": 20, "monthly_salary": "2000000"},
        ],
        "equipment": [],
        "other_startup_cost": "0",
        "loan_amount": "0",
        "annual_interest_rate_percent": "0",
        "loan_term_months": 0,
        "target_monthly_profit": "10000000",
    }

    response = client.post(
        "/plans/generate-and-save/stream",
        json=payload,
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    parsed_events = []
    for block in response.text.strip().split("\n\n"):
        event, data = block.splitlines()
        parsed_events.append((event.removeprefix("event: "), json.loads(data[6:])))
    progress = [data for event, data in parsed_events if event == "progress"]
    assert [item["phase"] for item in progress] == [
        "calculating",
        "writing",
        "writing",
        "writing",
    ]
    assert progress[-1]["chunks"] == 2
    completed = next(data for event, data in parsed_events if event == "complete")
    assert completed["summary"] == "Owner-reviewed plan summary."
    assert completed["markdown"] == (
        "# Owner-reviewed plan summary.\n\n"
        "## Operations\n\nThe restaurant will operate daily."
    )
    assert completed["plan_id"].startswith("plan-")
    business_context = captured["context"]["business"]
    assert business_context["seats"] == 40
    assert business_context["staff"] == [
        {"role": "Cook", "employee_count": 10},
        {"role": "Server", "employee_count": 20},
    ]


<<<<<<< HEAD
=======
def test_demo_plan_generation_streams_without_persisting(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with client.app.state.test_session_factory() as db:
        seed_demo(db)

    async def fake_stream(prompt: str, context: dict[str, object]):
        yield '{"summary":"Demo plan summary.","sections":['
        yield '{"title":"Operations","content":"Demo operations."}]}'

    monkeypatch.setattr(plans, "stream", fake_stream)
    login = client.post("/auth/demo")
    assert login.status_code == 200
    headers = {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }
    payload = {
        "locale": "en",
        "business_name": "Demo generated restaurant",
        "restaurant_format": "family",
        "location": "Tashkent",
        "seats": 40,
        "menu_summary": "Local menu details",
        "average_check": "100000",
        "daily_customers": 50,
        "operating_days_per_month": 30,
        "monthly_rent": "10000000",
        "monthly_utilities": "1000000",
        "variable_cost_ratio_percent": "30",
        "staff": [
            {"role": "Cook", "employee_count": 10, "monthly_salary": "3000000"}
        ],
        "equipment": [],
        "other_startup_cost": "0",
        "loan_amount": "0",
        "annual_interest_rate_percent": "0",
        "loan_term_months": 0,
        "target_monthly_profit": "10000000",
    }

    response = client.post(
        "/plans/generate-and-save/stream",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 200
    assert "Demo plan summary." in response.text
    assert "event: complete" in response.text
    with client.app.state.test_session_factory() as db:
        demo_plan = db.get(SavedBusinessPlan, "plan-demo-restaurant")
        assert demo_plan is not None
        assert demo_plan.generated_plan["summary"] == (
            "Namoyish uchun tayyorlangan namunaviy restoran rejasi."
        )


def test_listings_carry_sector_and_support_sector_and_text_filters(
    client: TestClient,
) -> None:
    headers = register_user(client, "sector-owner@example.com")
    with client.app.state.test_session_factory() as db:
        owner = db.scalar(select(User).where(User.email == "sector-owner@example.com"))
        assert owner is not None
        cafe_plan = SavedBusinessPlan(
            id="sector-plan-cafe",
            owner_id=owner.id,
            business_name="Sector Cafe",
            location="Tashkent",
            sector_id="restaurant_cafe",
            inputs={},
            request_payload={},
            generated_plan={},
        )
        retail_plan = SavedBusinessPlan(
            id="sector-plan-retail",
            owner_id=owner.id,
            business_name="Sector Retail",
            location="Samarkand",
            sector_id="retail_shop",
            inputs={},
            request_payload={},
            generated_plan={},
        )
        db.add_all([cafe_plan, retail_plan])
        db.commit()

    cafe = client.post(
        "/marketplace/listings",
        json={**listing_payload("sector-plan-cafe"), "summary": "Neighborhood cafe"},
        headers=headers,
    )
    assert cafe.status_code == 201
    assert cafe.json()["sector_id"] == "restaurant_cafe"
    with client.app.state.test_session_factory() as db:
        owner = db.scalar(select(User).where(User.email == "sector-owner@example.com"))
        assert owner is not None
        retail = MarketplaceListing(
            id="listing-retail-sector",
            owner_id=owner.id,
            saved_plan_id="sector-plan-retail",
            sector_id="retail_shop",
            business_name="Sector Retail",
            city="Samarkand",
            stage="pilot",
            funding_target="250000000.00",
            currency="UZS",
            summary="Family retail shop",
            status="published",
            is_published=True,
            public_financial_fields=[],
            request_financial_fields=[],
        )
        db.add(retail)
        db.commit()

    sector_items = client.get(
        "/marketplace/listings",
        params={"sector": "retail_shop"},
    ).json()["items"]
    assert [item["id"] for item in sector_items] == ["listing-retail-sector"]
    search_items = client.get(
        "/marketplace/listings",
        params={"q": "neighborhood"},
    ).json()["items"]
    assert [item["id"] for item in search_items] == [cafe.json()["id"]]


>>>>>>> loop/work
def test_only_published_owner_listings_are_public(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_headers = register_user(client, "owner@example.com")
    other_headers = register_user(client, "other@example.com")

    owner_plan_id = generate_saved_plan(
        client, owner_headers, monkeypatch, "Samarqand Oshxona"
    )
    other_plan_id = generate_saved_plan(
        client, other_headers, monkeypatch, "Another Restaurant"
    )
    first = client.post(
        "/marketplace/listings",
        json=listing_payload(owner_plan_id),
        headers=owner_headers,
    )
    second = client.post(
        "/marketplace/listings",
        json=listing_payload(other_plan_id),
        headers=other_headers,
    )
    assert first.status_code == second.status_code == 201
    listing_id = first.json()["id"]

    assert len(client.get("/marketplace/listings").json()["items"]) == 2
    assert client.patch(
        f"/marketplace/listings/{listing_id}/visibility",
        json={"is_published": False},
        headers=owner_headers,
    ).status_code == 200
    public_ids = {
        item["id"] for item in client.get("/marketplace/listings").json()["items"]
    }
    assert listing_id not in public_ids
    assert [
        item["id"]
        for item in client.get(
            "/marketplace/listings/mine",
            headers=owner_headers,
        ).json()["items"]
    ] == [listing_id]


def test_marketplace_requires_business_owner_and_only_owner_can_manage_listing(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    investor_headers = register_user(client, "investor@example.com", role="investor")
    owner_headers = register_user(client, "owner@example.com")
    other_owner_headers = register_user(client, "other@example.com")

    denied_create = client.post(
        "/marketplace/listings",
        json=listing_payload(),
        headers=investor_headers,
    )
    owner_plan_id = generate_saved_plan(
        client, owner_headers, monkeypatch, "Samarqand Oshxona"
    )
    listing = client.post(
        "/marketplace/listings",
        json=listing_payload(owner_plan_id),
        headers=owner_headers,
    ).json()
    denied_visibility = client.patch(
        f"/marketplace/listings/{listing['id']}/visibility",
        json={"is_published": False},
        headers=other_owner_headers,
    )

    assert denied_create.status_code == 403
    assert denied_visibility.status_code == 404


def test_saved_plan_generation_requires_an_authenticated_business_owner(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    investor_headers = register_user(client, "investor@example.com", role="investor")
    owner_headers = register_user(client, "owner@example.com")
    payload = {
        "locale": "en",
        "business_name": "Samarqand Oshxona",
        "restaurant_format": "family",
        "location": "Samarqand",
        "seats": 40,
        "menu_summary": "Local menu details",
        "average_check": "100000",
        "daily_customers": 50,
        "operating_days_per_month": 30,
        "monthly_rent": "10000000",
        "monthly_utilities": "1000000",
        "variable_cost_ratio_percent": "30",
        "staff": [],
        "equipment": [],
        "other_startup_cost": "0",
        "loan_amount": "0",
        "annual_interest_rate_percent": "0",
        "loan_term_months": 0,
        "target_monthly_profit": "10000000",
    }

    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        return (
            '{"summary":"Owner-reviewed plan summary.",'
            '"sections":[{"title":"Operations","content":"Owner-reviewed operations plan."}]}'
        )

    monkeypatch.setattr(plans, "generate", fake_generate)

    assert client.post("/plans/generate-and-save", json=payload).status_code == 401
    denied = client.post(
        "/plans/generate-and-save",
        json=payload,
        headers=investor_headers,
    )
    assert denied.status_code == 403

    saved = client.post(
        "/plans/generate-and-save",
        json=payload,
        headers=owner_headers,
    )
    assert saved.status_code == 200
    assert saved.json()["plan_id"].startswith("plan-")


@pytest.mark.parametrize(
    "field,value",
    [
        ("funding_target", 1000.0),
        ("funding_target", "NaN"),
        ("funding_target", "0"),
        ("funding_target", "100000000000000000000"),
        ("funding_target", "1.001"),
        ("stage", "unknown"),
        ("summary", "  "),
    ],
)
def test_listing_rejects_invalid_or_untrusted_inputs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: object,
) -> None:
    headers = register_user(client, "owner@example.com")
    payload = listing_payload()
    plan_id = generate_saved_plan(
        client, headers, monkeypatch, "Samarqand Oshxona"
    )
    payload["plan_id"] = plan_id
    payload[field] = value

    response = client.post("/marketplace/listings", json=payload, headers=headers)

    assert response.status_code == 422


def test_marketplace_never_invents_return_or_risk_claims(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = register_user(client, "owner@example.com")
    plan_id = generate_saved_plan(
        client, headers, monkeypatch, "Samarqand Oshxona"
    )
    response = client.post(
        "/marketplace/listings",
        json={**listing_payload(plan_id), "public_financial_fields": ["monthly_revenue"], "request_financial_fields": ["dscr"]},
        headers=headers,
    )

    assert "target_return" not in response.json()
    assert "risk" not in response.json()
    assert "raised" not in response.json()


def test_public_listing_detail_shows_linked_plan_but_not_original_inputs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = register_user(client, "owner@example.com")
    plan_id = generate_saved_plan(
        client, headers, monkeypatch, "Samarqand Oshxona"
    )
    response = client.post(
        "/marketplace/listings",
        json={**listing_payload(plan_id), "public_financial_fields": ["monthly_revenue"], "request_financial_fields": ["dscr"]},
        headers=headers,
    )
    listing_id = response.json()["id"]

    detail = client.get(f"/marketplace/listings/{listing_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["plan_id"] == plan_id
    assert body["plan"]["summary"] == "Owner-reviewed plan summary."
    assert body["plan"]["calculations"] == {}
    assert body["request_financial_fields"] == ["dscr"]
    assert "request_payload" not in body

    client.patch(
        f"/marketplace/listings/{listing_id}/visibility",
        json={"is_published": False},
        headers=headers,
    )
    assert client.get(f"/marketplace/listings/{listing_id}").status_code == 404


def test_investor_verification_controls_detailed_financial_access(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = register_user(client, "kyc-owner@example.com")
    investor = register_user(client, "kyc-investor@example.com", role="investor")
    plan_id = generate_saved_plan(client, owner, monkeypatch, "Verified Investor Cafe")
    listing = client.post(
        "/marketplace/listings",
        json={**listing_payload(plan_id), "public_financial_fields": ["monthly_revenue"]},
        headers=owner,
    ).json()
    url = f"/marketplace/listings/{listing['id']}"
    assert client.get(url, headers=investor).json()["plan"]["calculations"] == {}
    submitted = client.put(
        "/investors/kyc",
        json={
            "full_name": "Investor Person", "organization": "Fund One", "country": "Uzbekistan",
            "investment_thesis": "We support growing local restaurants.",
            "source_of_funds": "Regulated investment fund capital.", "agreement_accepted": True,
        },
        headers=investor,
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"
    assert client.get(url, headers=investor).json()["plan"]["calculations"] == {}

    admin = register_user(client, "kyc-admin@example.com")
    with client.app.state.test_session_factory() as db:
        admin_id = db.scalar(select(User).where(User.email == "kyc-admin@example.com")).id
        db.get(User, admin_id).role = "admin"
        db.commit()
    queue = client.get("/admin/investor-verifications", headers=admin)
    assert queue.status_code == 200
    verification_id = queue.json()["items"][0]["id"]
    reviewed = client.patch(
        f"/admin/investor-verifications/{verification_id}",
        json={"status": "approved", "review_note": "Profile reviewed"}, headers=admin,
    )
    assert reviewed.status_code == 200
    assert client.get(url, headers=investor).json()["plan"]["calculations"]["monthly_revenue"] == "150000000.00"


def test_listing_cannot_reference_another_owners_saved_plan(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_headers = register_user(client, "owner@example.com")
    other_headers = register_user(client, "other@example.com")
    other_plan_id = generate_saved_plan(
        client, other_headers, monkeypatch, "Other Owner Restaurant"
    )

    response = client.post(
        "/marketplace/listings",
        json=listing_payload(other_plan_id),
        headers=owner_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "marketplace.plan_not_found"


def test_listing_cannot_reference_a_missing_saved_plan(client: TestClient) -> None:
    headers = register_user(client, "owner@example.com")

    response = client.post(
        "/marketplace/listings",
        json=listing_payload("plan-missing"),
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "marketplace.plan_not_found"


def test_saved_plans_are_only_returned_to_the_owner(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_headers = register_user(client, "owner@example.com")
    other_headers = register_user(client, "other@example.com")
    plan_id = generate_saved_plan(
        client, owner_headers, monkeypatch, "Samarqand Oshxona"
    )

    owner_plans = client.get("/plans/mine", headers=owner_headers)
    other_plans = client.get("/plans/mine", headers=other_headers)

    assert [item["id"] for item in owner_plans.json()["items"]] == [plan_id]
    assert other_plans.json()["items"] == []
    assert "request_payload" not in owner_plans.json()["items"][0]
