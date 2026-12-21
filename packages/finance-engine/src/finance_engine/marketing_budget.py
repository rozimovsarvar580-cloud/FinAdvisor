from dataclasses import dataclass
from decimal import Decimal

ZERO = Decimal(0)
HUNDRED = Decimal(100)


@dataclass(frozen=True)
class MarketingChannelInput:
    name: str
    cac: Decimal
    conversion_rate_percent: Decimal


@dataclass(frozen=True)
class MarketingChannelAllocation:
    name: str
    cac: Decimal
    conversion_rate_percent: Decimal
    efficiency: Decimal
    allocation_share_percent: Decimal
    allocated_budget: Decimal


@dataclass(frozen=True)
class MarketingBudgetSplit:
    total_budget: Decimal
    channels: tuple[MarketingChannelAllocation, ...]


def calculate_marketing_budget_split(
    total_budget: Decimal,
    channels: tuple[MarketingChannelInput, ...] | list[MarketingChannelInput],
) -> MarketingBudgetSplit:
    if not total_budget.is_finite() or total_budget < ZERO:
        raise ValueError("Total marketing budget must be finite and non-negative")
    if not channels:
        raise ValueError("At least one marketing channel is required")

    names = [channel.name.strip().casefold() for channel in channels]
    if any(not name for name in names) or len(names) != len(set(names)):
        raise ValueError("Marketing channel names must be non-empty and unique")

    efficiencies = []
    for channel in channels:
        if not channel.cac.is_finite() or channel.cac <= ZERO:
            raise ValueError("Channel CAC must be finite and greater than zero")
        if (
            not channel.conversion_rate_percent.is_finite()
            or channel.conversion_rate_percent < ZERO
            or channel.conversion_rate_percent > HUNDRED
        ):
            raise ValueError("Channel conversion rate must be between 0 and 100")
        efficiencies.append(channel.conversion_rate_percent / channel.cac)

    total_efficiency = sum(efficiencies, start=ZERO)
    if total_efficiency == ZERO:
        raise ValueError("At least one channel must have a positive conversion rate")

    positive_indices = [
        index for index, efficiency in enumerate(efficiencies) if efficiency > ZERO
    ]
    last_positive_index = positive_indices[-1]
    allocated_budget = ZERO
    allocated_share_percent = ZERO
    allocations = []
    for index, (channel, efficiency) in enumerate(zip(channels, efficiencies, strict=True)):
        if efficiency == ZERO:
            share_percent = ZERO
            budget = ZERO
        elif index == last_positive_index:
            share_percent = HUNDRED - allocated_share_percent
            budget = total_budget - allocated_budget
        else:
            share_percent = efficiency / total_efficiency * HUNDRED
            budget = total_budget * share_percent / HUNDRED
            allocated_share_percent += share_percent
            allocated_budget += budget
        allocations.append(
            MarketingChannelAllocation(
                name=channel.name,
                cac=channel.cac,
                conversion_rate_percent=channel.conversion_rate_percent,
                efficiency=efficiency,
                allocation_share_percent=share_percent,
                allocated_budget=budget,
            )
        )

    return MarketingBudgetSplit(
        total_budget=total_budget,
        channels=tuple(allocations),
    )
