from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import (
    AIUsageDaily,
<<<<<<< HEAD
=======
    AuditLog,
>>>>>>> loop/work
    CommissionLedger,
    Invoice,
    Payment,
    Subscription,
    User,
)

<<<<<<< HEAD
client = TestClient(app)


@pytest.fixture
def admin_revenue_context(monkeypatch):
=======

@pytest.fixture
def admin_revenue_context(monkeypatch: pytest.MonkeyPatch):
>>>>>>> loop/work
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
<<<<<<< HEAD
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
=======
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    admin = User(
        id="revenue-admin",
        email="admin@example.com",
        name="Revenue Admin",
        role="admin",
    )
    weekly_owner = User(
        id="weekly-owner",
        email="weekly@example.com",
        name="Weekly Owner",
        role="tadbirkor",
        subscription_plan="pro",
    )
    monthly_owner = User(
        id="monthly-owner",
        email="monthly@example.com",
        name="Monthly Owner",
        role="tadbirkor",
        subscription_plan="business",
    )
    canceled_owner = User(
        id="canceled-owner",
        email="canceled@example.com",
        name="Canceled Owner",
        role="tadbirkor",
        subscription_plan="free",
    )
    now = datetime.now(UTC)
    current_period_start = now - timedelta(days=1)
    current_period_end = now + timedelta(days=6)
    weekly_subscription = Subscription(
        id="weekly-subscription",
        user_id=weekly_owner.id,
        plan="pro",
        status="active",
        billing_period="weekly",
        amount_minor=1000,
        currency="USD",
        current_period_start=current_period_start,
        current_period_end=current_period_end,
    )
    monthly_subscription = Subscription(
        id="monthly-subscription",
        user_id=monthly_owner.id,
        plan="business",
        status="active",
        billing_period="monthly",
        amount_minor=2000,
        currency="USD",
        current_period_start=current_period_start,
        current_period_end=current_period_end,
    )
    canceled_subscription = Subscription(
        id="canceled-subscription",
        user_id=canceled_owner.id,
        plan="pro",
        status="canceled",
        billing_period="weekly",
        amount_minor=1000,
        currency="USD",
        updated_at=now,
    )
    paid_invoice = Invoice(
        id="paid-invoice",
        user_id=weekly_owner.id,
        subscription_id=weekly_subscription.id,
        invoice_number="INV-PAID",
        amount_minor=1000,
        currency="USD",
        status="paid",
        paid_at=now,
    )
    failed_invoice = Invoice(
        id="failed-invoice",
        user_id=monthly_owner.id,
        subscription_id=monthly_subscription.id,
        invoice_number="INV-FAILED",
        amount_minor=2000,
        currency="USD",
        status="open",
    )
    paid_payment = Payment(
        id="paid-payment",
        invoice_id=paid_invoice.id,
        user_id=weekly_owner.id,
        provider="fake",
        amount_minor=1000,
        currency="USD",
        status="succeeded",
        paid_at=now,
        created_at=now,
    )
    failed_payment = Payment(
        id="failed-payment",
        invoice_id=failed_invoice.id,
        user_id=monthly_owner.id,
        provider="fake",
        amount_minor=2000,
        currency="USD",
        status="failed",
        failed_at=now,
        created_at=now,
    )
    usage = AIUsageDaily(
        user_id=weekly_owner.id,
        usage_date=now.date(),
        requests=2,
        completed_requests=2,
        input_tokens=100,
        output_tokens=50,
        token_usage_complete=True,
        estimated_cost_usd=Decimal("0.03"),
        cost_pricing_complete=True,
        cost_pricing_verified=True,
    )
    commission = CommissionLedger(
        id="accrued-commission",
        user_id=weekly_owner.id,
        source_entry_id="revenue-entry-1",
        revenue_year=now.year,
        revenue_minor=100000,
        commission_minor=2500,
        revenue_date=now.date(),
        currency="UZS",
        status="accrued",
    )
    with session_factory() as session:
        session.add_all(
            (
                admin,
                weekly_owner,
                monthly_owner,
                canceled_owner,
                weekly_subscription,
                monthly_subscription,
                canceled_subscription,
                paid_invoice,
                failed_invoice,
                paid_payment,
                failed_payment,
                usage,
                commission,
            )
        )
        session.commit()
