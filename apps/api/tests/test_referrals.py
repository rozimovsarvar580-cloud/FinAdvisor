import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import billing
from finadvisor_api.auth import get_current_user
from finadvisor_api.database import Base, get_db
from finadvisor_api.main import app
from finadvisor_api.models import (
    Invoice,
    Referral,
    ReferralReward,
    Subscription,
    User,
)
from finadvisor_api.payment_provider import FakePaymentProvider

client = TestClient(app)


@pytest.fixture
def referral_context(monkeypatch: pytest.MonkeyPatch):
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
    users = {
        "referrer": User(
            id="referral-owner",
            email="referrer@example.com",
            name="Referrer",
            role="tadbirkor",
        ),
        "referred": User(
            id="referral-customer",
            email="referred@example.com",
            name="Referred",
            role="tadbirkor",
        ),
    }
    with session_factory() as session:
        session.add_all(users.values())
        session.commit()

    def override_get_db():
        with session_factory() as session:
            yield session

    current_user = {"user": users["referred"]}
    provider = FakePaymentProvider("referral-webhook-secret")
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: current_user["user"])
    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    monkeypatch.setattr(billing, "get_payment_provider", lambda: provider)
    monkeypatch.setattr(billing, "send_transactional_email", lambda *args, **kwargs: None)
    yield session_factory, users, current_user, provider
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _send_successful_payment(
    provider: FakePaymentProvider,
    invoice_id: str,
    event_id: str,
    payment_id: str,
    amount_minor: int = 1000,
) -> dict[str, object]:
    raw = json.dumps(
        {
            "id": event_id,
            "type": "payment.succeeded",
            "data": {
                "invoice": invoice_id,
                "payment": payment_id,
                "amount_minor": amount_minor,
                "currency": "USD",
            },
        },
        separators=(",", ":"),
    ).encode()
    response = client.post(
        "/billing/webhook",
        content=raw,
        headers={"x-webhook-signature": provider.sign_webhook(raw)},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_referral_summary_exposes_own_code_and_reward_balance(referral_context) -> None:
    _session_factory, users, current_user, _provider = referral_context
    current_user["user"] = users["referrer"]

    response = client.get("/referrals/me")

    assert response.status_code == 200
    assert response.json() == {
        "referral_code": users["referrer"].referral_code,
        "referred_businesses": 0,
        "reward_days_earned": 0,
        "reward_days_pending": 0,
    }
    assert len(users["referrer"].referral_code) == 12


def test_referral_claim_is_single_use_and_rejects_self_referrals(referral_context) -> None:
    _session_factory, users, current_user, _provider = referral_context
    response = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code.lower()},
    )
    assert response.status_code == 201
    assert response.json() == {"claimed": True}

    repeated = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code},
    )
    assert repeated.status_code == 201
    assert repeated.json() == {"claimed": True}

    conflicting_referrer = User(
        id="other-referrer",
        email="other-referrer@example.com",
        name="Other Referrer",
    )
    with _session_factory() as session:
        session.add(conflicting_referrer)
        session.commit()
        conflicting_code = conflicting_referrer.referral_code

    conflict = client.post(
        "/referrals/claim", json={"referral_code": conflicting_code}
    )
    assert conflict.status_code == 409

    current_user["user"] = users["referrer"]
    self_claim = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code},
    )
    assert self_claim.status_code == 400


def test_existing_paying_customer_cannot_claim_a_referral(referral_context) -> None:
    session_factory, users, _current_user, _provider = referral_context
    with session_factory() as session:
        session.add(
            Invoice(
                id="prior-paid-invoice",
                user_id=users["referred"].id,
                invoice_number="INV-PRIOR",
                amount_minor=1000,
                currency="USD",
                status="paid",
                paid_at=datetime.now(UTC),
            )
        )
        session.commit()

    response = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code},
    )
    assert response.status_code == 409


