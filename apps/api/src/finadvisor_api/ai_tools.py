import csv
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from io import StringIO
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from finadvisor_api.accounting import get_report
from finadvisor_api.ai_client import (
    AIClientError,
    AIToolCall,
    AIToolDefinition,
    generate,
    get_ai_provider_status,
)
from finadvisor_api.ai_metering import capture_user_ai_usage, reserve_ai_request
from finadvisor_api.analysis import MAX_ANALYSIS_TEXT_CHARS
from finadvisor_api.calculations import calculate
from finadvisor_api.competitors import (
    CompetitorSuggestionRequest,
    suggest_competitors,
)
from finadvisor_api.feedback_advice import (
    FEEDBACK_ADVICE_PROMPT,
    _parse_advice,
    _rank_actions,
)
from finadvisor_api.feedback_analysis import analyze_feedback_items
from finadvisor_api.feedback_import import scrub_feedback_text
from finadvisor_api.models import (
    Business,
    FeedbackImport,
    FeedbackItem,
    SavedBusinessPlan,
    User,
)
from finadvisor_api.plan_limits import reserve_lifetime_quota
from finadvisor_api.plan_schemas import SectorPlanGenerateRequest
from finadvisor_api.plans import generate_sector_plan
from finadvisor_api.readiness import calculate_bank_readiness
from finadvisor_api.research import (
    ResearchProviderError,
    enforce_research_rate_limit,
    get_research_provider,
)

logger = logging.getLogger("finadvisor.ai_tools")
MAX_TOOL_CALLS_PER_TURN = 5

CalculatorType = Literal[
    "annuity",
    "differential",
    "capex",
    "payroll",
    "startup-cost",
    "loan-affordability",
    "revenue-projection",
    "tax-comparison",
    "break-even",
    "payback",
    "dscr",
    "reverse-revenue",
    "health-check",
    "pricing-margin",
]


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CalculateArguments(ToolArguments):
    calculation_type: CalculatorType
    inputs: dict[str, object]


class ForecastArguments(ToolArguments):
    pass


class GeneratePlanArguments(ToolArguments):
    inputs: dict[str, object] = Field(default_factory=dict)
    clarification_answers: list[str] = Field(default_factory=list, max_length=5)


class AnalyzePlanArguments(ToolArguments):
    document_text: str = Field(min_length=1, max_length=MAX_ANALYSIS_TEXT_CHARS)


class EmptyArguments(ToolArguments):
    pass


class FeedbackArguments(ToolArguments):
    feedback: list[str] = Field(min_length=1, max_length=25)


class AccountingArguments(ToolArguments):
    period: Literal["day", "week", "month", "year"] = "month"


class ToolContext:
    def __init__(
        self,
        *,
        db: Session,
        user: User,
        business: Business,
        locale: Literal["uz", "ru", "en"],
        confirmed_tool_names: frozenset[str] = frozenset(),
    ) -> None:
        self.db = db
        self.user = user
        self.business = business
        self.locale = locale
        self.confirmed_tool_names = confirmed_tool_names


@dataclass(frozen=True)
class ToolResult:
    name: str
    content: dict[str, object]
    confirmation_required: bool = False


ToolHandler = Callable[..., Awaitable[dict[str, object]]]


@dataclass(frozen=True)
class ToolSpec:
    definition: AIToolDefinition
    arguments_model: type[ToolArguments]
    handler: ToolHandler
    requires_confirmation: bool = False


async def _calculate(
    arguments: CalculateArguments, context: ToolContext
) -> dict[str, object]:
    result = calculate(
        arguments.calculation_type,
        arguments.inputs,
        context.user,
    )
    return {
        "business_id": context.business.id,
        "result": result.model_dump(mode="json"),
    }


async def _forecast(
    _arguments: ForecastArguments, context: ToolContext
) -> dict[str, object]:
    from finadvisor_api.calculations import cashflow_forecast

    return cashflow_forecast(
        {"business_id": context.business.id},
        context.user,
        context.db,
    )


