from app.models import OPEN_STATUSES, Invoice, Payment
from app.promises import settle_promises_for_invoice


class PaymentRejected(Exception):
    """A business rule refused the payment. Nothing has been changed when this is raised."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


async def apply_payment(
    session,
    *,
    invoice: Invoice,
    amount_minor: int,
    currency: str,
    provider: str,
    provider_reference: str,
    source: str,
    recorded_by: str | None = None,
    note: str | None = None,
) -> Payment:
    """Record a confirmed payment and update the invoice in the caller's transaction.

    The caller commits. Validation runs before any state change, so a rejected call leaves
    the session untouched. Duplicate provider references raise IntegrityError on flush and
    the caller must roll back.
    """
    if invoice.status not in OPEN_STATUSES:
        raise PaymentRejected("invoice_not_payable")
    if currency != invoice.currency:
        raise PaymentRejected("currency_mismatch")
    if amount_minor <= 0:
        raise PaymentRejected("invalid_amount")
    if amount_minor > invoice.balance_minor:
        raise PaymentRejected("exceeds_balance")

    payment = Payment(
        business_id=invoice.business_id,
        invoice_id=invoice.id,
        provider=provider,
        provider_reference=provider_reference,
        amount_minor=amount_minor,
        currency=currency,
        source=source,
        recorded_by=recorded_by,
        note=note,
    )
    session.add(payment)
    invoice.paid_minor += amount_minor
    invoice.status = "paid" if invoice.balance_minor == 0 else "partially_paid"
    await session.flush()

    # A promise is fulfilled only by money actually received after it was made.
    await settle_promises_for_invoice(session, invoice.id)
    return payment
