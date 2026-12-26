"""Rules-based collection priority. The output is a set of explicit rules, not a prediction of whether a customer will pay.

Rules, from most to least severe:
- More than 90 days overdue: critical.
- 61 to 90 days overdue: high.
- 31 to 60 days overdue: medium.
- A promise to pay on this invoice was missed: high.
- The customer has missed two or more promises across invoices: medium.

A business user can override the priority; the override and its reason are shown alongside the rules.
"""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OPEN_STATUSES, Customer, Invoice, PromiseToPay

PRIORITY_LEVELS = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Assessment:
    priority: str
    reasons: tuple[str, ...]


def assess(
    *,
    days_overdue: int,
    open_missed_promises: int,
    customer_missed_promises: int,
    override: str | None = None,
    override_reason: str | None = None,
) -> Assessment:
    level = "low"
    reasons: list[str] = []

    def raise_to(target: str, reason: str) -> None:
        nonlocal level
        reasons.append(reason)
        if PRIORITY_LEVELS.index(target) > PRIORITY_LEVELS.index(level):
            level = target

    if days_overdue > 90:
        raise_to("critical", f"{days_overdue} days overdue (more than 90)")
    elif days_overdue > 60:
        raise_to("high", f"{days_overdue} days overdue (61 to 90)")
    elif days_overdue > 30:
        raise_to("medium", f"{days_overdue} days overdue (31 to 60)")
    elif days_overdue > 0:
        reasons.append(f"{days_overdue} day(s) overdue (1 to 30)")

    if open_missed_promises > 0:
        raise_to("high", "a promise to pay on this invoice was missed")
    if customer_missed_promises >= 2:
        raise_to("medium", f"customer has missed {customer_missed_promises} promises to pay")

    if override is not None:
        level = override
        note = f"manual override to {override}"
        if override_reason:
            note += f": {override_reason}"
        reasons.append(note)

    return Assessment(priority=level, reasons=tuple(reasons))


async def build_queue(session: AsyncSession, business_id: uuid.UUID, today: date) -> list[dict]:
    """Open invoices ordered by priority, then days overdue, then balance."""
    rows = (
        await session.execute(
            select(Invoice, Customer.name)
            .join(Customer, Customer.id == Invoice.customer_id)
            .where(
                Invoice.business_id == business_id,
                Invoice.status.in_(OPEN_STATUSES),
                Customer.archived_at.is_(None),
                (Invoice.amount_minor - Invoice.paid_minor) > 0,
            )
        )
    ).all()

    missed_by_invoice = dict(
        (
            await session.execute(
                select(PromiseToPay.invoice_id, func.count(PromiseToPay.id))
                .where(PromiseToPay.business_id == business_id, PromiseToPay.status == "missed")
                .group_by(PromiseToPay.invoice_id)
            )
        ).all()
    )
    missed_by_customer = dict(
        (
            await session.execute(
                select(Invoice.customer_id, func.count(PromiseToPay.id))
                .join(Invoice, Invoice.id == PromiseToPay.invoice_id)
                .where(PromiseToPay.business_id == business_id, PromiseToPay.status == "missed")
                .group_by(Invoice.customer_id)
            )
        ).all()
    )

    items = []
    for invoice, customer_name in rows:
        days = (today - invoice.due_date).days
        assessment = assess(
            days_overdue=days,
            open_missed_promises=int(missed_by_invoice.get(invoice.id, 0)),
            customer_missed_promises=int(missed_by_customer.get(invoice.customer_id, 0)),
            override=invoice.priority_override,
            override_reason=invoice.priority_override_reason,
        )
        items.append(
            {
                "invoice_id": invoice.id,
                "reference": invoice.reference,
                "customer_name": customer_name,
                "currency": invoice.currency,
                "balance_minor": invoice.balance_minor,
                "due_date": invoice.due_date,
                "days_overdue": max(days, 0),
                "priority": assessment.priority,
                "reasons": list(assessment.reasons),
            }
        )

    items.sort(
        key=lambda item: (
            -PRIORITY_LEVELS.index(item["priority"]),
            -item["days_overdue"],
            -item["balance_minor"],
        )
    )
    return items

