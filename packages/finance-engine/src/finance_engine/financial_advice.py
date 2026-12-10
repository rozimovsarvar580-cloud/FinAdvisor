from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from importlib.resources import files

import yaml

ZERO = Decimal(0)


@dataclass(frozen=True)
class FinancialManagementAdviceInput:
    health_check: dict[str, object] | None = None
    budget_vs_actual: dict[str, object] | None = None
    forecast: dict[str, object] | None = None
    pricing: dict[str, object] | None = None


@dataclass(frozen=True)
class FinancialAdviceAction:
    title: str
    why: str
    priority: str
    expected_impact: str
    effort: str
    concrete_steps: tuple[str, ...]
    metric_to_track: str


@dataclass(frozen=True)
class FinancialManagementAdviceResult:
    summary: str
    findings: tuple[tuple[str, str], ...]
    recommendations: tuple[FinancialAdviceAction, ...]
    assumptions: tuple[str, ...]
    tax_reminders: tuple[dict[str, str], ...]


def _decimal(value: object, default: Decimal = ZERO) -> Decimal:
    if value is None:
        return default
    try:
        parsed = value if isinstance(value, Decimal) else Decimal(str(value))
        return parsed if parsed.is_finite() else default
    except (InvalidOperation, TypeError, ValueError):
        return default


def load_tax_calendar() -> tuple[dict[str, str], ...]:
    package = files("finance_engine")
    with package.joinpath("tax_rules_2026.yaml").open("r", encoding="utf-8") as source:
        rules = yaml.safe_load(source)
    if not isinstance(rules, dict):
        return ()
    reminders = rules.get("tax_calendar")
    if not isinstance(reminders, list):
        return ()
    return tuple(
        {
            key: str(reminder[key])
            for key in (
                "key",
                "title",
                "due_rule",
                "source_url",
                "effective_date",
                "verified",
                "verified_by",
            )
            if key in reminder
        }
        for reminder in reminders
        if isinstance(reminder, dict)
    )


