from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from importlib.resources import files

import yaml

ZERO = Decimal(0)
ONE_HUNDRED = Decimal(100)


@dataclass(frozen=True)
class HealthCheckInput:
    cash_balance: Decimal
    monthly_burn: Decimal
    monthly_revenue: Decimal
    gross_profit: Decimal
    monthly_fixed_costs: Decimal
    annual_operating_cash_flow: Decimal
    annual_debt_service: Decimal
    monthly_payroll: Decimal
    monthly_rent: Decimal
    sector_id: str = "restaurant_cafe"
    break_even_revenue: Decimal | None = None


@dataclass(frozen=True)
class HealthMetric:
    key: str
    value: Decimal
    unit: str
    score: Decimal
    status: str
    benchmark_low: Decimal | None
    benchmark_high: Decimal | None
    verified: bool


@dataclass(frozen=True)
class HealthCheckResult:
    sector_id: str
    overall_score: Decimal
    status: str
    liquidity_runway_months: Decimal
    gross_margin_percent: Decimal
    break_even_buffer_percent: Decimal
    dscr: Decimal
    payroll_ratio_percent: Decimal
    rent_ratio_percent: Decimal
    metrics: tuple[HealthMetric, ...]
    benchmark_source: str
    benchmark_verified: bool


def _decimal(value: Decimal, name: str) -> Decimal:
    if not value.is_finite():
        raise ValueError(f"{name} must be finite")
    return value


def _validate_non_negative(value: Decimal, name: str) -> Decimal:
    value = _decimal(value, name)
    if value < ZERO:
        raise ValueError(f"{name} must be non-negative")
    return value


def _ratio(numerator: Decimal, denominator: Decimal, name: str) -> Decimal:
    denominator = _validate_non_negative(denominator, f"{name}_denominator")
    if denominator == ZERO:
        raise ValueError(f"{name} denominator must be greater than zero")
    return numerator / denominator


def _status(score: Decimal) -> str:
    if score >= Decimal(80):
        return "strong"
    if score >= Decimal(60):
        return "watch"
    return "weak"


def _score_higher_is_better(value: Decimal, strong: Decimal, watch: Decimal) -> Decimal:
    if value >= strong:
        return Decimal(100)
    if value >= watch:
        return Decimal(75)
    if value > ZERO:
        return Decimal(50)
    return Decimal(25)


def _score_lower_is_better(value: Decimal, strong: Decimal, watch: Decimal) -> Decimal:
    if value <= strong:
        return Decimal(100)
    if value <= watch:
        return Decimal(75)
    if value <= watch * Decimal("1.5"):
        return Decimal(50)
    return Decimal(25)


def load_health_benchmarks() -> dict[str, object]:
    package = files("finance_engine")
    resource = package.joinpath("health_benchmarks.yaml")
    with resource.open("r", encoding="utf-8") as benchmark_file:
        data = yaml.safe_load(benchmark_file)
    if not isinstance(data, dict):
        raise TypeError("Health benchmarks must be a mapping")
    return data


