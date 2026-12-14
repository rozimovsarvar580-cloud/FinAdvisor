from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import get_db
from finadvisor_api.models import (
    Invoice,
    Referral,
    ReferralReward,
    Subscription,
    User,
)

router = APIRouter(prefix="/referrals", tags=["referrals"])

# TODO(DECISION D17): Reward duration remains a product placeholder.
REFERRAL_REWARD_DAYS = 7


class ReferralClaimRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    referral_code: str = Field(min_length=12, max_length=12)


class ReferralClaimResponse(BaseModel):
    claimed: bool


class ReferralSummaryResponse(BaseModel):
    referral_code: str
    referred_businesses: int
    reward_days_earned: int
    reward_days_pending: int


def _active_subscription(db: Session, user_id: str) -> Subscription | None:
    return db.scalar(
        select(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == "active",
            Subscription.cancel_at_period_end.is_(False),
            Subscription.current_period_end.is_not(None),
        )
        .order_by(Subscription.current_period_end.desc())
        .with_for_update()
    )


def apply_pending_referral_rewards(
    db: Session, user_id: str, subscription: Subscription
) -> None:
    period_end = subscription.current_period_end
    if period_end is None:
        return

    rewards = list(
        db.scalars(
            select(ReferralReward)
            .where(
                ReferralReward.beneficiary_user_id == user_id,
                ReferralReward.status == "pending",
            )
            .order_by(ReferralReward.created_at, ReferralReward.id)
            .with_for_update()
        )
    )
    if not rewards:
        return

    if period_end.tzinfo is None:
        period_end = period_end.replace(tzinfo=UTC)
    subscription.current_period_end = period_end + timedelta(
        days=sum(reward.days for reward in rewards)
    )
    now = datetime.now(UTC)
    for reward in rewards:
        reward.status = "applied"
        reward.applied_subscription_id = subscription.id
        reward.applied_at = now


def grant_first_payment_referral_rewards(
    db: Session, invoice: Invoice, now: datetime
) -> None:
    if invoice.amount_minor <= 0:
        return

    db.scalar(
        select(User).where(User.id == invoice.user_id).with_for_update()
    )
    referral = db.scalar(
        select(Referral)
        .where(
            Referral.referred_user_id == invoice.user_id,
            Referral.first_paid_invoice_id.is_(None),
        )
        .with_for_update()
    )
    if referral is None:
        return

    earlier_paid_invoice = db.scalar(
        select(Invoice.id).where(
            Invoice.user_id == invoice.user_id,
            Invoice.status == "paid",
            Invoice.id != invoice.id,
        )
    )
    if earlier_paid_invoice is not None:
        return

    referral.first_paid_invoice_id = invoice.id
    referral.rewarded_at = now
    db.add_all(
        [
            ReferralReward(
                referral_id=referral.id,
                beneficiary_user_id=beneficiary_id,
                days=REFERRAL_REWARD_DAYS,
            )
            for beneficiary_id in (
                referral.referrer_user_id,
                referral.referred_user_id,
            )
        ]
    )
    db.flush()

    referrer_subscription = _active_subscription(db, referral.referrer_user_id)
    if referrer_subscription is not None:
        apply_pending_referral_rewards(
            db, referral.referrer_user_id, referrer_subscription
        )


@router.get("/me", response_model=ReferralSummaryResponse)
def get_referral_summary(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReferralSummaryResponse:
    if not user.referral_code:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="referrals.code_unavailable",
        )

    referred_count = db.scalar(
        select(func.count(Referral.id)).where(Referral.referrer_user_id == user.id)
    ) or 0
    earned_days = db.scalar(
        select(func.coalesce(func.sum(ReferralReward.days), 0)).where(
            ReferralReward.beneficiary_user_id == user.id
        )
    ) or 0
    pending_days = db.scalar(
        select(func.coalesce(func.sum(ReferralReward.days), 0)).where(
            ReferralReward.beneficiary_user_id == user.id,
            ReferralReward.status == "pending",
        )
    ) or 0
    return ReferralSummaryResponse(
        referral_code=user.referral_code,
        referred_businesses=referred_count,
        reward_days_earned=earned_days,
        reward_days_pending=pending_days,
    )


@router.post(
    "/claim",
    response_model=ReferralClaimResponse,
    status_code=status.HTTP_201_CREATED,
)
def claim_referral_code(
    payload: ReferralClaimRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReferralClaimResponse:
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    code = payload.referral_code.upper()
    referrer = db.scalar(select(User).where(User.referral_code == code))
    if referrer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="referrals.code_not_found",
        )
    if referrer.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="referrals.self_referral",
        )
    if referrer.is_demo or user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="referrals.demo_account_not_eligible",
        )

    existing = db.scalar(
        select(Referral).where(Referral.referred_user_id == user.id)
    )
    if existing is not None:
        if existing.referrer_user_id == referrer.id:
            return ReferralClaimResponse(claimed=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="referrals.already_claimed",
        )
    prior_payment = db.scalar(
        select(Invoice.id).where(
            Invoice.user_id == user.id,
            Invoice.status == "paid",
        )
    )
    if prior_payment is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="referrals.existing_customer",
        )

    db.add(
        Referral(
            referrer_user_id=referrer.id,
            referred_user_id=user.id,
            referral_code=code,
        )
    )
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="referrals.already_claimed",
        ) from error
    return ReferralClaimResponse(claimed=True)
