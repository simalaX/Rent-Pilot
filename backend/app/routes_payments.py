import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_user_id, require_membership
from app.db import get_session
from app.lookups import get_invoice_or_404
from app.models import Invoice, Payment, PaymentEvent
from app.payments.providers import InvalidEvent, ParsedEvent, get_provider
from app.payments.service import PaymentRejected, apply_payment
from app.schemas import CURRENCY_PATTERN

router = APIRouter()


class ManualPaymentCreate(BaseModel):
    amount_minor: int = Field(gt=0)
    currency: str = Field(pattern=CURRENCY_PATTERN)
    # The provider's own transaction code, e.g. an M-Pesa receipt. Unique, so it cannot be recorded twice.
    reference: str = Field(min_length=3, max_length=128)
    note: str | None = Field(default=None, max_length=500)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_id: uuid.UUID
    provider: str
    provider_reference: str
    amount_minor: int
    currency: str
    source: str
    received_at: datetime


@router.post(
    "/businesses/{business_id}/invoices/{invoice_id}/payments/manual",
    response_model=PaymentOut,
    status_code=status.HTTP_201_CREATED,
)
async def record_manual_payment(
    invoice_id: uuid.UUID,
    body: ManualPaymentCreate,
    business_id: uuid.UUID = Depends(require_membership),
    user_id: str = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
):
    """Record a payment a business user has confirmed in their own bank or M-Pesa account."""
    invoice = await get_invoice_or_404(session, business_id, invoice_id)
    try:
        payment = await apply_payment(
            session,
            invoice=invoice,
            amount_minor=body.amount_minor,
            currency=body.currency,
            provider="manual",
            provider_reference=body.reference.strip(),
            source="manual",
            recorded_by=user_id,
            note=body.note,
        )
        await session.commit()
    except PaymentRejected as exc:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"Payment rejected: {exc.reason}")
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This payment reference has already been recorded")
    return payment


@router.get("/businesses/{business_id}/payments", response_model=list[PaymentOut])
async def list_payments(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    result = await session.scalars(
        select(Payment)
        .where(Payment.business_id == business_id)
        .order_by(Payment.received_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result)


@router.post("/webhooks/{provider}")
async def payment_webhook(
    provider: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Receive a provider webhook. Authenticity is checked against the raw body before anything is parsed or applied.

    Responses: 200 for handled events (including duplicates and rejections we recorded), 401 for bad
    signatures, 400 for malformed payloads, 503 when the provider secret is not configured.
    """
    adapter = get_provider(provider)
    if adapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown payment provider")
    if not adapter.is_configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Webhook verification is not configured")

    body = await request.body()
    if not adapter.verify_signature(body, request.headers):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid webhook signature")

    try:
        event = adapter.parse_event(body)
    except InvalidEvent as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))

    already_seen = await session.scalar(
        select(PaymentEvent.id).where(PaymentEvent.provider == provider, PaymentEvent.event_id == event.event_id)
    )
    if already_seen is not None:
        return {"status": "duplicate"}

    record = PaymentEvent(provider=provider, event_id=event.event_id, event_type=event.event_type, result="received")
    session.add(record)
    try:
        record.result = await _process_event(session, provider, event)
        await session.commit()
    except IntegrityError:
        # A concurrent delivery of the same event or payment reference won the race. Its result stands.
        await session.rollback()
        return {"status": "duplicate"}
    return {"status": record.result}


async def _process_event(session: AsyncSession, provider: str, event: ParsedEvent) -> str:
    if event.event_type != "charge.success":
        return "ignored"
    if not event.provider_reference or event.amount_minor is None or not event.currency:
        return "rejected:incomplete_data"

    try:
        invoice_id = uuid.UUID(str(event.invoice_id))
        business_id = uuid.UUID(str(event.business_id))
    except ValueError:
        return "rejected:unknown_invoice"

    invoice = await session.get(Invoice, invoice_id)
    if invoice is None or invoice.business_id != business_id:
        return "rejected:unknown_invoice"

    already_recorded = await session.scalar(
        select(Payment.id).where(
            Payment.provider == provider,
            Payment.provider_reference == event.provider_reference,
        )
    )
    if already_recorded is not None:
        return "duplicate_reference"

    try:
        await apply_payment(
            session,
            invoice=invoice,
            amount_minor=event.amount_minor,
            currency=event.currency,
            provider=provider,
            provider_reference=event.provider_reference,
            source="webhook",
        )
    except PaymentRejected as exc:
        return f"rejected:{exc.reason}"
    return "applied"