def calculate_health_check(
    data: HealthCheckInput | None = None,
    **kwargs: object,
) -> HealthCheckResult:
    if data is None:
        if kwargs:
            decimal_kwargs = {
                key: value if isinstance(value, Decimal) else Decimal(str(value))
                for key, value in kwargs.items()
                if key != "sector_id"
            }
            decimal_kwargs["sector_id"] = kwargs.get("sector_id", "restaurant_cafe")
            data = HealthCheckInput(**decimal_kwargs)
        else:
            raise ValueError("Health check input is required")
    if not isinstance(data, HealthCheckInput):
        raise TypeError("data must be a HealthCheckInput")

    cash = _validate_non_negative(data.cash_balance, "cash_balance")
    burn = _validate_non_negative(data.monthly_burn, "monthly_burn")
    revenue = _validate_non_negative(data.monthly_revenue, "monthly_revenue")
    gross_profit = _validate_non_negative(data.gross_profit, "gross_profit")
    if gross_profit > revenue:
        raise ValueError("gross_profit must not exceed monthly_revenue")
    fixed = _validate_non_negative(data.monthly_fixed_costs, "monthly_fixed_costs")
    operating_cash = _decimal(data.annual_operating_cash_flow, "annual_operating_cash_flow")
    debt_service = _validate_non_negative(data.annual_debt_service, "annual_debt_service")
    payroll = _validate_non_negative(data.monthly_payroll, "monthly_payroll")
    rent = _validate_non_negative(data.monthly_rent, "monthly_rent")

    if burn == ZERO:
        runway = Decimal(999)
    else:
        runway = (cash / burn).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if revenue == ZERO:
        gross_margin = ZERO
        payroll_ratio = ZERO
        rent_ratio = ZERO
    else:
        gross_margin = (gross_profit / revenue * ONE_HUNDRED).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        payroll_ratio = (payroll / revenue * ONE_HUNDRED).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        rent_ratio = (rent / revenue * ONE_HUNDRED).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    if data.break_even_revenue is not None:
        break_even_revenue = _validate_non_negative(data.break_even_revenue, "break_even_revenue")
    elif revenue == ZERO:
        break_even_revenue = fixed
    else:
        gross_margin_ratio = gross_profit / revenue
        break_even_revenue = fixed / gross_margin_ratio if gross_margin_ratio > ZERO else fixed
    if revenue == ZERO:
        break_even_buffer = ZERO
    else:
        break_even_buffer = ((revenue - break_even_revenue) / revenue * ONE_HUNDRED).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    if debt_service == ZERO:
        dscr = Decimal(999)
    else:
        dscr = (operating_cash / debt_service).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    benchmark_config = load_health_benchmarks()
    verified = benchmark_config.get("verified") is True
    benchmark_source = str(benchmark_config.get("source_url", "TODO(VERIFY)"))

    runway_score = _score_higher_is_better(runway, Decimal(6), Decimal(3))
    margin_score = _score_higher_is_better(gross_margin, Decimal(40), Decimal(25))
    buffer_score = _score_higher_is_better(break_even_buffer, Decimal(30), Decimal(15))
    dscr_score = _score_higher_is_better(dscr, Decimal("1.25"), Decimal(1))
    payroll_score = _score_lower_is_better(payroll_ratio, Decimal(30), Decimal(40))
    rent_score = _score_lower_is_better(rent_ratio, Decimal(10), Decimal(15))

    metric_specs = (
        ("liquidity_runway", runway, "months", runway_score, None, Decimal(6)),
        ("gross_margin", gross_margin, "percent", margin_score, Decimal(25), Decimal(40)),
        ("break_even_buffer", break_even_buffer, "percent", buffer_score, Decimal(15), Decimal(30)),
        ("debt_service_coverage", dscr, "ratio", dscr_score, Decimal(1), Decimal("1.25")),
        ("payroll_ratio", payroll_ratio, "percent", payroll_score, None, Decimal(30)),
        ("rent_ratio", rent_ratio, "percent", rent_score, None, Decimal(10)),
    )
    metrics = tuple(
        HealthMetric(
            key=key,
            value=value,
            unit=unit,
            score=score,
            status=_status(score),
            benchmark_low=low,
            benchmark_high=high,
            verified=False,
        )
        for key, value, unit, score, low, high in metric_specs
    )
    overall = (
        sum((metric.score for metric in metrics), start=ZERO) / Decimal(len(metrics))
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return HealthCheckResult(
        sector_id=data.sector_id,
        overall_score=overall,
        status=_status(overall),
        liquidity_runway_months=runway,
        gross_margin_percent=gross_margin,
        break_even_buffer_percent=break_even_buffer,
        dscr=dscr,
        payroll_ratio_percent=payroll_ratio,
        rent_ratio_percent=rent_ratio,
        metrics=metrics,
        benchmark_source=benchmark_source,
        benchmark_verified=verified,
    )


__all__ = [
    "HealthCheckInput",
    "HealthCheckResult",
    "HealthMetric",
    "calculate_health_check",
    "load_health_benchmarks",
]
