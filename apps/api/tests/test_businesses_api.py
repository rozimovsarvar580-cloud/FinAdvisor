from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import (
    AccountingRecord,
    Business,
    LedgerEntry,
    SavedBusinessPlan,
    TeamMembership,
    User,
)

client = TestClient(app)


@pytest.fixture
def business_users(monkeypatch: pytest.MonkeyPatch):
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
        id="business-api-owner",
        email="business-api-owner@example.com",
        name="Business Owner",
        role="tadbirkor",
        subscription_plan="free",
    )
    other_owner = User(
        id="other-business-api-owner",
        email="other-business-api-owner@example.com",
        name="Other Owner",
        role="tadbirkor",
        subscription_plan="pro",
    )
    with session_factory() as session:
        session.add_all([owner, other_owner])
        session.commit()

    def override_get_db():
        with session_factory() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)
    yield session_factory, owner, other_owner
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _business_payload(name: str = "Neighborhood bakery") -> dict[str, object]:
    return {
        "name": name,
        "sector_id": "retail_shop",
        "stage": "idea",
        "short_description": "A small local bakery.",
        "location": "Tashkent",
        "currency": "uzs",
    }


def test_business_crud_archive_and_owner_scoped_reads(business_users) -> None:
    _, _, other_owner = business_users
    created = client.post("/businesses", json=_business_payload())
    assert created.status_code == 201
    body = created.json()
    assert body["currency"] == "UZS"
    assert body["stage"] == "idea"

    fetched = client.get(f"/businesses/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]

    updated = client.patch(
        f"/businesses/{body['id']}",
        json={"name": "Updated bakery", "stage": "running"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated bakery"
    assert updated.json()["stage"] == "running"

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: other_owner)
    try:
        assert client.get(f"/businesses/{body['id']}").status_code == 404
        assert client.patch(
            f"/businesses/{body['id']}", json={"name": "Not yours"}
        ).status_code == 404
        assert client.post(f"/businesses/{body['id']}/archive").status_code == 404
        assert client.get("/businesses").json() == []
    finally:
        monkeypatch.undo()

    archived = client.post(f"/businesses/{body['id']}/archive")
    assert archived.status_code == 200
    assert archived.json()["archived_at"] is not None


def test_free_business_limit_is_enforced_and_archive_releases_slot(
    business_users,
) -> None:
    first = client.post("/businesses", json=_business_payload())
    assert first.status_code == 201
    capped = client.post("/businesses", json=_business_payload("Second bakery"))
    assert capped.status_code == 429
    assert capped.json()["detail"]["code"] == "businesses.limit_reached"
    assert capped.json()["detail"]["limit"] == 1

    archived = client.post(f"/businesses/{first.json()['id']}/archive")
    assert archived.status_code == 200
    assert client.get("/businesses").json() == []
    assert len(client.get("/businesses?include_archived=true").json()) == 1
    created_after_archive = client.post(
        "/businesses", json=_business_payload("Second bakery")
    )
    assert created_after_archive.status_code == 201


def test_business_and_plan_association_is_owner_scoped(business_users) -> None:
    session_factory, _, other_owner = business_users
    business_response = client.post("/businesses", json=_business_payload())
    assert business_response.status_code == 201
    business_id = business_response.json()["id"]

    plan_response = client.post(
        "/plans",
        json={
            "business_id": business_id,
            "business_name": "Neighborhood bakery",
            "location": "Tashkent",
            "sector_id": "retail_shop",
            "inputs": {
                "revenue_model_type": "unit_sales",
                "cost_categories": ["inventory_purchases"],
                "staff_roles": ["cashier"],
                "planned_units": "100",
            },
        },
    )
    assert plan_response.status_code == 201
    assert plan_response.json()["business_id"] == business_id
    with session_factory() as session:
        saved_plan = session.get(SavedBusinessPlan, plan_response.json()["id"])
        assert saved_plan is not None
        assert saved_plan.business_id == business_id

    other_business = Business(
        id="other-business",
        owner_id=other_owner.id,
        name="Other business",
        sector_id="retail_shop",
        location="Samarkand",
        currency="UZS",
    )
    with session_factory() as session:
        session.add(other_business)
        session.commit()
    invalid_plan = client.post(
        "/plans",
        json={
            "business_id": other_business.id,
            "business_name": "Invalidly attached plan",
            "location": "Tashkent",
            "sector_id": "retail_shop",
            "inputs": {
                "revenue_model_type": "unit_sales",
                "cost_categories": ["inventory_purchases"],
                "staff_roles": ["cashier"],
                "planned_units": "100",
            },
        },
    )
    assert invalid_plan.status_code == 404


def test_accounting_entries_and_records_are_attached_to_owned_businesses(
    business_users,
) -> None:
    session_factory, owner, other_owner = business_users
    business_response = client.post("/businesses", json=_business_payload())
    assert business_response.status_code == 201
    business_id = business_response.json()["id"]

    entry_response = client.post(
        "/accounting/entries",
        json={
            "business_id": business_id,
            "entry_date": "2026-01-01",
            "category": "sales",
            "amount": "100",
        },
    )
    assert entry_response.status_code == 201
    assert entry_response.json()["business_id"] == business_id

    accountant = User(
        id="business-api-accountant",
        email="business-api-accountant@example.com",
        name="Business Accountant",
        role="buxgalter",
    )
    other_business = Business(
        id="accounting-other-business",
        owner_id=other_owner.id,
        name="Other business",
        sector_id="retail_shop",
        location="Samarkand",
        currency="UZS",
    )
    with session_factory() as session:
        session.add_all(
            [
                accountant,
                TeamMembership(
                    owner_id=owner.id,
                    accountant_user_id=accountant.id,
                ),
                other_business,
            ]
        )
        session.commit()

    override = pytest.MonkeyPatch()
    override.setitem(app.dependency_overrides, get_current_user, lambda: accountant)
    try:
        sync_response = client.post(
            "/accounting/sync/expenses",
            json={
                "business_id": business_id,
                "client_id": "expense-1",
                "data": {
                    "date": "2026-01-01",
                    "category": "rent",
                    "amount": "25",
                },
            },
        )
        assert sync_response.status_code == 200
        assert sync_response.json()["business_id"] == business_id
        rejected = client.post(
            "/accounting/sync/expenses",
            json={
                "business_id": other_business.id,
                "client_id": "expense-2",
                "data": {
                    "date": "2026-01-01",
                    "category": "rent",
                    "amount": "25",
                },
            },
        )
        assert rejected.status_code == 404
    finally:
        override.undo()

    with session_factory() as session:
        ledger_entry = session.get(LedgerEntry, entry_response.json()["id"])
        accounting_record = session.get(AccountingRecord, sync_response.json()["id"])
        assert ledger_entry is not None
        assert ledger_entry.business_id == business_id
        assert accounting_record is not None
        assert accounting_record.business_id == business_id


def test_reports_filter_by_business_and_check_business_ownership(
    business_users,
) -> None:
    session_factory, owner, other_owner = business_users
    with session_factory() as session:
        db_owner = session.get(User, owner.id)
        assert db_owner is not None
        db_owner.subscription_plan = "business"
        session.commit()
    own_business = client.post("/businesses", json=_business_payload())
    assert own_business.status_code == 201
    second_business = client.post(
        "/businesses", json=_business_payload("Second bakery")
    )
    assert second_business.status_code == 201
    other_business = Business(
        id="report-other-business",
        owner_id=other_owner.id,
        name="Other business",
        sector_id="retail_shop",
        location="Samarkand",
        currency="UZS",
    )
    with session_factory() as session:
        session.add_all(
            [
                other_business,
                AccountingRecord(
                    id="report-own-sale",
                    owner_id=owner.id,
                    business_id=own_business.json()["id"],
                    resource="sales",
                    client_id="own-sale",
                    data={"date": datetime.now(UTC).date().isoformat(), "amount": "125"},
                ),
                AccountingRecord(
                    id="report-other-sale",
                    owner_id=owner.id,
                    business_id=second_business.json()["id"],
                    resource="sales",
                    client_id="other-sale",
                    data={"date": datetime.now(UTC).date().isoformat(), "amount": "75"},
                ),
            ]
        )
        session.commit()

    all_businesses = client.get("/reports/year")
    one_business = client.get(
        f"/reports/year?business_id={own_business.json()['id']}"
    )
    assert all_businesses.status_code == 200
    assert one_business.status_code == 200
    assert all_businesses.json()["revenue"] == "200.00"
    assert one_business.json()["revenue"] == "125.00"
    assert (
        client.get(f"/reports/year?business_id={other_business.id}").status_code
        == 404
    )


def test_invalid_business_fields_and_sector_are_rejected(business_users) -> None:
    invalid_sector = client.post(
        "/businesses",
        json={**_business_payload(), "sector_id": "unknown-sector"},
    )
    assert invalid_sector.status_code == 422

    invalid_currency = client.post(
        "/businesses",
        json={**_business_payload(), "currency": "US"},
    )
    assert invalid_currency.status_code == 422

    created = client.post("/businesses", json=_business_payload())
    assert created.status_code == 201
    empty_update = client.patch(f"/businesses/{created.json()['id']}", json={})
    assert empty_update.status_code == 422
