import uuid
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Payment, PromiseToPay


async def paid_since(session: AsyncSession, promise: PromiseToPay) -> int:
    """Confirmed money received on the promise's invoice after the promise was recorded."""
    total = await session.scalar(
        select(func.coalesce(func.sum(Payment.amount_minor), 0)).where(
            Payment.invoice_id == promise.invoice_id,
            Payment.received_at >= promise.created_at,
        )
    )
    return int(total or 0)


def _resolve(promise: PromiseToPay, new_status: str) -> None:
    promise.status = new_status
    promise.resolved_at = datetime.now(timezone.utc)


async def settle_promises_for_invoice(session: AsyncSession, invoice_id: uuid.UUID) -> int:
    """Mark pending promises fulfilled once the full promised amount has arrived since they were made.

    Returns how many were fulfilled. Never creates or changes payments.
    """
    promises = (
        await session.scalars(
            select(PromiseToPay).where(
                PromiseToPay.invoice_id == invoice_id,
                PromiseToPay.status == "pending",
            )
        )
    ).all()

    fulfilled = 0
    for promise in promises:
        if await paid_since(session, promise) >= promise.promised_minor:
            _resolve(promise, "fulfilled")
            fulfilled += 1
    return fulfilled


async def sweep_overdue_promises(session: AsyncSession, business_id: uuid.UUID, today: date) -> dict[str, int]:
    """Resolve pending promises whose date has passed.

    - fulfilled: the full amount was received since the promise was made.
    - partially_fulfilled: some money was received since the promise was made.
    - missed: nothing was received since the promise was made.

    The caller commits. Promises that are still pending are left alone.
    """
    promises = (
        await session.scalars(
            select(PromiseToPay).where(
                PromiseToPay.business_id == business_id,
                PromiseToPay.status == "pending",
                PromiseToPay.promised_date < today,
            )
        )
    ).all()

    counts = {"fulfilled": 0, "partially_fulfilled": 0, "missed": 0}
    for promise in promises:
        received = await paid_since(session, promise)
        if received >= promise.promised_minor:
            new_status = "fulfilled"
        elif received > 0:
            new_status = "partially_fulfilled"
        else:
            new_status = "missed"
        _resolve(promise, new_status)
        counts[new_status] += 1
    return counts
