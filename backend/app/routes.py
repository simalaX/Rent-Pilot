import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.auth import current_user_id, require_membership
from app.db import get_session
from app.models import Business, BusinessMember, Customer, Invoice
from app.schemas import (
    BusinessCreate,
    BusinessOut,
    CurrencySummary,
    CustomerCreate,
    CustomerOut,
    InvoiceCreate,
    InvoiceOut,
)

router = APIRouter()

Limit = Query(default=50, ge=1, le=100)
Offset = Query(default=0, ge=0)


# ---------- Businesses ----------

@router.post("/businesses", response_model=BusinessOut, status_code=status.HTTP_201_CREATED)
async def create_business(
    body: BusinessCreate,
    user_id: str = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
):
    business = Business(name=body.name, default_currency=body.default_currency)
    session.add(business)
    await session.flush()
    session.add(BusinessMember(business_id=business.id, user_id=user_id, role="owner"))
    await session.commit()
    return business


@router.get("/businesses", response_model=list[BusinessOut])
async def list_businesses(
    user_id: str = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
    limit: int = Limit,
    offset: int = Offset,
):
    result = await session.scalars(
        select(Business)
        .join(BusinessMember, BusinessMember.business_id == Business.id)
        .where(BusinessMember.user_id == user_id)
        .order_by(Business.created_at)
        .limit(limit)
        .offset(offset)
    )
    return list(result)


# ---------- Customers ----------

@router.post(
    "/businesses/{business_id}/customers",
    response_model=CustomerOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_customer(
    body: CustomerCreate,
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    customer = Customer(
        business_id=business_id,
        name=body.name,
        email=str(body.email) if body.email else None,
        country=body.country,
    )
    session.add(customer)
    await session.commit()
    return customer


@router.get("/businesses/{business_id}/customers", response_model=list[CustomerOut])
async def list_customers(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
    limit: int = Limit,
    offset: int = Offset,
):
    result = await session.scalars(
        select(Customer)
        .where(Customer.business_id == business_id)
        .order_by(Customer.name)
        .limit(limit)
        .offset(offset)
    )
    return list(result)


# ---------- Invoices ----------

@router.post(
    "/businesses/{business_id}/invoices",
    response_model=InvoiceOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_invoice(
    body: InvoiceCreate,
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    # The customer must belong to the same business; otherwise cross-tenant links are possible.
    customer = await session.scalar(
        select(Customer).where(
            Customer.id == body.customer_id,
            Customer.business_id == business_id,
        )
    )
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    invoice = Invoice(
        business_id=business_id,
        customer_id=body.customer_id,
        reference=body.reference,
        currency=body.currency,
        amount_minor=body.amount_minor,
        paid_minor=0,
        due_date=body.due_date,
        status="draft",
    )
    session.add(invoice)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Invoice reference already exists")
    return invoice


@router.get("/businesses/{business_id}/invoices", response_model=list[InvoiceOut])
async def list_invoices(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
    limit: int = Limit,
    offset: int = Offset,
):
    result = await session.scalars(
        select(Invoice)
        .where(Invoice.business_id == business_id)
        .order_by(Invoice.due_date, Invoice.reference)
        .limit(limit)
        .offset(offset)
    )
    return list(result)


@router.post(
    "/businesses/{business_id}/invoices/{invoice_id}/send",
    response_model=InvoiceOut,
)
async def send_invoice(
    invoice_id: uuid.UUID,
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    invoice = await session.scalar(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.business_id == business_id)
    )
    if invoice is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invoice not found")
    if invoice.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only draft invoices can be sent")
    invoice.status = "sent"
    await session.commit()
    return invoice


@router.get(
    "/businesses/{business_id}/invoices/summary",
    response_model=list[CurrencySummary],
)
async def invoice_summary(
    business_id: uuid.UUID = Depends(require_membership),
    session: AsyncSession = Depends(get_session),
):
    """Outstanding and overdue balances per currency, computed from stored invoices only.

    Draft and void invoices are excluded. Only the remaining balance counts,
    so partially paid invoices contribute what is still owed.
    """
    today: date = clock.today()
    balance = Invoice.amount_minor - Invoice.paid_minor
    rows = await session.execute(
        select(
            Invoice.currency,
            func.sum(balance).label("outstanding"),
            func.sum(case((Invoice.due_date < today, balance), else_=0)).label("overdue"),
            func.count(Invoice.id).label("open_invoices"),
        )
        .where(
            Invoice.business_id == business_id,
            Invoice.status.notin_(["draft", "void"]),
            balance > 0,
        )
        .group_by(Invoice.currency)
        .order_by(Invoice.currency)
    )
    return [
        CurrencySummary(
            currency=currency,
            outstanding_minor=int(outstanding or 0),
            overdue_minor=int(overdue or 0),
            open_invoices=int(open_invoices),
        )
        for currency, outstanding, overdue, open_invoices in rows.all()
    ]
