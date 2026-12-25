import uuid
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.auth import current_user_id, require_membership
from app.db import get_session
from app.lookups import get_invoice_or_404
from app.models import OPEN_STATUSES, Invoice, Payment, PromiseToPay
from app.priority import PRIORITY_LEVELS, build_queue
from app.promises import sweep_overdue_promises
from app.reports import aging_summary, load_open_rows, open_invoices_csv

router = APIRouter()

PriorityLevel = Literal["low", "medium", "high", "critical"]


# ---------- Schemas ----------

class PromiseCreate(BaseModel):
    promised_minor: int = Field(gt=0)
    promised_date: date
    notes: str | None = Field(default=None, max_length=500)


class PromiseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_id: uuid.UUID
    promised_minor: int
    promised_date: date
    status: str
    notes: str | None
    currency: str | None = None  # from the linked invoice; set on every response
    created_at: datetime
    resolved_at: datetime | None


class PriorityUpdate(BaseModel):
    priority: PriorityLevel | None  # null clears the override and returns control to the rules
    reason: str | None = Field(default=None, max_length=300)


class QueueItemOut(BaseModel):
    invoice_id: uuid.UUID
    reference: str
    customer_name: str
    currency: str
    balance_minor: int
    due_date: date
    days_overdue: int
    priority: PriorityLevel
    reasons: list[str]


class AgingRow(BaseModel):
    currency: str
    buckets: dict[str, int]


class PromiseAnalyticsOut(BaseModel):
    currency: str
    promises_made: int
    pending: int
    fulfilled: int
    partially_fulfilled: int
    missed: int
    cancelled: int
    fulfilment_rate: float | None  # fulfilled / (fulfilled + partially_fulfilled + missed); null if none resolved
    amount_promised_minor: int
    amount_fulfilled_minor: int
    amount_collected_minor: int


# ---------- Promises to pay ----------