>>>>>>> loop/work

    def override_get_db():
        with session_factory() as session:
            yield session

<<<<<<< HEAD
    admin = User(
        id="revenue-admin",
        email="admin@example.test",
        name="Admin",
        role="admin",
    )
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: admin)
    yield session_factory, admin
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)
=======
    current_user = {"user": admin}
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: current_user["user"])
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    yield current_user
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_db, None)
>>>>>>> loop/work
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


<<<<<<< HEAD
def _insert_paid_invoice(session, *, user_id: str, suffix: str, currency: str) -> str:
    invoice = Invoice(
        id=f"invoice-{suffix}",
        user_id=user_id,
        invoice_number=f"INV-{suffix}",
        amount_minor=2000,
        currency=currency,
        status="paid",
    )
    session.add(invoice)
    session.flush()
    session.add(
        Payment(
            id=f"payment-{suffix}",
            invoice_id=invoice.id,
            user_id=user_id,
            provider="test",
            amount_minor=2000,
            currency=currency,
            status="succeeded",
            paid_at=datetime.now(UTC) - timedelta(days=2),
        )
    )
    return invoice.id


def test_admin_revenue_dashboard_reports_currency_safe_metrics(
    admin_revenue_context,
):
    session_factory, _admin = admin_revenue_context
    now = datetime.now(UTC)
    with session_factory() as session:
        session.add_all(
            [
                User(
                    id="pro-owner",
                    email="pro@example.test",
                    name="Pro",
                    subscription_plan="pro",
                ),
                User(
                    id="business-owner",
                    email="business@example.test",
                    name="Business",
                    subscription_plan="business",
                ),
                User(
                    id="canceled-owner",
                    email="canceled@example.test",
                    name="Canceled",
                ),
                User(
                    id="expired-owner",
                    email="expired@example.test",
                    name="Expired",
                ),
            ]
        )
        session.flush()
        session.add_all(
            [
                Subscription(
                    id="pro-weekly",
                    user_id="pro-owner",
                    plan="pro",
                    status="active",
                    billing_period="weekly",
                    amount_minor=1000,
                    currency="USD",
                    current_period_end=now + timedelta(days=5),
                ),
                Subscription(
                    id="business-monthly",
                    user_id="business-owner",
                    plan="business",
                    status="active",
                    billing_period="monthly",
                    amount_minor=5200,
                    currency="USD",
                    current_period_end=now + timedelta(days=20),
                ),
                Subscription(
                    id="recently-canceled",
                    user_id="canceled-owner",
                    plan="pro",
                    status="canceled",
                    billing_period="weekly",
                    amount_minor=1000,
                    currency="USD",
                    updated_at=now - timedelta(days=3),
                ),
                Subscription(
                    id="expired-active",
                    user_id="expired-owner",
                    plan="business",
                    status="active",
                    billing_period="yearly",
                    amount_minor=52000,
                    currency="USD",
                    current_period_end=now - timedelta(days=1),
                ),
            ]
        )
        _insert_paid_invoice(
            session, user_id="pro-owner", suffix="pro", currency="USD"
        )
        _insert_paid_invoice(
            session, user_id="business-owner", suffix="business", currency="UZS"
        )
        session.add(
            Payment(
                id="failed-payment",
                invoice_id="invoice-pro",
                user_id="pro-owner",
                provider="test",
                amount_minor=2000,
                currency="USD",
                status="failed",
                failed_at=now - timedelta(days=1),
            )
        )
        session.add_all(
            [
                AIUsageDaily(
                    user_id="pro-owner",
                    usage_date=now.date(),
                    requests=2,
                    completed_requests=2,
                    input_tokens=100,
                    output_tokens=80,
                    token_usage_complete=True,
                    estimated_cost_usd=Decimal("0.12"),
                    cost_pricing_complete=True,
                    cost_pricing_verified=True,
                ),
                AIUsageDaily(
                    user_id="business-owner",
                    usage_date=now.date(),
                    requests=1,
                    completed_requests=1,
                    unknown_token_usage_requests=1,
                    token_usage_complete=False,
                    estimated_cost_usd=Decimal(0),
                    cost_pricing_complete=False,
                    cost_pricing_verified=False,
                ),
                CommissionLedger(
                    id="accrued-commission",
                    user_id="business-owner",
                    source_entry_id="revenue-entry-1",
                    revenue_year=now.year,
                    revenue_minor=10000,
                    commission_minor=400,
                    currency="UZS",
                    status="accrued",
                ),
                CommissionLedger(
                    id="paid-commission",
                    user_id="business-owner",
                    source_entry_id="revenue-entry-2",
                    revenue_year=now.year,
                    revenue_minor=5000,
                    commission_minor=200,
                    currency="UZS",
                    status="paid",
                ),
            ]
        )
        session.commit()

    response = client.get("/admin/revenue")
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["active_subscribers_total"] == 2
    assert report["active_subscribers_by_plan"] == {"pro": 1, "business": 1}
    assert report["cancellations_30d"] == 1
    assert report["cancellation_rate_percent_30d"] == "33.33"
    assert report["failed_payment_attempts_30d"] == 1
    assert report["weekly_recurring_revenue"] == [
        {"currency": "USD", "amount_minor": 2200, "amount": "22.00"}
    ]
    assert report["monthly_recurring_revenue"] == [
        {"currency": "USD", "amount_minor": 9533, "amount": "95.33"}
    ]
    assert report["gross_subscription_payments_7d"] == [
        {"currency": "USD", "amount_minor": 2000, "amount": "20.00"},
        {"currency": "UZS", "amount_minor": 2000, "amount": "20.00"},
    ]
    assert report["accrued_commission"] == [
        {"currency": "UZS", "amount_minor": 400, "amount": "4.00"}
    ]
    assert Decimal(report["ai_cost_usd_30d"]) == Decimal("0.12")
    assert report["ai_cost_complete_30d"] is False
    assert report["ai_cost_is_estimate_30d"] is True
    users_by_id = {user["user_id"]: user for user in report["users"]}
    assert (
        users_by_id["pro-owner"]["subscription_revenue_30d"][0]["currency"]
        == "USD"
    )
    assert (
        users_by_id["business-owner"]["subscription_revenue_30d"][0]["currency"]
        == "UZS"
    )
    assert users_by_id["business-owner"]["ai_cost_complete"] is False


