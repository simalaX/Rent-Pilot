import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.access import OWNER_OR_MANAGER
from app.config import settings
from app.db import get_session
from app.lookups import get_invoice_or_404
from app.models import Business, Customer, Invoice, utcnow
from app.schemas import PublicInvoiceOut, ShareLinkOut, ShareLookup
from app.tokens import hash_token, new_token

router = APIRouter()

SHARE_PURPOSE = "invoice-share"
SHARE_LINK_DAYS = 30
INVALID_LINK = "This payment link is invalid or has expired"


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


@router.post(
    "/businesses/{business_id}/invoices/{invoice_id}/share",
    response_model=ShareLinkOut,
)
async def create_share_link(
    invoice_id: uuid.UUID,
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
    session: AsyncSession = Depends(get_session),
):
    """Create a new payment link for an invoice. Any earlier link for it stops working."""
    invoice = await get_invoice_or_404(session, business_id, invoice_id)
    if invoice.status == "void":
        raise HTTPException(status.HTTP_409_CONFLICT, "Void invoices cannot be shared")

    customer = await session.get(Customer, invoice.customer_id)
    if customer is None or customer.archived_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This tenant has been removed")

    if invoice.status == "draft":
        invoice.status = "sent"

    token = new_token()
    invoice.share_token_hash = hash_token(SHARE_PURPOSE, token)
    invoice.share_expires_at = utcnow() + timedelta(days=SHARE_LINK_DAYS)
    await session.commit()

    return ShareLinkOut(
        share_url=f"{settings.frontend_url}/pay?t={token}",
        expires_at=invoice.share_expires_at,
        customer_name=customer.name,
        customer_phone=customer.phone,
        account_code=customer.account_code,
        reference=invoice.reference,
        balance_minor=invoice.balance_minor,
        currency=invoice.currency,
    )


@router.post("/public/invoices/lookup", response_model=PublicInvoiceOut)
async def lookup_shared_invoice(
    body: ShareLookup,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    """Public, unauthenticated. The token travels in the request body so it stays out of server access logs."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"

    row = (
        await session.execute(
            select(Invoice, Business, Customer)
            .join(Business, Business.id == Invoice.business_id)
            .join(Customer, Customer.id == Invoice.customer_id)
            .where(Invoice.share_token_hash == hash_token(SHARE_PURPOSE, body.token))
        )
    ).first()

    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INVALID_LINK)
    invoice, business, customer = row

    if invoice.status == "void" or customer.archived_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INVALID_LINK)
    if invoice.share_expires_at is None or _aware(invoice.share_expires_at) <= utcnow():
        raise HTTPException(status.HTTP_404_NOT_FOUND, INVALID_LINK)

    return PublicInvoiceOut(
        business_name=business.name,
        payment_account_name=business.payment_account_name,
        paybill_number=business.paybill_number,
        till_number=business.till_number,
        account_code=customer.account_code,
        reference=invoice.reference,
        currency=invoice.currency,
        amount_minor=invoice.amount_minor,
        paid_minor=invoice.paid_minor,
        balance_minor=invoice.balance_minor,
        due_date=invoice.due_date,
        status=invoice.status,
    )
