from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from finadvisor_api.advisor_report import (
    render_advisor_report_markdown,
    render_advisor_report_pdf,
)
from finadvisor_api.schemas import (
    AdvisorRecommendation,
    AdvisorReport,
    AdvisorSource,
)


@pytest.fixture
def advisor_report() -> AdvisorReport:
    return AdvisorReport(
        summary="The supplied financial data is consistent.",
        findings=["Cash flow is positive.", "No external market claim was supplied."],
        recommendations=[
            AdvisorRecommendation(
                title="Track monthly cash",
                why="The data should be reviewed regularly.",
                priority="high",
                expected_impact="Earlier detection of shortfalls",
                effort="low",
                concrete_steps=["Export monthly sales", "Compare actual and planned cash"],
                metric_to_track="Cash runway",
            )
        ],
        assumptions=["Revenue is monthly"],
        sources=[
            AdvisorSource(
                url="https://example.com/source",
                title="Example source",
                retrieved_at=datetime(2026, 12, 5, tzinfo=UTC),
            )
        ],
        confidence=0.82,
        disclaimers=["This output is not financial or legal advice."],
    )


@pytest.mark.parametrize(
    ("locale", "heading"),
    [
        ("uz", "Xulosa"),
        ("ru", "Резюме"),
        ("en", "Summary"),
    ],
)
def test_advisor_schema_and_markdown_locales(
    advisor_report: AdvisorReport,
    locale: str,
    heading: str,
) -> None:
    markdown = render_advisor_report_markdown(advisor_report, locale)
    assert heading in markdown
    assert "Track monthly cash" in markdown
    assert "Cash runway" in markdown
    assert "https://example.com/source" in markdown


def test_advisor_pdf_is_generated_for_all_locales(advisor_report: AdvisorReport) -> None:
    for locale in ("uz", "ru", "en"):
        pdf = render_advisor_report_pdf(advisor_report, locale)
        assert pdf.startswith(b"%PDF")
        assert len(pdf) > 500


def test_advisor_report_rejects_missing_required_fields() -> None:
    with pytest.raises(ValidationError):
        AdvisorReport.model_validate({"summary": "Missing the remaining fields"})