async def _generate_plan(
    arguments: GeneratePlanArguments, context: ToolContext
) -> dict[str, object]:
    if not context.business.location.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="ai_tools.business_location_required",
        )
    payload = SectorPlanGenerateRequest(
        locale=context.locale,
        business_id=context.business.id,
        business_name=context.business.name,
        location=context.business.location,
        sector_id=context.business.sector_id,
        inputs=arguments.inputs,
        clarification_answers=arguments.clarification_answers,
    )
    result = await generate_sector_plan(payload, context.user, context.db)
    now = datetime.now(UTC)
    result_payload = result.model_dump(mode="json")
    reserve_lifetime_quota(context.db, context.user, "saved_plans")
    snapshot = {
        "version": 1,
        "created_at": now.isoformat(),
        "summary": result.summary,
        "sections": [section.model_dump(mode="json") for section in result.sections],
        "markdown": result.markdown,
    }
    saved = SavedBusinessPlan(
        id=f"plan-{uuid4().hex}",
        owner_id=context.user.id,
        business_id=context.business.id,
        business_name=context.business.name,
        location=context.business.location,
        sector_id=context.business.sector_id,
        inputs=arguments.inputs,
        request_payload=payload.model_dump(mode="json"),
        generated_plan={
            **result_payload,
            "version": 1,
            "versions": [snapshot],
        },
    )
    context.db.add(saved)
    try:
        context.db.commit()
    except SQLAlchemyError as error:
        context.db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="plans.save_failed",
        ) from error
    return {
        "business_id": context.business.id,
        "plan_id": saved.id,
        "result": result.model_dump(mode="json"),
    }


async def _analyze_plan(
    arguments: AnalyzePlanArguments, context: ToolContext
) -> dict[str, object]:
    cleaned_text, _ = scrub_feedback_text(arguments.document_text)
    result = calculate_bank_readiness(
        cleaned_text,
        sector_id=context.business.sector_id,
    )
    return {
        "business_id": context.business.id,
        "score": result.score,
        "criteria": [
            {
                "key": item.key,
                "score": item.score,
                "max_score": item.max_score,
                "present": item.present,
            }
            for item in result.criteria
        ],
        "present_criteria": list(result.present_criteria),
        "missing_criteria": list(result.missing_criteria),
        "word_count": len(cleaned_text.split()),
        "formula": result.formula,
    }


async def _market_research(
    _arguments: EmptyArguments, context: ToolContext
) -> dict[str, object]:
    if "market_research" not in context.confirmed_tool_names:
        return {
            "confirmation_required": True,
            "action": "market_research",
            "business_name": context.business.name,
            "location": context.business.location,
        }
    provider = get_research_provider()
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="research.not_configured",
        )
    enforce_research_rate_limit(context.user)
    query = (
        f"{context.business.sector_id} {context.business.location} "
        "market demand customer segments"
    )
    try:
        sources = await provider.search(query, 8)
    except ResearchProviderError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="research.provider_failed",
        ) from error
    return {
        "business_id": context.business.id,
        "sources": [
            source.model_dump(mode="json") for source in sources
        ],
    }


async def _competitor_suggestions(
    _arguments: EmptyArguments, context: ToolContext
) -> dict[str, object]:
    if "suggest_competitors" not in context.confirmed_tool_names:
        return {
            "confirmation_required": True,
            "action": "suggest_competitors",
            "business_name": context.business.name,
            "location": context.business.location,
        }
    provider = get_research_provider()
    result = await suggest_competitors(
        CompetitorSuggestionRequest(
            sector=context.business.sector_id,
            location=context.business.location,
        ),
        context.user,
        provider,
    )
    return {
        "business_id": context.business.id,
        "items": [item.model_dump(mode="json") for item in result.items],
    }


