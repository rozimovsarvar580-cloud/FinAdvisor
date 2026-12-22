from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import Business, LedgerEntry, SavedBusinessPlan, User

client = TestClient(app)


@pytest.fixture
def dashboard_users(monkeypatch: pytest.MonkeyPatch):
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
        id="dashboard-api-owner",
        email="dashboard-api-owner@example.com",
        name="Dashboard Owner",
        role="tadbirkor",
    )
    other_owner = User(
        id="dashboard-api-other",
        email="dashboard-api-other@example.com",
        name="Other Owner",
        role="tadbirkor",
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


def _previous_month_start(today: date) -> date:
    if today.month == 1:
        return date(today.year - 1, 12, 1)
    return date(today.year, today.month - 1, 1)


def test_business_dashboard_uses_owned_ledger_and_saved_plan(dashboard_users) -> None:
    session_factory, owner, _ = dashboard_users
    business = Business(
        id="dashboard-business",
        owner_id=owner.id,
        name="Neighborhood bakery",
        sector_id="retail_shop",
        location="Tashkent",
        currency="UZS",
    )
    today = datetime.now(UTC).date()
    current_month = date(today.year, today.month, 1)
    previous_month = _previous_month_start(today)
    with session_factory() as session:
        session.add_all(
            [
                business,
                LedgerEntry(
                    id="dashboard-income-previous",
                    owner_id=owner.id,
                    business_id=business.id,
                    entry_date=previous_month,
                    category="income",
                    amount=Decimal(1000),
                ),
                LedgerEntry(
                    id="dashboard-expense-previous",
                    owner_id=owner.id,
                    business_id=business.id,
                    entry_date=previous_month,
                    category="expense",
                    amount=Decimal(600),
                ),
                LedgerEntry(
                    id="dashboard-income-current",
                    owner_id=owner.id,
                    business_id=business.id,
                    entry_date=current_month,
                    category="income",
                    amount=Decimal(1500),
                ),
                LedgerEntry(
                    id="dashboard-expense-current",
                    owner_id=owner.id,
                    business_id=business.id,
                    entry_date=current_month,
                    category="expense",
                    amount=Decimal(900),
                ),
                SavedBusinessPlan(
                    id="dashboard-plan",
                    owner_id=owner.id,
                    business_id=business.id,
                    business_name=business.name,
                    location=business.location,
                    sector_id=business.sector_id,
                    inputs={
                        "other_startup_cost": "200",
                        "loan_amount": "5000",
                        "market_size": "10000",
                        "cash_balance": "15000",
                        "monthly_rent": "500",
                    },
                    request_payload={},
                    generated_plan={
                        "calculations": {
                            "monthly_revenue": "5000",
                            "monthly_operating_profit": "1000",
                            "total_startup_cost": "1000",
                            "startup_capex": "800",
                            "break_even_revenue": "3000",
                            "loan_first_payment": "50",
                            "annual_debt_service": "600",
                            "monthly_cost_of_goods": "2000",
                            "monthly_fixed_costs": "3000",
                            "monthly_payroll": "1000",
                            "annual_operating_cash_flow": "12000",
                        }
                    },
                ),
            ]
        )
        session.commit()

    response = client.get(f"/businesses/{business.id}/dashboard")

    assert response.status_code == 200
    body = response.json()
    assert body["actuals"]["revenue"] == "2500.00"
    assert body["actuals"]["expenses"] == "1500.00"
    assert body["actuals"]["profit"] == "1000.00"
    assert body["forecast"]["revenue_growth_percent"] == "50.00"
    assert len(body["forecast"]["months"]) == 12
    assert body["forecast"]["months"][0]["revenue"] == "5000.00"
    assert body["forecast"]["months"][0]["expenses"] == "4000.00"
    assert len(body["charts"]["forecast"]) == 12
    assert body["charts"]["startup_budget"] == {
        "capex_share_percent": 80,
        "other_share_percent": 20,
    }
    assert body["startup_budget"] == {
        "total": "1000.00",
        "equipment_and_capex": "800.00",
        "other": "200.00",
    }
    assert body["loans"]["principal"] == "5000.00"
    assert body["health"]["market_size"]["value"] == "10000.00"
    assert body["health"]["market_size"]["verified"] is False
    assert body["health"]["score"] is not None
    assert body["health"]["risk"] in {"strong", "watch", "weak"}
    assert body["health"]["benchmark_verified"] is False
    assert body["health"]["ring_dash_offset_percent"] is not None

    overview = client.get("/businesses/dashboard")
    assert overview.status_code == 200
    assert overview.json()["count"] == 1
    assert overview.json()["items"][0]["business_id"] == business.id
    assert overview.json()["comparison"][0]["width_percent"] == 100


def test_business_dashboard_has_explicit_empty_state_and_owner_scope(
    dashboard_users, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_factory, owner, other_owner = dashboard_users
    own_business = Business(
        id="dashboard-empty-business",
        owner_id=owner.id,
        name="New business",
        sector_id="retail_shop",
    )
    other_business = Business(
        id="dashboard-private-business",
        owner_id=other_owner.id,
        name="Private business",
        sector_id="retail_shop",
    )
    with session_factory() as session:
        session.add_all([own_business, other_business])
        session.commit()

    empty = client.get(f"/businesses/{own_business.id}/dashboard")
    assert empty.status_code == 200
    body = empty.json()
    assert body["actuals"]["revenue"] is None
    assert body["actuals"]["expenses"] is None
    assert body["forecast"]["months"] is None
    assert "actual_income" in body["missing_fields"]
    assert "revenue_forecast" in body["missing_fields"]

    monkeypatch.setitem(
        app.dependency_overrides, get_current_user, lambda: other_owner
    )
    assert (
        client.get(f"/businesses/{own_business.id}/dashboard").status_code == 404
    )
    assert client.get("/businesses/dashboard").json()["count"] == 1
