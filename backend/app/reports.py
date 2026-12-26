import csv
import io
import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OPEN_STATUSES, Customer, Invoice
from app.money import format_amount

BUCKETS = ("current", "1-30", "31-60", "61-90", "90+")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def bucket_for(days_overdue: int) -> str:
    if days_overdue <= 0:
        return "current"
    if days_overdue <= 30:
        return "1-30"
    if days_overdue <= 60:
        return "31-60"
    if days_overdue <= 90:
        return "61-90"
    return "90+"


async def load_open_rows(session: AsyncSession, business_id: uuid.UUID) -> list[dict]:
    """Open invoices with a positive balance, as plain dictionaries."""
    result = await session.execute(
        select(
            Invoice.reference,
            Customer.name,
            Invoice.currency,
            Invoice.amount_minor,
            Invoice.paid_minor,
            Invoice.due_date,
            Invoice.status,
        )
        .join(Customer, Customer.id == Invoice.customer_id)
        .where(
            Invoice.business_id == business_id,
            Invoice.status.in_(OPEN_STATUSES),
            Customer.archived_at.is_(None),
            (Invoice.amount_minor - Invoice.paid_minor) > 0,
        )
        .order_by(Invoice.due_date, Invoice.reference)
    )
    return [
        {
            "reference": reference,
            "customer": customer,
            "currency": currency,
            "amount_minor": amount,
            "paid_minor": paid,
            "due_date": due,
            "status": status,
        }
        for reference, customer, currency, amount, paid, due, status in result.all()
    ]


def aging_summary(rows: list[dict], today: date) -> list[dict]:
    """Outstanding balance per currency split into aging buckets, in minor units."""
    totals: dict[str, dict[str, int]] = defaultdict(lambda: {bucket: 0 for bucket in BUCKETS})
    for row in rows:
        days = (today - row["due_date"]).days
        totals[row["currency"]][bucket_for(days)] += row["amount_minor"] - row["paid_minor"]
    return [{"currency": currency, "buckets": totals[currency]} for currency in sorted(totals)]


def _safe_cell(value: object) -> str:
    """Prefix values that spreadsheet apps would evaluate as formulas, so exports cannot run code."""
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def open_invoices_csv(rows: list[dict], today: date) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["reference", "customer", "currency", "amount", "paid", "balance", "due_date", "days_overdue", "status"]
    )
    for row in rows:
        currency = row["currency"]
        balance = row["amount_minor"] - row["paid_minor"]
        days_overdue = max((today - row["due_date"]).days, 0)
        writer.writerow(
            [
                _safe_cell(row["reference"]),
                _safe_cell(row["customer"]),
                currency,
                format_amount(row["amount_minor"], currency),
                format_amount(row["paid_minor"], currency),
                format_amount(balance, currency),
                row["due_date"].isoformat(),
                days_overdue,
                row["status"],
            ]
        )
    return buffer.getvalue()