async def _feedback_advice(
    arguments: FeedbackArguments, context: ToolContext
) -> dict[str, object]:
    cleaned = [scrub_feedback_text(item).text for item in arguments.feedback]
    if any(not item.strip() for item in cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="feedback_analysis.no_items",
        )
    import_id = str(uuid4())
    feedback_import = FeedbackImport(
        id=import_id,
        owner_id=context.user.id,
        source_format="text",
        original_content="\n".join(cleaned),
    )
    items = [
        FeedbackItem(
            id=str(uuid4()),
            import_id=import_id,
            owner_id=context.user.id,
            sanitized_text=item,
            redacted_types=[],
        )
        for item in cleaned
    ]
    analysis = await analyze_feedback_items(
        feedback_import,
        items,
        context.user,
        context.db,
        context.locale,
    )
    usage_date = reserve_ai_request(context.db, context.user)
    try:
        with capture_user_ai_usage(
            context.db,
            context.user,
            usage_date,
            get_ai_provider_status().model,
        ):
            raw_response = await generate(
                FEEDBACK_ADVICE_PROMPT,
                {
                    "locale": context.locale,
                    "feedback_analysis": analysis.model_dump(mode="json"),
                    "competitor_gaps": [],
                },
            )
    except AIClientError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="feedback_advice.ai_unavailable",
        ) from error
    draft = _parse_advice(raw_response)
    actions = _rank_actions(draft.actions, analysis, set())
    return {
        "business_id": context.business.id,
        "analysis": analysis.model_dump(mode="json"),
        "actions": [item.model_dump(mode="json") for item in actions],
    }


async def _accounting_summary(
    arguments: AccountingArguments, context: ToolContext
) -> dict[str, object]:
    report = get_report(
        arguments.period,
        context.user,
        context.db,
        business_id=context.business.id,
    )
    return {"business_id": context.business.id, "report": report}


async def _export_accounting_summary(
    arguments: AccountingArguments, context: ToolContext
) -> dict[str, object]:
    report = get_report(
        arguments.period,
        context.user,
        context.db,
        business_id=context.business.id,
    )
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["metric", "value", "currency"])
    for key in ("revenue", "expenses", "profit", "taxes"):
        writer.writerow([key, report[key], report["currency"]])
    for key, value in report["stock"].items():
        writer.writerow([f"stock_{key}", value, "units"])
    return {
        "business_id": context.business.id,
        "filename": f"accounting-{arguments.period}.csv",
        "content_type": "text/csv",
        "content": output.getvalue(),
    }


def _object_schema(
    properties: dict[str, object], required: list[str] | None = None
) -> dict[str, object]:
    schema: dict[str, object] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


TOOL_SPECS: dict[str, ToolSpec] = {
    "finance_calculate": ToolSpec(
        AIToolDefinition(
            name="finance_calculate",
            description=(
                "Run a validated finance-engine calculator. All monetary values "
                "must be supplied as decimal strings in inputs."
            ),
            parameters=_object_schema(
                {
                    "calculation_type": {
                        "type": "string",
                        "enum": list(CalculatorType.__args__),
                    },
                    "inputs": {"type": "object"},
                },
                ["calculation_type", "inputs"],
            ),
        ),
        CalculateArguments,
        _calculate,
    ),
    "cashflow_forecast": ToolSpec(
        AIToolDefinition(
            name="cashflow_forecast",
            description=(
                "Calculate a cash-flow forecast from the selected business's "
                "saved plan and accounting records."
            ),
            parameters=_object_schema({}),
        ),
        ForecastArguments,
        _forecast,
    ),
    "generate_business_plan": ToolSpec(
        AIToolDefinition(
            name="generate_business_plan",
            description=(
                "Generate a sector-specific draft plan for the selected business "
                "using only the supplied assumptions."
            ),
            parameters=_object_schema(
                {
                    "inputs": {"type": "object"},
                    "clarification_answers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "maxItems": 5,
                    },
                }
            ),
        ),
        GeneratePlanArguments,
        _generate_plan,
    ),
    "analyze_business_plan": ToolSpec(
        AIToolDefinition(
            name="analyze_business_plan",
            description=(
                "Assess supplied plan text against the bank-readiness checklist "
                "for the selected business sector."
            ),
            parameters=_object_schema(
                {
                    "document_text": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": MAX_ANALYSIS_TEXT_CHARS,
                    }
                },
                ["document_text"],
            ),
        ),
        AnalyzePlanArguments,
        _analyze_plan,
    ),
    "market_research": ToolSpec(
        AIToolDefinition(
            name="market_research",
            description=(
                "Search public sources for market information about the selected "
                "business. Requires explicit user confirmation."
            ),
            parameters=_object_schema({}),
        ),
        EmptyArguments,
        _market_research,
        requires_confirmation=True,
    ),
    "suggest_competitors": ToolSpec(
        AIToolDefinition(
            name="suggest_competitors",
            description=(
                "Search for public competitor information for the selected "
                "business. Requires explicit user confirmation."
            ),
            parameters=_object_schema({}),
        ),
        EmptyArguments,
        _competitor_suggestions,
        requires_confirmation=True,
    ),
    "feedback_advice": ToolSpec(
        AIToolDefinition(
            name="feedback_advice",
            description=(
                "Analyze customer feedback supplied by the user and create "
                "practical improvement suggestions for the selected business."
            ),
            parameters=_object_schema(
                {
                    "feedback": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1, "maxLength": 5000},
                        "minItems": 1,
                        "maxItems": 25,
                    }
                },
                ["feedback"],
            ),
        ),
        FeedbackArguments,
        _feedback_advice,
    ),
    "accounting_summary": ToolSpec(
        AIToolDefinition(
            name="accounting_summary",
            description=(
                "Read accounting totals and stock movement for the selected "
                "business and requested period."
            ),
            parameters=_object_schema(
                {
                    "period": {
                        "type": "string",
                        "enum": ["day", "week", "month", "year"],
                    }
                }
            ),
        ),
        AccountingArguments,
        _accounting_summary,
    ),
    "export_accounting_summary": ToolSpec(
        AIToolDefinition(
            name="export_accounting_summary",
            description=(
                "Prepare a CSV export of the selected business's accounting "
                "summary. This does not save or send a file."
            ),
            parameters=_object_schema(
                {
                    "period": {
                        "type": "string",
                        "enum": ["day", "week", "month", "year"],
                    }
                }
            ),
        ),
        AccountingArguments,
        _export_accounting_summary,
    ),
}


