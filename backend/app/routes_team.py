import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.access import OWNER_ONLY
from app.auth import authenticated_user, current_user_id, require_membership
from app.config import settings
from app.db import get_session
from app.models import Business, BusinessInvite, BusinessMember, User, utcnow
from app.schemas import (
    InviteAccept,
    InviteAcceptOut,
    InviteCreate,
    InviteOut,
    MemberOut,
    PaymentSettingsIn,
    PaymentSettingsOut,
)
from app.tokens import hash_token, new_token

router = APIRouter()

INVITE_PURPOSE = "invite"
INVITE_DAYS = 7


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


# ---------- Team ----------

@router.get("/businesses/{business_id}/members", response_model=list[MemberOut])
async def list_members(
    business_id: uuid.UUID = Depends(OWNER_ONLY),
    session: AsyncSession = Depends(get_session),
):
    rows = (
        await session.execute(
            select(BusinessMember, User)
            .join(User, User.id == BusinessMember.user_id)
            .where(BusinessMember.business_id == business_id)
            .order_by(BusinessMember.role, User.email)
        )
    ).all()
    return [
        MemberOut(id=member.id, user_id=member.user_id, email=user.email, name=user.name, role=member.role)
        for member, user in rows
    ]


@router.delete("/businesses/{business_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    member_id: uuid.UUID,
    business_id: uuid.UUID = Depends(OWNER_ONLY),
    session: AsyncSession = Depends(get_session),
):
    member = await session.scalar(
        select(BusinessMember).where(BusinessMember.id == member_id, BusinessMember.business_id == business_id)
    )
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    if member.role == "owner":
        raise HTTPException(status.HTTP_409_CONFLICT, "Owners cannot be removed")
    await session.delete(member)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Invites ----------

@router.post(
    "/businesses/{business_id}/invites",
    response_model=InviteOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    body: InviteCreate,
    business_id: uuid.UUID = Depends(OWNER_ONLY),
    user_id: str = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
):
    email = str(body.email).strip().lower()

    already_member = await session.scalar(
        select(BusinessMember.id)
        .select_from(BusinessMember)
        .join(User, User.id == BusinessMember.user_id)
        .where(BusinessMember.business_id == business_id, User.email == email)
    )
    if already_member is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This person is already on the team")

    # Only one live invite per email: a new invite replaces any unused earlier one.
    await session.execute(
        delete(BusinessInvite).where(
            BusinessInvite.business_id == business_id,
            BusinessInvite.email == email,
            BusinessInvite.accepted_at.is_(None),
        )
    )

    token = new_token()
    expires_at = utcnow() + timedelta(days=INVITE_DAYS)
    session.add(
        BusinessInvite(
            business_id=business_id,
            email=email,
            role="manager",
            token_hash=hash_token(INVITE_PURPOSE, token),
            expires_at=expires_at,
            created_by=user_id,
        )
    )
    await session.commit()
    return InviteOut(
        email=email,
        role="manager",
        expires_at=expires_at,
        invite_url=f"{settings.frontend_url}/invite?token={token}",
    )


@router.post("/invites/accept", response_model=InviteAcceptOut)
async def accept_invite(
    body: InviteAccept,
    user: User = Depends(authenticated_user),
    session: AsyncSession = Depends(get_session),
):
    invite = await session.scalar(
        select(BusinessInvite).where(BusinessInvite.token_hash == hash_token(INVITE_PURPOSE, body.token))
    )
    now = utcnow()
    if invite is None or invite.accepted_at is not None or _aware(invite.expires_at) <= now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This invite is invalid or has expired")
    if user.email != invite.email:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This invite was sent to a different email address")

    business_id = invite.business_id
    role = invite.role

    # Claim the invite atomically, so two simultaneous accepts cannot both succeed.
    claim = await session.execute(
        update(BusinessInvite)
        .where(BusinessInvite.id == invite.id, BusinessInvite.accepted_at.is_(None))
        .values(accepted_at=now)
    )
    if claim.rowcount != 1:
        await session.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This invite has already been used")

    member = await session.scalar(
        select(BusinessMember).where(
            BusinessMember.business_id == business_id,
            BusinessMember.user_id == user.id,
        )
    )
    if member is None:
        member = BusinessMember(business_id=business_id, user_id=user.id, role=role)
        session.add(member)
    else:
        role = member.role

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Could not join the team, please try again")
    return InviteAcceptOut(business_id=business_id, role=role)


# ---------- Payment details ----------

@router.get("/businesses/{business_id}/payment-settings", response_model=PaymentSettingsOut)
async def get_payment_settings(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    business = await session.get(Business, business_id)
    return business


@router.put("/businesses/{business_id}/payment-settings", response_model=PaymentSettingsOut)
async def update_payment_settings(
    body: PaymentSettingsIn,
    business_id: uuid.UUID = Depends(OWNER_ONLY),
    session: AsyncSession = Depends(get_session),
):
    business = await session.get(Business, business_id)
    business.paybill_number = body.paybill_number
    business.till_number = body.till_number
    business.payment_account_name = body.payment_account_name
    await session.commit()
    return business
