import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException

from finadvisor_api import market_brief, plans
from finadvisor_api.pii_scrubbing import scrub_pii_text
from finadvisor_api.plan_schemas import SectorPlanGenerateRequest
from finadvisor_api.research import ResearchSource
from finadvisor_api.safety import contains_guarantee_language


def _sector_payload(
    sector_id: str,
    revenue_model_type: str,
    revenue: dict[str, str],
    cost_category: str = "rent",
) -> SectorPlanGenerateRequest:
    return SectorPlanGenerateRequest(
        locale="en",
        business_name="Test business",
        location="Tashkent",
        sector_id=sector_id,
        inputs={
            "stage": "operating",
            "description": "A locally operated business.",
            "revenue_model_type": revenue_model_type,
            "revenue": revenue,
            "staff": [
                {
                    "role": "owner",
                    "employee_count": "1",
                    "monthly_salary": "1000",
                }
            ],
            "costs": [{"category": cost_category, "monthly_amount": "500"}],
            "custom_cost_lines": [],
        },
    )


GOLDEN_SECTOR_SCENARIOS = [
    (
        _sector_payload(
            "restaurant_cafe",
            "capacity_utilization",
            {
                "capacity_units": "10",
                "turns_or_occupancy_per_day": "1",
                "operating_days_per_month": "20",
                "utilization_percent": "50",
                "average_ticket": "8000",
            },
        ),
        Decimal(800000),
    ),
    (
        _sector_payload(
            "retail_shop",
            "unit_sales",
            {"units_per_month": "2", "price_per_unit": "10000"},
        ),
        Decimal(20000),
    ),
    (
        _sector_payload(
            "beauty_salon",
            "hourly_service",
            {
                "staff_hours_per_month": "10",
                "rate_per_hour": "10000",
                "utilization_percent": "50",
            },
        ),
        Decimal(50000),
    ),
    (
        _sector_payload(
            "fitness_studio",
            "recurring",
            {
                "starting_subscribers": "20",
                "average_revenue_per_user": "50000",
                "monthly_churn_percent": "5",
            },
        ),
        Decimal(1000000),
    ),
    (
        _sector_payload(
            "it_services",
            "project_based",
            {
                "project_opportunities_per_month": "4",
                "average_project_value": "250000",
                "conversion_percent": "25",
            },
            "software",
        ),
        Decimal(250000),
    ),
]


@pytest.mark.parametrize(
    ("payload", "expected_revenue"),
    GOLDEN_SECTOR_SCENARIOS,
    ids=("restaurant", "retail", "beauty", "fitness", "it-services"),
)
@pytest.mark.anyio
async def test_sector_plan_numbers_match_engine_golden_scenarios(
    monkeypatch: pytest.MonkeyPatch,
    payload: SectorPlanGenerateRequest,
    expected_revenue: Decimal,
) -> None:
    async def fake_generate(prompt: str, context: dict[str, object]) -> str:
        prepared = context["prepared_finance_engine_results"]
        assert isinstance(prepared, dict)
        return json.dumps(
            {
                "summary": (
                    "Prepared monthly revenue: "
                    f"{prepared['monthly_revenue']} UZS."
                ),
                "sections": [
                    {
                        "title": "Operations",
                        "content": "Use the supplied sector inputs.",
                    }
                ],
                "clarifying_questions": [],
                "stated_assumptions": ["No other operating details were supplied."],
            }
        )

    monkeypatch.setattr(plans, "generate", fake_generate)

    generated = await plans._generate_sector_plan(payload)

    assert Decimal(generated.calculations.monthly_revenue) == expected_revenue
    assert str(expected_revenue) in generated.summary


def test_market_claims_are_sourced_or_explicit_assumptions() -> None:
    source_url = "https://example.com/market-survey"
    source = ResearchSource(
        url=source_url,
        title="Market survey",
        content="A survey reported typical spending of 25000 UZS.",
        retrieved_at=datetime(2026, 12, 10, tzinfo=UTC),
    )
    raw_response = json.dumps(
        {
            "market_overview": [
                {
                    "text": "A survey reported typical spending of 25000 UZS.",
                    "source_urls": [source_url],
                },
                {
                    "text": "Demand may respond to weekday traffic.",
                    "source_urls": [],
                },
            ]
        }
    )

    result = market_brief._parse_market_brief(
        raw_response,
        [source],
        research_available=True,
        user_inputs=[],
    )

    assert result.market_overview[0].sources[0].url == source_url
    assert result.market_overview[0].is_assumption is False
    assert result.market_overview[1].sources == []
    assert result.market_overview[1].is_assumption is True


def test_sector_plan_rejects_guaranteed_results_wording() -> None:
    payload = GOLDEN_SECTOR_SCENARIOS[0][0]
    calculations, _ = plans._sector_plan_context(payload)
    raw_response = json.dumps(
        {
            "summary": "This plan guarantees success.",
            "sections": [{"title": "Operations", "content": "Use supplied inputs."}],
            "clarifying_questions": [],
            "stated_assumptions": ["No other operating details were supplied."],
        }
    )

    with pytest.raises(HTTPException) as error:
        plans._sector_plan_response(raw_response, calculations, payload)

    assert error.value.detail == "plans.ai_invalid_response"


def test_guarantee_detector_checks_nested_advisor_prose() -> None:
    assert contains_guarantee_language(
        {"actions": [{"effect": "This will definitely increase sales."}]}
    )
    assert not contains_guarantee_language(
        {"actions": [{"effect": "This is a hypothesis to test with customers."}]}
    )


def test_pii_scrubber_removes_identifiers_from_provider_text() -> None:
    sanitized, redacted_types = scrub_pii_text(
        "Contact Alice Example at alice@example.com or +998 90 123 45 67."
    )

    assert "Alice Example" not in sanitized
    assert "alice@example.com" not in sanitized
    assert "+998 90 123 45 67" not in sanitized
    assert set(redacted_types) == {"email", "name", "phone"}


def test_market_brief_rejects_guaranteed_results_wording() -> None:
    with pytest.raises(HTTPException) as error:
        market_brief._parse_market_brief(
            json.dumps(
                {
                    "opportunities": [
                        {
                            "text": "This strategy guarantees growth.",
                            "source_urls": [],
                        }
                    ]
                }
            ),
            [],
            research_available=False,
            user_inputs=[],
        )

    assert error.value.detail == "market_brief.invalid_ai_response"