def test_admin_revenue_csv_is_admin_only_and_escapes_spreadsheet_formulas(
    admin_revenue_context,
):
    session_factory, _admin = admin_revenue_context
    with session_factory() as session:
        session.add(
            User(
                id="csv-user",
                email="=HYPERLINK(\"https://example.test\")@example.test",
                name="CSV User",
            )
        )
        session.flush()
        session.add(
            AIUsageDaily(
                user_id="csv-user",
                usage_date=datetime.now(UTC).date(),
                requests=1,
                completed_requests=1,
                input_tokens=100,
                output_tokens=50,
                token_usage_complete=True,
                estimated_cost_usd=Decimal("0.12"),
                cost_pricing_complete=True,
                cost_pricing_verified=True,
            )
        )
        session.commit()

    response = client.get("/admin/revenue/export")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=admin_revenue.csv" in response.headers[
        "content-disposition"
    ]
    assert "'=HYPERLINK" in response.text
    assert "active_subscribers_total" in response.text
    assert "ai_cost_vs_subscription_revenue_30d" in response.text
    assert "ai_cost_usd" in response.text
    assert "0.12" in response.text


def test_non_admin_cannot_read_or_export_revenue(admin_revenue_context, monkeypatch):
    _session_factory, _admin = admin_revenue_context
    owner = User(
        id="revenue-owner",
        email="owner@example.test",
        name="Owner",
        role="tadbirkor",
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: owner)

    assert client.get("/admin/revenue").status_code == 403
    assert client.get("/admin/revenue/export").status_code == 403
