import uuid

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_user_id
from app.db import get_session
from app.models import BusinessMember


def require_role(*allowed_roles: str):
    """Allow the request only if the signed-in user holds one of these roles in the business.

    Non-members get 404 so that business existence is not revealed. Members without a permitted role get 403.
    """

    async def dependency(
        business_id: uuid.UUID,
        user_id: str = Depends(current_user_id),
        session: AsyncSession = Depends(get_session),
    ) -> uuid.UUID:
        role = await session.scalar(
            select(BusinessMember.role).where(
                BusinessMember.business_id == business_id,
                BusinessMember.user_id == user_id,
            )
        )
        if role is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Business not found")
        if role not in allowed_roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not allow this action")
        return business_id

    return dependency


OWNER_ONLY = require_role("owner")
OWNER_OR_MANAGER = require_role("owner", "manager")
