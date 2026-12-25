import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# Invoice statuses that count as open receivables and accept payments.
OPEN_STATUSES = ("sent", "partially_paid")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    default_currency: Mapped[str] = mapped_column(String(3), default="KES")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BusinessMember(Base):
    __tablename__ = "business_members"
    __table_args__ = (UniqueConstraint("business_id", "user_id", name="uq_member_business_user"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(20), default="owner")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(256), nullable=True)
    google_subject: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Customer(Base):
    """A tenant or customer. When the rent fields are set, the customer has a rent account and is billed monthly."""

    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint(
            "monthly_rent_minor IS NULL OR monthly_rent_minor > 0",
            name="ck_customer_rent_positive",
        ),
        CheckConstraint(
            "rent_due_day IS NULL OR rent_due_day BETWEEN 1 AND 31",
            name="ck_customer_rent_due_day",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    country: Mapped[str | None] = mapped_column(String(2), nullable=True)
    unit_label: Mapped[str | None] = mapped_column(String(64), nullable=True)  # e.g. "A12"
    monthly_rent_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rent_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    rent_due_day: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-31, clamped to month length
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# Rent charges are invoices with charge_type "rent" and a billing_period. This predicate scopes the
# one-charge-per-tenant-per-month rule to rent only, so other charge types are unaffected.
RENT_PERIOD_WHERE = "charge_type = 'rent' AND billing_period IS NOT NULL"


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("business_id", "reference", name="uq_invoice_business_reference"),
        CheckConstraint("amount_minor > 0", name="ck_invoice_amount_positive"),
        CheckConstraint("paid_minor >= 0", name="ck_invoice_paid_nonnegative"),
        CheckConstraint("paid_minor <= amount_minor", name="ck_invoice_paid_within_amount"),
        Index(
            "uq_invoice_rent_period",
            "business_id",
            "customer_id",
            "charge_type",
            "billing_period",
            unique=True,
            sqlite_where=text(RENT_PERIOD_WHERE),
            postgresql_where=text(RENT_PERIOD_WHERE),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    reference: Mapped[str] = mapped_column(String(64))
    currency: Mapped[str] = mapped_column(String(3))  # ISO 4217
    amount_minor: Mapped[int] = mapped_column(Integer)  # minor units, never floats
    paid_minor: Mapped[int] = mapped_column(Integer, default=0)
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    # "general" for ad-hoc invoices, "rent" for monthly rent charges.
    charge_type: Mapped[str] = mapped_column(String(20), default="general", server_default="general")
    billing_period: Mapped[str | None] = mapped_column(String(7), nullable=True)  # "YYYY-MM"
    # Manual collection priority set by a business user; null means the rules decide.
    priority_override: Mapped[str | None] = mapped_column(String(10), nullable=True)
    priority_override_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    @property
    def balance_minor(self) -> int:
        return self.amount_minor - self.paid_minor


class Payment(Base):
    """A confirmed payment against an invoice. Created only by verified webhooks or authorised manual entry."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("provider", "provider_reference", name="uq_payment_provider_reference"),
        CheckConstraint("amount_minor > 0", name="ck_payment_amount_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="RESTRICT"), index=True
    )
    provider: Mapped[str] = mapped_column(String(40))  # "paystack", "manual", ...
    provider_reference: Mapped[str] = mapped_column(String(128))
    amount_minor: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    source: Mapped[str] = mapped_column(String(20))  # "webhook" or "manual"
    recorded_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PaymentEvent(Base):
    """Every processed provider webhook event. Unique per provider and event id, so redelivery is idempotent."""

    __tablename__ = "payment_events"
    __table_args__ = (UniqueConstraint("provider", "event_id", name="uq_payment_event"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(40))
    event_id: Mapped[str] = mapped_column(String(128))
    event_type: Mapped[str] = mapped_column(String(80))
    # applied | ignored | duplicate_reference | rejected:<reason>
    result: Mapped[str] = mapped_column(String(120))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PromiseToPay(Base):
    """A customer's promise to pay. A promise is never a payment; its status follows recorded payments and sweeps."""

    __tablename__ = "promises_to_pay"
    __table_args__ = (CheckConstraint("promised_minor > 0", name="ck_promise_amount_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="RESTRICT"), index=True
    )
    promised_minor: Mapped[int] = mapped_column(Integer)
    promised_date: Mapped[date] = mapped_column(Date)
    # pending | fulfilled | partially_fulfilled | missed | cancelled
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)