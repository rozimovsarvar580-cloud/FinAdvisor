from decimal import Decimal

import pytest

from finance_engine import (
    MarketingChannelInput,
    calculate_marketing_budget_split,
)


def test_marketing_budget_split_weights_by_conversion_per_cac() -> None:
    result = calculate_marketing_budget_split(
        Decimal(1000),
        [
            MarketingChannelInput("Social", Decimal(100), Decimal(10)),
            MarketingChannelInput("Referral", Decimal(100), Decimal(20)),
            MarketingChannelInput("Low conversion", Decimal(100), Decimal(0)),
        ],
    )

    social, referral, low_conversion = result.channels
    assert social.allocation_share_percent == Decimal(100) / Decimal(3)
    assert referral.allocation_share_percent == Decimal(100) - social.allocation_share_percent
    assert social.allocated_budget + referral.allocated_budget == Decimal(1000)
    assert low_conversion.allocation_share_percent == Decimal(0)
    assert low_conversion.allocated_budget == Decimal(0)


@pytest.mark.parametrize(
    ("total_budget", "channels"),
    [
        (
            Decimal(-1),
            [MarketingChannelInput("Social", Decimal(1), Decimal(1))],
        ),
        (
            Decimal(1),
            [MarketingChannelInput("Social", Decimal(0), Decimal(1))],
        ),
        (
            Decimal(1),
            [MarketingChannelInput("Social", Decimal(1), Decimal("NaN"))],
        ),
        (
            Decimal(1),
            [
                MarketingChannelInput("Social", Decimal(1), Decimal(0)),
                MarketingChannelInput("social", Decimal(1), Decimal(1)),
            ],
        ),
        (
            Decimal(1),
            [MarketingChannelInput("Social", Decimal(1), Decimal(0))],
        ),
    ],
)
def test_marketing_budget_split_rejects_invalid_assumptions(
    total_budget: Decimal,
    channels: list[MarketingChannelInput],
) -> None:
    with pytest.raises(ValueError):
        calculate_marketing_budget_split(total_budget, channels)