def test_first_verified_payment_grants_each_reward_once_and_defers_unapplied_days(
    referral_context,
) -> None:
    session_factory, users, current_user, provider = referral_context
    claim = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code},
    )
    assert claim.status_code == 201

    now = datetime.now(UTC)
    referred_end = now + timedelta(days=7)
    referred_subscription = Subscription(
        id="referred-subscription",
        user_id=users["referred"].id,
        plan="pro",
        status="incomplete",
        billing_period="weekly",
        amount_minor=1000,
        provider="fake",
        current_period_end=referred_end,
    )
    referred_invoice = Invoice(
        id="referred-first-invoice",
        user_id=users["referred"].id,
        subscription_id=referred_subscription.id,
        invoice_number="INV-REFERRED",
        amount_minor=1000,
        currency="USD",
        status="open",
        period_start=now,
        period_end=referred_end,
    )
    with session_factory() as session:
        session.add_all((referred_subscription, referred_invoice))
        session.commit()

    _send_successful_payment(
        provider,
        referred_invoice.id,
        "referred-payment-event",
        "referred-payment",
    )
    with session_factory() as session:
        referral = session.query(Referral).one()
        rewards = session.query(ReferralReward).order_by(
            ReferralReward.beneficiary_user_id
        ).all()
        referred_subscription = session.get(Subscription, "referred-subscription")
        assert referral.first_paid_invoice_id == "referred-first-invoice"
        assert len(rewards) == 2
        assert all(reward.days == 7 for reward in rewards)
        referred_reward = next(
            reward
            for reward in rewards
            if reward.beneficiary_user_id == users["referred"].id
        )
        referrer_reward = next(
            reward
            for reward in rewards
            if reward.beneficiary_user_id == users["referrer"].id
        )
        assert referred_reward.status == "applied"
        assert referred_reward.applied_subscription_id == "referred-subscription"
        assert referrer_reward.status == "pending"
        assert referred_subscription.current_period_end.replace(tzinfo=UTC) == (
            referred_end + timedelta(days=7)
        )

    repeated_event = _send_successful_payment(
        provider,
        "referred-first-invoice",
        "referred-payment-event",
        "referred-payment",
    )
    assert repeated_event["duplicate"] is True

    referrer_end = now + timedelta(days=14)
    referrer_subscription = Subscription(
        id="referrer-subscription",
        user_id=users["referrer"].id,
        plan="pro",
        status="active",
        billing_period="weekly",
        amount_minor=1000,
        provider="fake",
        current_period_end=referrer_end,
    )
    referrer_invoice = Invoice(
        id="referrer-invoice",
        user_id=users["referrer"].id,
        subscription_id=referrer_subscription.id,
        invoice_number="INV-REFERRER",
        amount_minor=1000,
        currency="USD",
        status="open",
        period_start=now,
        period_end=referrer_end,
    )
    with session_factory() as session:
        session.add_all((referrer_subscription, referrer_invoice))
        session.commit()

    _send_successful_payment(
        provider,
        referrer_invoice.id,
        "referrer-payment-event",
        "referrer-payment",
    )
    with session_factory() as session:
        rewards = session.query(ReferralReward).all()
        referrer_reward = next(
            reward
            for reward in rewards
            if reward.beneficiary_user_id == users["referrer"].id
        )
        referrer_subscription = session.get(
            Subscription, "referrer-subscription"
        )
        assert referrer_reward.status == "applied"
        assert referrer_reward.applied_subscription_id == "referrer-subscription"
        assert referrer_subscription.current_period_end.replace(tzinfo=UTC) == (
            referrer_end + timedelta(days=7)
        )

    current_user["user"] = users["referrer"]
    summary = client.get("/referrals/me")
    assert summary.json()["referred_businesses"] == 1
    assert summary.json()["reward_days_earned"] == 7
    assert summary.json()["reward_days_pending"] == 0


def test_zero_amount_payment_does_not_trigger_referral_rewards(referral_context) -> None:
    session_factory, users, _current_user, provider = referral_context
    claim = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code},
    )
    assert claim.status_code == 201

    now = datetime.now(UTC)
    subscription = Subscription(
        id="zero-payment-subscription",
        user_id=users["referred"].id,
        plan="pro",
        status="incomplete",
        billing_period="weekly",
        amount_minor=0,
        provider="fake",
        current_period_end=now + timedelta(days=7),
    )
    invoice = Invoice(
        id="zero-payment-invoice",
        user_id=users["referred"].id,
        subscription_id=subscription.id,
        invoice_number="INV-ZERO",
        amount_minor=0,
        currency="USD",
        status="open",
    )
    with session_factory() as session:
        session.add_all((subscription, invoice))
        session.commit()

    _send_successful_payment(
        provider,
        invoice.id,
        "zero-payment-event",
        "zero-payment",
        amount_minor=0,
    )

    with session_factory() as session:
        referral = session.query(Referral).one()
        assert referral.first_paid_invoice_id is None
        assert session.query(ReferralReward).count() == 0


def test_referrer_with_active_subscription_gets_days_immediately(referral_context) -> None:
    session_factory, users, _current_user, provider = referral_context
    claim = client.post(
        "/referrals/claim",
        json={"referral_code": users["referrer"].referral_code},
    )
    assert claim.status_code == 201

    now = datetime.now(UTC)
    referrer_end = now + timedelta(days=14)
    referrer_subscription = Subscription(
        id="active-referrer-subscription",
        user_id=users["referrer"].id,
        plan="pro",
        status="active",
        billing_period="weekly",
        amount_minor=1000,
        provider="fake",
        current_period_end=referrer_end,
    )
    referred_end = now + timedelta(days=7)
    referred_subscription = Subscription(
        id="active-referred-subscription",
        user_id=users["referred"].id,
        plan="pro",
        status="incomplete",
        billing_period="weekly",
        amount_minor=1000,
        provider="fake",
        current_period_end=referred_end,
    )
    invoice = Invoice(
        id="active-referred-invoice",
        user_id=users["referred"].id,
        subscription_id=referred_subscription.id,
        invoice_number="INV-ACTIVE-REFERRED",
        amount_minor=1000,
        currency="USD",
        status="open",
        period_start=now,
        period_end=referred_end,
    )
    with session_factory() as session:
        session.add_all((referrer_subscription, referred_subscription, invoice))
        session.commit()

    _send_successful_payment(
        provider,
        invoice.id,
        "active-referred-payment-event",
        "active-referred-payment",
    )

    with session_factory() as session:
        rewards = session.query(ReferralReward).all()
        referrer_reward = next(
            reward
            for reward in rewards
            if reward.beneficiary_user_id == users["referrer"].id
        )
        referrer_subscription = session.get(
            Subscription, "active-referrer-subscription"
        )
        assert referrer_reward.status == "applied"
        assert (
            referrer_subscription.current_period_end.replace(tzinfo=UTC)
            == referrer_end + timedelta(days=7)
        )