def calculate_financial_management_advice(
    data: FinancialManagementAdviceInput | dict[str, object],
) -> FinancialManagementAdviceResult:
    if isinstance(data, dict):
        data = FinancialManagementAdviceInput(
            health_check=data.get("health_check") if isinstance(data.get("health_check"), dict) else None,
            budget_vs_actual=(
                data.get("budget_vs_actual")
                if isinstance(data.get("budget_vs_actual"), dict)
                else None
            ),
            forecast=data.get("forecast") if isinstance(data.get("forecast"), dict) else None,
            pricing=data.get("pricing") if isinstance(data.get("pricing"), dict) else None,
        )
    if not isinstance(data, FinancialManagementAdviceInput):
        raise TypeError("data must be a FinancialManagementAdviceInput or mapping")

    findings: list[tuple[str, str]] = []
    actions: list[FinancialAdviceAction] = []

    health = data.health_check or {}
    runway = _decimal(health.get("liquidity_runway_months"))
    margin = _decimal(health.get("gross_margin_percent"))
    dscr = _decimal(health.get("dscr"))
    payroll = _decimal(health.get("payroll_ratio_percent"))
    rent = _decimal(health.get("rent_ratio_percent"))
    overall_score = _decimal(health.get("overall_score"))

    if health:
        findings.append(
            ("Financial health", f"The calculated health score is {overall_score}.")
        )
        if runway < Decimal(3):
            actions.append(
                FinancialAdviceAction(
                    title="Build a 3-month cash reserve",
                    why=f"Cash runway is {runway} months, below the 3-month target.",
                    priority="urgent",
                    expected_impact="Reduces short-term insolvency risk.",
                    effort="medium",
                    concrete_steps=(
                        "Transfer a fixed share of positive weekly net cash flow to a separate reserve.",
                        "Keep the reserve separate until it covers at least 3 months of operating burn.",
                    ),
                    metric_to_track=f"Cash runway; target 3.0 months (current {runway}).",
                )
            )
        if margin < Decimal(25):
            actions.append(
                FinancialAdviceAction(
                    title="Renegotiate costs or adjust prices",
                    why=f"Gross margin is {margin}%, below the 25% watch threshold.",
                    priority="high",
                    expected_impact="Raises unit contribution and improves break-even performance.",
                    effort="medium",
                    concrete_steps=(
                        "Review supplier and variable-cost quotes.",
                        "Use the pricing what-if result before changing customer prices.",
                    ),
                    metric_to_track=f"Gross margin; target at least 25% (current {margin}%).",
                )
            )
        if dscr < Decimal("1.25"):
            actions.append(
                FinancialAdviceAction(
                    title="Review the loan strategy",
                    why=f"Debt service coverage is {dscr}, below the 1.25 caution threshold.",
                    priority="high",
                    expected_impact="Avoids a loan payment that operating cash may not support.",
                    effort="medium",
                    concrete_steps=(
                        "Defer nonessential borrowing until DSCR reaches at least 1.25.",
                        "Compare longer repayment terms using finance-engine loan calculations.",
                    ),
                    metric_to_track=f"DSCR; target at least 1.25 (current {dscr}).",
                )
            )

    budget = data.budget_vs_actual or {}
    expense_variance = _decimal(budget.get("expense_variance"))
    expense_variance_percent = _decimal(budget.get("expense_variance_percent"))
    actual_profit = _decimal(budget.get("actual_profit"))
    if budget:
        findings.append(
            (
                "Budget versus actual",
                (
                    f"Actual profit is {actual_profit}; expense variance is "
                    f"{expense_variance} ({expense_variance_percent}%)."
                ),
            )
        )
        if expense_variance > ZERO:
            actions.append(
                FinancialAdviceAction(
                    title="Cut or renegotiate overspending",
                    why=(
                        f"Actual expenses exceed the plan by {expense_variance}, "
                        f"a {expense_variance_percent}% variance."
                    ),
                    priority="urgent",
                    expected_impact="Brings operating cost back toward the approved budget.",
                    effort="low",
                    concrete_steps=(
                        "Rank expense lines by amount and cancel or defer the least essential items.",
                        "Request lower supplier terms or alternative quotes for repeat purchases.",
                    ),
                    metric_to_track=f"Monthly expense variance; target 0 (current {expense_variance}).",
                )
            )

    forecast = data.forecast or {}
    worst = forecast.get("worst") if isinstance(forecast.get("worst"), dict) else {}
    worst_closing_cash = _decimal(worst.get("closing_cash"))
    if worst:
        findings.append(
            (
                "13-week cash forecast",
                f"The worst-case week-13 closing cash is {worst_closing_cash}.",
            )
        )
        if worst_closing_cash < ZERO:
            actions.append(
                FinancialAdviceAction(
                    title="Prevent the forecast cash shortfall",
                    why=f"The worst-case forecast ends at {worst_closing_cash} in week 13.",
                    priority="urgent",
                    expected_impact="Creates a funded gap-closing plan before cash becomes negative.",
                    effort="high",
                    concrete_steps=(
                        "Phase spending and collections around the forecast's weekly minimum.",
                        "Accelerate receivables and preserve liquidity before taking a loan.",
                    ),
                    metric_to_track=f"Worst-case week-13 cash; target 0 or above (current {worst_closing_cash}).",
                )
            )

    pricing = data.pricing or {}
    product_margin = pricing.get("product_margin")
    product_margin = product_margin if isinstance(product_margin, dict) else {}
    price_change = pricing.get("price_change")
    price_change = price_change if isinstance(price_change, dict) else {}
    margin_percent = _decimal(product_margin.get("margin_percent"))
    profit_change = _decimal(price_change.get("profit_change"))
    proposed_price = price_change.get("proposed_price")
    if pricing:
        findings.append(
            (
                "Pricing analysis",
                (
                    f"Contribution margin is {margin_percent}% and the proposed price "
                    f"changes profit by {profit_change}."
                ),
            )
        )
        if profit_change > ZERO or margin_percent < Decimal(25):
            actions.append(
                FinancialAdviceAction(
                    title="Adjust prices with the what-if result",
                    why=(
                        f"Margin is {margin_percent}% and the proposed price {proposed_price or 'scenario'} "
                        f"changes profit by {profit_change}."
                    ),
                    priority="high",
                    expected_impact="Improves unit economics only if demand remains at the modeled volume.",
                    effort="low",
                    concrete_steps=(
                        "Pilot the proposed price with a limited customer group.",
                        "Track volume and gross margin before applying it broadly.",
                    ),
                    metric_to_track=f"Contribution margin; target at least 25% (current {margin_percent}%).",
                )
            )

    tax_reminders = load_tax_calendar()
    if tax_reminders:
        for reminder in tax_reminders:
            title = reminder.get("title", "Tax calendar reminder")
            due_rule = reminder.get("due_rule", "TODO(VERIFY)")
            source_url = reminder.get("source_url", "TODO(VERIFY)")
            actions.append(
                FinancialAdviceAction(
                    title=title,
                    why=(
                        f"{len(tax_reminders)} sourced tax-calendar item(s) require confirmation; "
                        f"the YAML due rule is {due_rule}."
                    ),
                    priority="medium",
                    expected_impact="Creates a timely, sourced tax-review calendar.",
                    effort="low",
                    concrete_steps=(
                        "Ask a qualified tax adviser to confirm the filing and payment calendar.",
                        f"Review the sourced rule at {source_url} before relying on it.",
                    ),
                    metric_to_track=f"Confirmed tax-calendar items; target 1 of {len(tax_reminders)}.",
                )
            )

    if payroll > Decimal(30):
        actions.append(
            FinancialAdviceAction(
                title="Review staffing and payroll cost",
                why=f"Payroll is {payroll}% of monthly revenue, above the 30% watch threshold.",
                priority="medium",
                expected_impact="Protects gross operating profit during demand changes.",
                effort="medium",
                concrete_steps=(
                    "Compare staffing by shift and revenue hour.",
                    "Reallocate or reduce overtime before broad hiring changes.",
                ),
                metric_to_track=f"Payroll ratio; target 30% or below (current {payroll}%).",
            )
        )
    if rent > Decimal(15):
        actions.append(
            FinancialAdviceAction(
                title="Renegotiate rent or revenue mix",
                why=f"Rent is {rent}% of monthly revenue, above the 15% watch threshold.",
                priority="medium",
                expected_impact="Lowers fixed occupancy cost or increases revenue per fixed-cost area.",
                effort="medium",
                concrete_steps=(
                    "Request a rent revision or test space/use changes.",
                    "Raise sales productivity for the occupied area before expanding.",
                ),
                metric_to_track=f"Rent ratio; target 15% or below (current {rent}%).",
            )
        )

    priority_rank = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    actions.sort(key=lambda action: priority_rank.get(action.priority, 3))
    summary = (
        f"Financial advice prioritizes {len(actions)} action(s) from "
        f"{len(findings)} supplied analysis section(s)."
    )
    return FinancialManagementAdviceResult(
        summary=summary,
        findings=tuple(findings),
        recommendations=tuple(actions),
        assumptions=(
            "Sector health benchmarks are placeholders and are not verified.",
            "Tax calendar items are sourced placeholders until confirmed.",
            "Recommendations are decision support, not financial, tax or legal advice.",
        ),
        tax_reminders=tax_reminders,
    )


__all__ = [
    "FinancialAdviceAction",
    "FinancialManagementAdviceInput",
    "FinancialManagementAdviceResult",
    "calculate_financial_management_advice",
    "load_tax_calendar",
]
