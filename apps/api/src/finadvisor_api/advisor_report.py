from html import escape
from importlib import resources
from io import BytesIO
from typing import Literal

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from finadvisor_api.schemas import AdvisorFinding, AdvisorReport

Locale = Literal["uz", "ru", "en"]

LABELS: dict[Locale, dict[str, str]] = {
    "uz": {
        "title": "Maslahatchi hisobot",
        "summary": "Xulosa",
        "findings": "Topilmalar",
        "recommendations": "Tavsiyalar",
        "why": "Nega",
        "priority": "Muhimlik",
        "impact": "Kutiladigan ta'sir",
        "effort": "Harakat hajmi",
        "steps": "Aniq qadamlar",
        "metric": "Kuzatiladigan ko'rsatkich",
        "assumptions": "Farazlar",
        "sources": "Manbalar",
        "confidence": "Ishonchlilik",
        "disclaimers": "Ogohlantirishlar",
    },
    "ru": {
        "title": "Отчет консультанта",
        "summary": "Резюме",
        "findings": "Выводы",
        "recommendations": "Рекомендации",
        "why": "Почему",
        "priority": "Приоритет",
        "impact": "Ожидаемый эффект",
        "effort": "Уровень усилий",
        "steps": "Конкретные шаги",
        "metric": "Показатель для отслеживания",
        "assumptions": "Допущения",
        "sources": "Источники",
        "confidence": "Уверенность",
        "disclaimers": "Оговорки",
    },
    "en": {
        "title": "Advisor report",
        "summary": "Summary",
        "findings": "Findings",
        "recommendations": "Recommendations",
        "why": "Why",
        "priority": "Priority",
        "impact": "Expected impact",
        "effort": "Effort",
        "steps": "Concrete steps",
        "metric": "Metric to track",
        "assumptions": "Assumptions",
        "sources": "Sources",
        "confidence": "Confidence",
        "disclaimers": "Disclaimers",
    },
}


def _locale(value: Locale | str) -> Locale:
    return value if value in {"uz", "ru", "en"} else "uz"


def render_advisor_report_markdown(report: AdvisorReport, locale: Locale | str = "uz") -> str:
    selected = _locale(locale)
    labels = LABELS[selected]
    lines = [f"# {labels['title']}", "", f"## {labels['summary']}", "", report.summary]

    if report.findings:
        lines.extend(["", f"## {labels['findings']}", ""])
        for finding in report.findings:
            if isinstance(finding, AdvisorFinding):
                lines.append(f"- **{finding.title}:** {finding.detail}")
            else:
                lines.append(f"- {finding}")

    if report.recommendations:
        lines.extend(["", f"## {labels['recommendations']}", ""])
        for recommendation in report.recommendations:
            lines.extend(
                [
                    f"### {recommendation.title}",
                    "",
                    f"- **{labels['why']}:** {recommendation.why}",
                    f"- **{labels['priority']}:** {recommendation.priority}",
                    f"- **{labels['impact']}:** {recommendation.expected_impact}",
                    f"- **{labels['effort']}:** {recommendation.effort}",
                    f"- **{labels['metric']}:** {recommendation.metric_to_track}",
                ]
            )
            if recommendation.concrete_steps:
                lines.extend(["", f"**{labels['steps']}:**"])
                lines.extend(f"- {step}" for step in recommendation.concrete_steps)

    if report.assumptions:
        lines.extend(["", f"## {labels['assumptions']}", ""])
        lines.extend(f"- {assumption}" for assumption in report.assumptions)

    if report.sources:
        lines.extend(["", f"## {labels['sources']}", ""])
        for source in report.sources:
            retrieved = source.retrieved_at.isoformat()
            lines.append(f"- [{source.title}]({source.url}) ({retrieved})")

    confidence = (
        f"{report.confidence:.2f}"
        if isinstance(report.confidence, float)
        else str(report.confidence)
    )
    lines.extend(["", f"## {labels['confidence']}", "", confidence])

    if report.disclaimers:
        lines.extend(["", f"## {labels['disclaimers']}", ""])
        lines.extend(f"- {disclaimer}" for disclaimer in report.disclaimers)
    return "\n".join(lines) + "\n"


def render_advisor_report_pdf(report: AdvisorReport, locale: Locale | str = "uz") -> bytes:
    labels = LABELS[_locale(locale)]
    font_path = resources.files("finadvisor_api").joinpath("fonts", "NotoSans.ttf")
    pdfmetrics.registerFont(TTFont("FinAdvisorReport", str(font_path)))
    pdfmetrics.registerFont(TTFont("FinAdvisorReport-Bold", str(font_path)))

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "AdvisorTitle",
            parent=styles["Title"],
            fontName="FinAdvisorReport-Bold",
            alignment=TA_CENTER,
            textColor=colors.HexColor("#183B56"),
            leading=26,
            spaceAfter=14,
        )
    )
    styles.add(
        ParagraphStyle(
            "AdvisorHeading",
            parent=styles["Heading2"],
            fontName="FinAdvisorReport-Bold",
            textColor=colors.HexColor("#183B56"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            "AdvisorBody",
            parent=styles["BodyText"],
            fontName="FinAdvisorReport",
            leading=15,
            spaceAfter=7,
        )
    )

    story = [Paragraph(escape(labels["title"]), styles["AdvisorTitle"])]

    def section(title: str, body: list[str]) -> None:
        story.append(Paragraph(escape(title), styles["AdvisorHeading"]))
        for item in body:
            story.append(Paragraph(escape(item), styles["AdvisorBody"]))

    section(labels["summary"], [report.summary])
    if report.findings:
        items = [
            finding.title + ": " + finding.detail
            if isinstance(finding, AdvisorFinding)
            else finding
            for finding in report.findings
        ]
        section(labels["findings"], [f"• {item}" for item in items])
    if report.recommendations:
        items: list[str] = []
        for recommendation in report.recommendations:
            items.append(recommendation.title)
            items.append(f"{labels['why']}: {recommendation.why}")
            items.append(
                f"{labels['priority']}: {recommendation.priority}; "
                f"{labels['impact']}: {recommendation.expected_impact}; "
                f"{labels['effort']}: {recommendation.effort}"
            )
            items.extend(f"• {step}" for step in recommendation.concrete_steps)
            items.append(f"{labels['metric']}: {recommendation.metric_to_track}")
            items.append("")
        section(labels["recommendations"], items)
    if report.assumptions:
        section(labels["assumptions"], [f"• {item}" for item in report.assumptions])
    if report.sources:
        section(
            labels["sources"],
            [
                f"{source.title}: {source.url} ({source.retrieved_at.isoformat()})"
                for source in report.sources
            ],
        )
    confidence = (
        f"{report.confidence:.2f}"
        if isinstance(report.confidence, float)
        else str(report.confidence)
    )
    section(labels["confidence"], [confidence])
    if report.disclaimers:
        section(labels["disclaimers"], [f"• {item}" for item in report.disclaimers])
    story.append(Spacer(1, 3 * mm))

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=labels["title"],
        author="FinAdvisor",
    )
    document.build(story)
    return output.getvalue()


render_markdown = render_advisor_report_markdown
render_pdf = render_advisor_report_pdf
