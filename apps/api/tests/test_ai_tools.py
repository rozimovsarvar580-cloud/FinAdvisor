import logging

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from finadvisor_api import ai_tools, calculations
from finadvisor_api.ai_client import AIToolCall
from finadvisor_api.ai_tools import ToolContext, execute_tool_call
from finadvisor_api.database import Base
from finadvisor_api.models import Business, SavedBusinessPlan, User


@pytest.fixture
def tool_context():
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
    with session_factory() as db:
        user = User(
            id="ai-tool-owner",
            email="ai-tool-owner@example.com",
            name="Tool Owner",
            role="tadbirkor",
            subscription_plan="pro",
        )
        business = Business(
            id="ai-tool-business",
            owner_id=user.id,
            name="Tool Bakery",
            sector_id="retail_shop",
            location="Tashkent",
            currency="UZS",
        )
        db.add_all([user, business])
        db.commit()
        yield ToolContext(
            db=db,
            user=user,
            business=business,
            locale="en",
        )
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.mark.anyio
async def test_market_research_requires_confirmation_without_running_provider(
    tool_context: ToolContext,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_provider_call():
        raise AssertionError("Research must not run before user confirmation")

    monkeypatch.setattr(ai_tools, "get_research_provider", unexpected_provider_call)
    result = await execute_tool_call(
        AIToolCall("call-1", "market_research", {}),
        tool_context,
    )

    assert result.confirmation_required is True
    assert result.content["error_code"] == "ai_tools.confirmation_required"
    assert result.content["tool_name"] == "market_research"


@pytest.mark.anyio
async def test_tool_arguments_are_validated_and_not_logged(
    tool_context: ToolContext,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="finadvisor.ai_tools")
    result = await execute_tool_call(
        AIToolCall(
            "call-2",
            "finance_calculate",
            {
                "calculation_type": "not-a-calculator",
                "inputs": {"private_value": "do-not-log-this"},
            },
        ),
        tool_context,
    )

    assert result.content == {
        "ok": False,
        "error_code": "ai_tools.invalid_arguments",
    }
    assert "do-not-log-this" not in caplog.text


@pytest.mark.anyio
async def test_unknown_tool_returns_explicit_error(tool_context: ToolContext) -> None:
    result = await execute_tool_call(
        AIToolCall("call-3", "unknown_tool", {}),
        tool_context,
    )

    assert result.content == {
        "ok": False,
        "error_code": "ai_tools.unknown_tool",
    }


@pytest.mark.anyio
async def test_cashflow_tool_is_scoped_to_selected_business(
    tool_context: ToolContext,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_cashflow_forecast(payload, user, db):
        captured.update(payload)
        assert user.id == tool_context.user.id
        assert db is tool_context.db
        return {"calculation_type": "cashflow-forecast"}

    monkeypatch.setattr(calculations, "cashflow_forecast", fake_cashflow_forecast)
    result = await execute_tool_call(
        AIToolCall("call-4", "cashflow_forecast", {}),
        tool_context,
    )

    assert captured == {"business_id": tool_context.business.id}
    assert result.content == {
        "ok": True,
        "calculation_type": "cashflow-forecast",
    }


@pytest.mark.anyio
async def test_generated_plan_is_saved_for_the_selected_business(
    tool_context: ToolContext,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeSection:
        def model_dump(self, mode: str) -> dict[str, str]:
            return {"title": "Offer", "content": "Describe the offer."}

    class FakePlan:
        def __init__(self) -> None:
            self.summary = "A practical plan"
            self.sections = [FakeSection()]
            self.markdown = "# A practical plan"

        def model_dump(self, mode: str) -> dict[str, object]:
            return {
                "summary": self.summary,
                "sections": [section.model_dump(mode=mode) for section in self.sections],
                "markdown": self.markdown,
                "calculations": {},
            }

    async def fake_generate_sector_plan(payload, user, db):
        assert payload.business_id == tool_context.business.id
        assert user.id == tool_context.user.id
        assert db is tool_context.db
        return FakePlan()

    monkeypatch.setattr(ai_tools, "generate_sector_plan", fake_generate_sector_plan)
    result = await execute_tool_call(
        AIToolCall(
            "call-5",
            "generate_business_plan",
            {"inputs": {"monthly_revenue": "1500000"}},
        ),
        tool_context,
    )

    saved = tool_context.db.scalar(
        select(SavedBusinessPlan).where(
            SavedBusinessPlan.id == result.content["plan_id"]
        )
    )
    assert result.content["ok"] is True
    assert saved is not None
    assert saved.owner_id == tool_context.user.id
    assert saved.business_id == tool_context.business.id
    assert saved.generated_plan["version"] == 1