def get_ai_tool_definitions() -> list[AIToolDefinition]:
    return [spec.definition for spec in TOOL_SPECS.values()]


def _log_tool_call(
    context: ToolContext, name: str, outcome: str, error_code: str | None = None
) -> None:
    logger.info(
        "ai_tool_call",
        extra={
            "tool_name": name,
            "user_id": context.user.id,
            "business_id": context.business.id,
            "outcome": outcome,
            "error_code": error_code,
        },
    )


async def execute_tool_call(
    call: AIToolCall,
    context: ToolContext,
) -> ToolResult:
    spec = TOOL_SPECS.get(call.name)
    if spec is None:
        _log_tool_call(context, call.name, "error", "unknown_tool")
        return ToolResult(
            call.name,
            {"ok": False, "error_code": "ai_tools.unknown_tool"},
        )

    try:
        arguments = spec.arguments_model.model_validate(call.arguments)
    except ValidationError:
        _log_tool_call(context, call.name, "error", "invalid_arguments")
        return ToolResult(
            call.name,
            {"ok": False, "error_code": "ai_tools.invalid_arguments"},
        )

    if (
        spec.requires_confirmation
        and call.name not in context.confirmed_tool_names
    ):
        _log_tool_call(context, call.name, "confirmation_required")
        return ToolResult(
            call.name,
            {
                "ok": False,
                "confirmation_required": True,
                "error_code": "ai_tools.confirmation_required",
                "tool_name": call.name,
            },
            confirmation_required=True,
        )

    try:
        result = await spec.handler(arguments, context)
    except HTTPException as error:
        error_code = (
            error.detail.get("code", "ai_tools.operation_failed")
            if isinstance(error.detail, dict)
            else str(error.detail)
        )
        _log_tool_call(context, call.name, "error", str(error_code))
        return ToolResult(
            call.name,
            {"ok": False, "error_code": str(error_code)},
        )
    except (AIClientError, ValueError) as error:
        error_code = (
            "ai_tools.ai_unavailable"
            if isinstance(error, AIClientError)
            else "ai_tools.invalid_arguments"
        )
        _log_tool_call(context, call.name, "error", error_code)
        return ToolResult(
            call.name,
            {"ok": False, "error_code": error_code},
        )

    if (
        spec.requires_confirmation
        and isinstance(result, dict)
        and result.get("confirmation_required") is True
    ):
        _log_tool_call(context, call.name, "confirmation_required")
        return ToolResult(
            call.name,
            {"ok": False, **result},
            confirmation_required=True,
        )
    _log_tool_call(context, call.name, "success")
    return ToolResult(call.name, {"ok": True, **result})
