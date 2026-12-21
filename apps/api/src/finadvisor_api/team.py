from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finadvisor_api.auth import get_current_user
from finadvisor_api.database import get_db
from finadvisor_api.email_sender import EmailDeliveryError, send_team_invite_email
from finadvisor_api.models import TeamInvitation, TeamMembership, User
from finadvisor_api.plan_limits import limits_for_plan

router = APIRouter(prefix="/team", tags=["team"])
INVITATION_TTL = timedelta(days=7)


class TeamInviteRequest(BaseModel):
    email: EmailStr


class TeamInviteAcceptRequest(BaseModel):
    token: str = Field(min_length=1, max_length=128)


def _require_owner(user: User) -> None:
    if user.role != "tadbirkor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="team.owner_required"
        )


def _is_expired(expires_at: datetime, now: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= now


def _plan_team_seats(user: User) -> int:
    try:
        return limits_for_plan(user.subscription_plan).team_seats
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="plans.invalid_subscription_plan",
        ) from error


def _seat_usage(db: Session, owner_id: str, now: datetime) -> tuple[int, int]:
    memberships = db.scalar(
        select(func.count())
        .select_from(TeamMembership)
        .where(TeamMembership.owner_id == owner_id)
    ) or 0
    pending = db.scalar(
        select(func.count())
        .select_from(TeamInvitation)
        .where(
            TeamInvitation.owner_id == owner_id,
            TeamInvitation.status == "pending",
            TeamInvitation.expires_at > now,
        )
    ) or 0
    return 1 + memberships + pending, memberships


def _invitation_response(invitation: TeamInvitation) -> dict[str, Any]:
    return {
        "id": invitation.id,
        "email": invitation.email,
        "role": "buxgalter",
        "status": invitation.status,
        "created_at": invitation.created_at,
        "expires_at": invitation.expires_at,
        "accepted_at": invitation.accepted_at,
    }


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
def invite_accountant(
    payload: TeamInviteRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    _require_owner(user)
    email = str(payload.email).lower()
    if email == user.email.lower():
        raise HTTPException(status_code=422, detail="team.cannot_invite_self")

    invitee = db.scalar(select(User).where(User.email == email))
    if invitee is not None:
        if invitee.role != "buxgalter":
            raise HTTPException(status_code=409, detail="team.invitee_role_conflict")
        existing_membership = db.scalar(
            select(TeamMembership).where(
                TeamMembership.accountant_user_id == invitee.id
            )
        )
        if existing_membership is not None:
            raise HTTPException(status_code=409, detail="team.accountant_already_linked")

    now = datetime.now(UTC)
    pending_invitation = db.scalar(
        select(TeamInvitation).where(
            TeamInvitation.owner_id == user.id,
            TeamInvitation.email == email,
            TeamInvitation.status == "pending",
        )
    )
    if pending_invitation is not None:
        if not _is_expired(pending_invitation.expires_at, now):
            raise HTTPException(
                status_code=409, detail="team.invitation_already_pending"
            )
        pending_invitation.status = "expired"
        db.flush()

    owner = db.scalar(select(User).where(User.id == user.id).with_for_update())
    if owner is None:
        raise HTTPException(status_code=404, detail="team.owner_not_found")
    seat_limit = _plan_team_seats(owner)
    used_seats, _ = _seat_usage(db, owner.id, now)
    if used_seats >= seat_limit:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "team.seat_limit_reached",
                "seat_limit": seat_limit,
                "used_seats": used_seats,
            },
        )

    token = token_urlsafe(32)
    invitation = TeamInvitation(
        id=str(uuid4()),
        owner_id=owner.id,
        email=email,
        token_hash=sha256(token.encode("utf-8")).hexdigest(),
        status="pending",
        expires_at=now + INVITATION_TTL,
    )
    db.add(invitation)
    db.commit()
    try:
        send_team_invite_email(email, owner.locale, owner.name, token)
    except EmailDeliveryError as error:
        invitation.status = "revoked"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="team.invitation_email_failed",
        ) from error
    db.refresh(invitation)
    return _invitation_response(invitation)


@router.get("/invitations")
def list_team_invitations(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    _require_owner(user)
    now = datetime.now(UTC)
    invitations = db.scalars(
        select(TeamInvitation)
        .where(TeamInvitation.owner_id == user.id)
        .order_by(TeamInvitation.created_at.desc())
    ).all()
    changed = False
    for invitation in invitations:
        if invitation.status == "pending" and _is_expired(invitation.expires_at, now):
            invitation.status = "expired"
            changed = True
    if changed:
        db.commit()
    used_seats, _ = _seat_usage(db, user.id, now)
    return {
        "items": [_invitation_response(invitation) for invitation in invitations],
        "seat_limit": _plan_team_seats(user),
        "used_seats": used_seats,
    }


@router.post("/invitations/accept")
def accept_team_invitation(
    payload: TeamInviteAcceptRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    if user.role != "buxgalter":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="team.accountant_required"
        )

    invitation = db.scalar(
        select(TeamInvitation).where(
            TeamInvitation.token_hash
            == sha256(payload.token.encode("utf-8")).hexdigest()
        )
    )
    if invitation is None or invitation.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="team.invitation_invalid"
        )
    now = datetime.now(UTC)
    if _is_expired(invitation.expires_at, now):
        invitation.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="team.invitation_expired"
        )
    if invitation.email != user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="team.invitation_email_mismatch"
        )

    owner = db.get(User, invitation.owner_id)
    if owner is None:
        invitation.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="team.invitation_invalid"
        )
    used_seats, _ = _seat_usage(db, owner.id, now)
    if used_seats > _plan_team_seats(owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="team.seat_limit_reached",
        )

    invitation.status = "accepted"
    invitation.accepted_user_id = user.id
    invitation.accepted_at = now
    db.add(TeamMembership(owner_id=owner.id, accountant_user_id=user.id))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="team.accountant_already_linked",
        ) from error
    return {"status": "accepted"}


@router.delete("/invitations/{invitation_id}")
def revoke_team_invitation(
    invitation_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    _require_owner(user)
    invitation = db.scalar(
        select(TeamInvitation).where(
            TeamInvitation.id == invitation_id,
            TeamInvitation.owner_id == user.id,
        )
    )
    if invitation is None:
        raise HTTPException(status_code=404, detail="team.invitation_not_found")
    if invitation.accepted_user_id is not None:
        membership = db.get(
            TeamMembership, (user.id, invitation.accepted_user_id)
        )
        if membership is not None:
            db.delete(membership)
    invitation.status = "revoked"
    db.commit()
    return {"status": "revoked"}


def resolve_accounting_owner_id(db: Session, user: User) -> str:
    if user.role != "buxgalter":
        return user.id
    membership = db.scalar(
        select(TeamMembership).where(
            TeamMembership.accountant_user_id == user.id
        )
    )
    return membership.owner_id if membership is not None else user.id
