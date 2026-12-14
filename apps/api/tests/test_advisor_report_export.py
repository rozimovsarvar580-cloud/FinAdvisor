from datetime import UTC, datetime
from types import SimpleNamespace

from finadvisor_api.advisor import _renderable_report


def test_market_brief_export_includes_findings_sources_and_assumptions():
    report = SimpleNamespace(
        type="market_brief",
        output={
            "market_overview": [
                {
                    "text": "Nearby office workers are a potential customer group.",
                    "sources": [],
                    "is_assumption": True,
                }
            ],
            "opportunities": [
                {
                    "text": "Review lunch service with local customers.",
                    "sources": [],
                    "is_assumption": False,
                }
            ],
        },
        assumptions=["Nearby office workers are a potential customer group."],
        sources=[
            {
                "url": "https://example.test/market",
                "title": "Market evidence",
                "retrieved_at": datetime(2026, 12, 10, tzinfo=UTC),
            }
        ],
    )

    rendered = _renderable_report(report, "en")

    assert rendered.summary == "Market brief"
    assert rendered.findings == ["Review lunch service with local customers."]
    assert rendered.assumptions == [
        "Nearby office workers are a potential customer group."
    ]
    assert rendered.sources[0].url == "https://example.test/market"


def test_growth_plan_export_localizes_assumptions_and_keeps_actions():
    report = SimpleNamespace(
        type="growth_plan",
        output={
            "summary": "Review the proposed growth steps.",
            "actions": [
                {
                    "title": "Ask customers for feedback",
                    "action": "Discuss the proposed service with customers.",
                    "metric": "Customer comments reviewed",
                }
            ],
        },
        assumptions=[
            {"key": "growthPlan.aiPlanIsHypothesis"},
            {"key": "growthPlan.datesCalculatedFromStartDate"},
        ],
        sources=[],
    )

    rendered = _renderable_report(report, "uz")

    assert rendered.summary == "Review the proposed growth steps."
    assert rendered.findings == [
        "Ask customers for feedback",
        "Discuss the proposed service with customers.",
        "Customer comments reviewed",
    ]
    assert rendered.assumptions == [
        "Bu reja natija va’dasi emas, ko‘rib chiqish uchun taxminlar va harakatlardan iborat.",
        "Harakatlarning muddati siz kiritgan boshlanish sanasidan hisoblanadi.",
    ]
