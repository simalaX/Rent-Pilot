"""Rent ledger: monthly rent charges for tenants who have a rent account.

A rent charge is an Invoice with charge_type "rent" and a billing_period such as "2027-01".
The partial unique index on invoices stops the same tenant being billed twice for one month.
This module only creates charges. Payments still go through app.payments.service.apply_payment.

Callers commit. If two billing runs race, the second one fails with IntegrityError on the unique index;
the caller should roll back and report that the period was already billed.
"""

import calendar
import re
import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Customer, Invoice

RENT = "rent"
_PERIOD = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")


class InvalidBillingPeriod(ValueError):
    pass


@dataclass(frozen=True)
class BillingResult:
    billing_period: str
    created: int
    skipped_existing: int
    skipped_without_rent_account: int


def parse_billing_period(period: str) -> tuple[int, int]:
    match = _PERIOD.fullmatch(period)
    if match is None:
        raise InvalidBillingPeriod("billing_period must look like 2027-01")
    return int(match.group(1)), int(match.group(2))


def rent_due_date(year: int, month: int, due_day: int) -> date:
    """Clamp the due day to the month's length, so due day 31 becomes the 28th, 29th or 30th where needed."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(due_day, last_day))


def rent_reference(billing_period: str, customer_id: uuid.UUID) -> str:
    # 5 + 7 + 1 + 36 = 49 characters, within the 64-character reference column.
    return f"RENT-{billing_period}-{customer_id}"


async def generate_rent_charges(
    session: AsyncSession,
    *,
    business_id: uuid.UUID,
    billing_period: str,
) -> BillingResult:
    """Create one rent charge per tenant with a complete rent account for the given month.

    Tenants who already have a rent charge for that period are skipped, so the run is safe to repeat.
    Charges start as "sent" because rent is an obligation the moment it is billed.
    """
    year, month = parse_billing_period(billing_period)

    customers = (
        await session.scalars(select(Customer).where(Customer.business_id == business_id, Customer.archived_at.is_(None)))
    ).all()

    already_billed = set(
        await session.scalars(
            select(Invoice.customer_id).where(
                Invoice.business_id == business_id,
                Invoice.charge_type == RENT,
                Invoice.billing_period == billing_period,
            )
        )
    )

    created = 0
    skipped_existing = 0
    skipped_without_rent_account = 0

    for customer in customers:
        if customer.monthly_rent_minor is None or customer.rent_currency is None or customer.rent_due_day is None:
            skipped_without_rent_account += 1
            continue
        if customer.id in already_billed:
            skipped_existing += 1
            continue

        session.add(
            Invoice(
                business_id=business_id,
                customer_id=customer.id,
                reference=rent_reference(billing_period, customer.id),
                currency=customer.rent_currency,
                amount_minor=customer.monthly_rent_minor,
                paid_minor=0,
                due_date=rent_due_date(year, month, customer.rent_due_day),
                status="sent",
                charge_type=RENT,
                billing_period=billing_period,
            )
        )
        created += 1

    await session.flush()
    return BillingResult(
        billing_period=billing_period,
        created=created,
        skipped_existing=skipped_existing,
        skipped_without_rent_account=skipped_without_rent_account,
    )