=======
def test_admin_revenue_dashboard_aggregates_billing_commission_and_ai_cost(
    admin_revenue_context,
) -> None:
    response = TestClient(app).get("/admin/revenue")

    assert response.status_code == 200
    body = response.json()
    assert body["mrr"] == [
        {"currency": "USD", "amount_minor": 6333, "amount_decimal": "63.33"}
    ]
    assert body["weekly_revenue"] == [
        {"currency": "USD", "amount_minor": 1000, "amount_decimal": "10.00"}
    ]
    assert body["active_subscribers_by_plan"] == {"business": 1, "pro": 1}
    assert body["current_active_subscribers"] == 2
    assert body["churned_subscribers"] == 1
    assert body["churn_rate_percent"] == "33.33"
    assert body["failed_payment_count"] == 1
    assert body["accrued_commission"] == [
        {"currency": "UZS", "amount_minor": 2500, "amount_decimal": "25.00"}
    ]
    assert body["ai_financials_by_user"] == [
        {
            "user_id": "weekly-owner",
            "email": "weekly@example.com",
            "plan": "pro",
            "subscription_revenue_minor_usd": 1000,
            "subscription_revenue_usd": "10.00",
            "estimated_ai_cost_usd": "0.03",
            "token_usage_complete": True,
            "cost_pricing_complete": True,
        }
    ]


def test_admin_revenue_csv_is_exported_and_non_admin_is_forbidden(
    admin_revenue_context,
) -> None:
    client = TestClient(app)
    export = client.get("/admin/revenue/export")
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert 'filename="revenue_dashboard_' in export.headers["content-disposition"]
    assert "weekly_revenue" in export.text
    assert "weekly@example.com" in export.text

    admin_revenue_context["user"] = User(
        id="not-admin",
        email="owner@example.com",
        name="Owner",
        role="tadbirkor",
    )
    forbidden = client.get("/admin/revenue")
    assert forbidden.status_code == 403


def test_admin_user_search_update_and_subscriptions_are_admin_only(admin_revenue_context) -> None:
    client = TestClient(app)
    users = client.get("/admin/users", params={"q": "weekly@example.com"})
    assert users.status_code == 200
    assert [row["email"] for row in users.json()["items"]] == ["weekly@example.com"]
    user_id = users.json()["items"][0]["id"]
    updated = client.patch(f"/admin/users/{user_id}", json={"role": "buxgalter", "is_suspended": True})
    assert updated.status_code == 200
    assert updated.json()["role"] == "buxgalter"
    assert updated.json()["is_suspended"] is True
    assert client.get("/admin/subscriptions").status_code == 200
    admin_revenue_context["user"] = User(id="non-admin", email="user@example.com", name="User", role="tadbirkor")
    assert client.get("/admin/users").status_code == 403


def test_audit_log_is_admin_only_and_includes_actor_ip_and_time(admin_revenue_context) -> None:
    get_db_override = app.dependency_overrides[get_db]
    with next(get_db_override()) as session:
        session.add(AuditLog(id="audit-entry", actor_id="revenue-admin", action="export", ip_address="192.0.2.1"))
        session.commit()
    client = TestClient(app)
    response = client.get("/admin/audit-log")
    assert response.status_code == 200
    entry = response.json()["items"][0]
    assert entry["actor_id"] == "revenue-admin"
    assert entry["action"] == "export"
    assert entry["ip_address"] == "192.0.2.1"
    assert entry["created_at"]
    admin_revenue_context["user"] = User(id="non-admin", email="user@example.com", name="User", role="tadbirkor")
    assert client.get("/admin/audit-log").status_code == 403
>>>>>>> loop/work