@router.post(
    "/businesses/{business_id}/invoices/{invoice_id}/promises",
    response_model=PromiseOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_promise(
    invoice_id: uuid.UUID,
    body: PromiseCreate,
    business_id: uuid.UUID = Depends(require_membership),
    user_id: str = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
):
    invoice = await get_invoice_or_404(session, business_id, invoice_id)
    if invoice.status not in OPEN_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Promises can only be recorded on open invoices")
    if body.promised_date < clock.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Promised date cannot be in the past")
    if body.promised_minor > invoice.balance_minor:
        raise HTTPException(status.HTTP_409_CONFLICT, "Promised amount exceeds the outstanding balance")

    promise = PromiseToPay(
        business_id=business_id,
        invoice_id=invoice.id,
        promised_minor=body.promised_minor,
        promised_date=body.promised_date,
        notes=body.notes,
        created_by=user_id,
    )
    session.add(promise)
    await session.commit()
    out = PromiseOut.model_validate(promise)
    out.currency = invoice.currency
    return out


@router.get("/businesses/{business_id}/promises", response_model=list[PromiseOut])
async def list_promises(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
    promise_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = (
        select(PromiseToPay, Invoice.currency)
        .join(Invoice, Invoice.id == PromiseToPay.invoice_id)
        .where(PromiseToPay.business_id == business_id)
    )
    if promise_status is not None:
        query = query.where(PromiseToPay.status == promise_status)
    rows = (
        await session.execute(
            query.order_by(PromiseToPay.promised_date, PromiseToPay.created_at).limit(limit).offset(offset)
        )
    ).all()
    result = []
    for promise, currency in rows:
        item = PromiseOut.model_validate(promise)
        item.currency = currency
        result.append(item)
    return result


@router.post(
    "/businesses/{business_id}/promises/{promise_id}/cancel",
    response_model=PromiseOut,
)
async def cancel_promise(
    promise_id: uuid.UUID,
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    promise = await session.scalar(
        select(PromiseToPay).where(PromiseToPay.id == promise_id, PromiseToPay.business_id == business_id)
    )
    if promise is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Promise not found")
    if promise.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only pending promises can be cancelled")
    promise.status = "cancelled"
    promise.resolved_at = datetime.now(timezone.utc)
    await session.commit()
    invoice = await session.get(Invoice, promise.invoice_id)
    out = PromiseOut.model_validate(promise)
    out.currency = invoice.currency if invoice else None
    return out


@router.post("/businesses/{business_id}/promises/sweep")
async def sweep_promises(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    """Resolve pending promises whose date has passed. Run this on a schedule once a background worker exists."""
    counts = await sweep_overdue_promises(session, business_id, clock.today())
    await session.commit()
    return counts


# ---------- Collections queue and priority ----------

@router.get("/businesses/{business_id}/collections/queue", response_model=list[QueueItemOut])
async def collections_queue(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=100),
):
    items = await build_queue(session, business_id, clock.today())
    return items[:limit]


@router.post("/businesses/{business_id}/invoices/{invoice_id}/priority")
async def set_priority_override(
    invoice_id: uuid.UUID,
    body: PriorityUpdate,
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    if body.priority is not None and not body.reason:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A reason is required when overriding priority")
    invoice = await get_invoice_or_404(session, business_id, invoice_id)
    invoice.priority_override = body.priority
    invoice.priority_override_reason = body.reason if body.priority is not None else None
    await session.commit()
    return {
        "invoice_id": invoice.id,
        "priority_override": invoice.priority_override,
        "reason": invoice.priority_override_reason,
    }


# ---------- Reports ----------

@router.get("/businesses/{business_id}/reports/aging", response_model=list[AgingRow])
async def aging_report(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    rows = await load_open_rows(session, business_id)
    return aging_summary(rows, clock.today())


@router.get("/businesses/{business_id}/reports/open-invoices.csv")
async def open_invoices_export(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    rows = await load_open_rows(session, business_id)
    content = open_invoices_csv(rows, clock.today())
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="open-invoices.csv"'},
    )


# ---------- Promise analytics ----------

@router.get("/businesses/{business_id}/analytics/promises", response_model=list[PromiseAnalyticsOut])
async def promise_analytics(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    """Promise outcomes per currency. Amounts stay in minor units and are never mixed across currencies."""
    rows = (
        await session.execute(
            select(
                Invoice.currency,
                PromiseToPay.status,
                func.count(PromiseToPay.id),
                func.coalesce(func.sum(PromiseToPay.promised_minor), 0),
            )
            .join(Invoice, Invoice.id == PromiseToPay.invoice_id)
            .where(PromiseToPay.business_id == business_id)
            .group_by(Invoice.currency, PromiseToPay.status)
        )
    ).all()

    collected = dict(
        (
            await session.execute(
                select(Payment.currency, func.coalesce(func.sum(Payment.amount_minor), 0))
                .where(Payment.business_id == business_id)
                .group_by(Payment.currency)
            )
        ).all()
    )

    summary: dict[str, dict[str, int]] = {}
    for currency, promise_status, count, amount in rows:
        bucket = summary.setdefault(
            currency,
            {
                "promises_made": 0, "pending": 0, "fulfilled": 0, "partially_fulfilled": 0,
                "missed": 0, "cancelled": 0, "amount_promised_minor": 0, "amount_fulfilled_minor": 0,
            },
        )
        bucket[promise_status] += int(count)
        bucket["promises_made"] += int(count)
        if promise_status != "cancelled":
            bucket["amount_promised_minor"] += int(amount)
        if promise_status == "fulfilled":
            bucket["amount_fulfilled_minor"] += int(amount)

    result = []
    for currency in sorted(summary):
        bucket = summary[currency]
        resolved = bucket["fulfilled"] + bucket["partially_fulfilled"] + bucket["missed"]
        result.append(
            PromiseAnalyticsOut(
                currency=currency,
                fulfilment_rate=round(bucket["fulfilled"] / resolved, 4) if resolved else None,
                amount_collected_minor=int(collected.get(currency, 0)),
                **bucket,
            )
        )
    return result

