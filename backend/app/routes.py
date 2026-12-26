import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import clock
from app.access import OWNER_OR_MANAGER
from app.auth import current_user_id
from app.db import get_session
from app.models import OPEN_STATUSES, Business, BusinessMember, Customer, Invoice, utcnow
from app.normalize import make_account_code
from app.rent import InvalidBillingPeriod, generate_rent_charges
from app.schemas import (
    BillingRunCreate,
    BillingRunOut,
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


async def _new_account_code(session: AsyncSession, business_id: uuid.UUID, unit_label: str) -> str:
    for _ in range(10):
        code = make_account_code(unit_label)
        taken = await session.scalar(
            select(Customer.id).where(Customer.business_id == business_id, Customer.account_code == code)
        )
        if taken is None:
            return code
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Could not allocate an account code, please try again")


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
    return BusinessOut(
        id=business.id,
        name=business.name,
        default_currency=business.default_currency,
        role="owner",
    )


@router.get("/businesses", response_model=list[BusinessOut])
async def list_businesses(
    user_id: str = Depends(current_user_id),
    session: AsyncSession = Depends(get_session),
    limit: int = Limit,
    offset: int = Offset,
):
    rows = (
        await session.execute(
            select(Business, BusinessMember.role)
            .join(BusinessMember, BusinessMember.business_id == Business.id)
            .where(BusinessMember.user_id == user_id)
            .order_by(Business.created_at)
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return [
        BusinessOut(id=b.id, name=b.name, default_currency=b.default_currency, role=role)
        for b, role in rows
    ]


# ---------- Tenants ----------

@router.post(
    "/businesses/{business_id}/customers",
    response_model=CustomerOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_customer(
    body: CustomerCreate,
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
    session: AsyncSession = Depends(get_session),
):
    account_code = await _new_account_code(session, business_id, body.unit_label)
    customer = Customer(
        business_id=business_id,
        name=body.name.strip(),
        phone=body.phone,
        email=str(body.email) if body.email else None,
        country=body.country,
        unit_label=body.unit_label.strip(),
        account_code=account_code,
        deposit_minor=body.deposit_minor,
        monthly_rent_minor=body.monthly_rent_minor,
        rent_currency=body.rent_currency,
        rent_due_day=body.rent_due_day,
    )
    session.add(customer)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Could not save the tenant, please try again")
    return customer


@router.get("/businesses/{business_id}/customers", response_model=list[CustomerOut])
async def list_customers(
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
    session: AsyncSession = Depends(get_session),
    limit: int = Limit,
    offset: int = Offset,
):
    result = await session.scalars(
        select(Customer)
        .where(Customer.business_id == business_id, Customer.archived_at.is_(None))
        .order_by(Customer.name)
        .limit(limit)
        .offset(offset)
    )
    return list(result)


@router.delete("/businesses/{business_id}/customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_customer(
    customer_id: uuid.UUID,
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
    session: AsyncSession = Depends(get_session),
):
    """Archive a tenant. Their invoices and payments stay in the records; they simply stop appearing as active.

    Refused while money is still owed, so no balance is hidden by removing its tenant.
    """
    customer = await session.scalar(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.business_id == business_id,
            Customer.archived_at.is_(None),
        )
    )
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")

    owed = await session.scalar(
        select(func.coalesce(func.sum(Invoice.amount_minor - Invoice.paid_minor), 0)).where(
            Invoice.customer_id == customer.id,
            Invoice.status.in_(OPEN_STATUSES),
        )
    )
    if int(owed or 0) > 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This tenant still owes money. Record the payment or void the invoices first.",
        )

    customer.archived_at = utcnow()
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Invoices ----------

@router.post(
    "/businesses/{business_id}/invoices",
    response_model=InvoiceOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_invoice(
    body: InvoiceCreate,
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
    session: AsyncSession = Depends(get_session),
):
    # The tenant must belong to this business and must not be archived.
    customer = await session.scalar(
        select(Customer).where(
            Customer.id == body.customer_id,
            Customer.business_id == business_id,
            Customer.archived_at.is_(None),
        )
    )
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tenant not found")

    invoice = Invoice(
        business_id=business_id,
        customer_id=body.customer_id,
        reference=body.reference,
        currency=body.currency,
        amount_minor=body.amount_minor,
        paid_minor=0,
        due_date=body.due_date,
        status="draft",
        charge_type=body.charge_type,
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
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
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
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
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
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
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


# ---------- Rent billing ----------

@router.post(
    "/businesses/{business_id}/billing-runs",
    response_model=BillingRunOut,
)
async def run_rent_billing(
    body: BillingRunCreate,
    business_id: uuid.UUID = Depends(OWNER_OR_MANAGER),
    session: AsyncSession = Depends(get_session),
):
    """Create this month's rent charges for active tenants with a rent account. Safe to repeat."""
    try:
        result = await generate_rent_charges(session, business_id=business_id, billing_period=body.billing_period)
        await session.commit()
    except InvalidBillingPeriod as exc:
        await session.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Rent for this period is already being billed. Try again.")
    return BillingRunOut(
        billing_period=result.billing_period,
        created=result.created,
        skipped_existing=result.skipped_existing,
        skipped_without_rent_account=result.skipped_without_rent_account,
    )
