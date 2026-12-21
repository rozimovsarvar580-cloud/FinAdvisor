import json

from finance_engine.sectors import load_sectors
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api.advisor_context import (
    build_advisor_context,
    strip_pii,
)
from finadvisor_api.database import Base
from finadvisor_api.models import (
    AccountingRecord,
    LedgerEntry,
    SavedBusinessPlan,
    User,
)


def _sector(sector_id: str = "restaurant_cafe"):
    return next(sector for sector in load_sectors() if sector.id == sector_id)


def test_context_contains_sector_plan_and_flags_missing_accounting() -> None:
    plan = {
        "id": "plan-1",
        "business_name": "Example Store",
        "location": "Tashkent",
        "sector_id": "retail_shop",
        "inputs": {"revenue": {"units_per_month": "100"}},
        "generated_plan": {"summary": "Monthly plan"},
    }
    context = build_advisor_context(
        plan,
        _sector("retail_shop"),
        plan["inputs"],
        locale="en",
    )

    assert context["locale"] == "en"
    assert context["sector"]["id"] == "retail_shop"
    assert context["plan"]["business_name"] == "Example Store"
    assert context["accounting"]["available"] is False
    assert "accounting_data" in context["missing_data"]


def test_context_strips_pii_from_keys_and_strings_and_limits_size() -> None:
    context = strip_pii(
        {
            "email": "owner@example.com",
            "phone": "+998901234567",
            "description": "Call owner@example.com or +998901234567",
        }
    )
    assert context["email"] == "[REDACTED]"
    assert context["phone"] == "[REDACTED]"
    assert "[REDACTED_EMAIL]" in context["description"]

    plan = {
        "sector_id": "restaurant_cafe",
        "inputs": {"description": "A" * 20_000, "email": "owner@example.com"},
    }
    result = build_advisor_context(
        plan,
        _sector(),
        plan["inputs"],
        max_chars=2_000,
    )
    assert len(json.dumps(result, ensure_ascii=False)) <= 16_000
    assert result["_size_limited"] is True


def test_context_queries_only_owner_accounting_and_plan() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    owner = User(
        id="owner",
        email="owner@example.com",
        name="Private Owner",
        role="tadbirkor",
    )
    other = User(
        id="other",
        email="other@example.com",
        name="Other Owner",
        role="tadbirkor",
    )
    with factory() as db:
        db.add_all([owner, other])
        db.add(
            SavedBusinessPlan(
                id="owned-plan",
                owner_id=owner.id,
                business_name="Owner Cafe",
                location="Tashkent",
                sector_id="restaurant_cafe",
                inputs={"capacity_units": 20},
                request_payload={},
                generated_plan={"summary": "Healthy"},
            )
        )
        db.add_all(
            [
                AccountingRecord(
                    id="owner-sale",
                    owner_id=owner.id,
                    resource="sales",
                    client_id="sale-1",
                    data={"amount": "100.00", "description": "Private owner@example.com"},
                ),
                AccountingRecord(
                    id="other-sale",
                    owner_id=other.id,
                    resource="sales",
                    client_id="sale-2",
                    data={"amount": "999.00"},
                ),
                LedgerEntry(
                    id="owner-ledger",
                    owner_id=owner.id,
                    entry_date=__import__("datetime").date(2026, 12, 5),
                    category="sales",
                    amount=100,
                    currency="UZS",
                ),
            ]
        )
        db.commit()

        context = build_advisor_context(
            db=db,
            user=owner,
            plan_id="owned-plan",
            locale="en",
        )

    assert context["plan"]["id"] == "owned-plan"
    assert context["accounting"]["record_count"] == 1
    assert context["accounting"]["sales"]["total"] == "100.00"
    assert "other-sale" not in json.dumps(context)
    assert "owner@example.com" not in json.dumps(context)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
