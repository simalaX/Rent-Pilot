import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.normalize import normalize_payment_number, normalize_phone

CURRENCY_PATTERN = r"^[A-Z]{3}$"
BILLING_PERIOD_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
# Rent is created by the billing run only, so it cannot be added by hand and duplicated.
MANUAL_CHARGE_PATTERN = r"^(general|deposit)$"


class BusinessCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    default_currency: str = Field(default="KES", pattern=CURRENCY_PATTERN)


class BusinessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    default_currency: str
    role: str | None = None


class PaymentSettingsIn(BaseModel):
    paybill_number: str | None = Field(default=None, max_length=10)
    till_number: str | None = Field(default=None, max_length=10)
    payment_account_name: str | None = Field(default=None, max_length=100)

    @field_validator("paybill_number", "till_number")
    @classmethod
    def _payment_number(cls, value: str | None) -> str | None:
        return normalize_payment_number(value)

    @field_validator("payment_account_name")
    @classmethod
    def _account_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class PaymentSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    paybill_number: str | None
    till_number: str | None
    payment_account_name: str | None


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=7, max_length=20)
    email: EmailStr | None = None
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    unit_label: str = Field(min_length=1, max_length=64)  # house number
    deposit_minor: int | None = Field(default=None, ge=0)
    monthly_rent_minor: int | None = Field(default=None, gt=0)
    rent_currency: str | None = Field(default=None, pattern=CURRENCY_PATTERN)
    rent_due_day: int | None = Field(default=None, ge=1, le=31)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalize_phone(value)

    @model_validator(mode="after")
    def _rent_is_complete(self) -> "CustomerCreate":
        rent_fields = (self.monthly_rent_minor, self.rent_currency, self.rent_due_day)
        if any(v is not None for v in rent_fields) and any(v is None for v in rent_fields):
            raise ValueError("Rent needs an amount, a currency and a due day together")
        return self


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    country: str | None
    unit_label: str | None
    account_code: str | None
    deposit_minor: int | None
    monthly_rent_minor: int | None
    rent_currency: str | None
    rent_due_day: int | None


class InvoiceCreate(BaseModel):
    customer_id: uuid.UUID
    reference: str = Field(min_length=1, max_length=64)
    currency: str = Field(pattern=CURRENCY_PATTERN)
    # Strict integer: floats such as 10.5 are rejected so money never passes through binary floats.
    amount_minor: int = Field(gt=0)
    due_date: date
    charge_type: str = Field(default="general", pattern=MANUAL_CHARGE_PATTERN)


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    reference: str
    currency: str
    amount_minor: int
    paid_minor: int
    balance_minor: int
    due_date: date
    status: str
    charge_type: str
    billing_period: str | None


class BillingRunCreate(BaseModel):
    billing_period: str = Field(pattern=BILLING_PERIOD_PATTERN)


class BillingRunOut(BaseModel):
    billing_period: str
    created: int
    skipped_existing: int
    skipped_without_rent_account: int


class CurrencySummary(BaseModel):
    currency: str
    outstanding_minor: int
    overdue_minor: int
    open_invoices: int


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: str
    email: str
    name: str | None
    role: str


class InviteCreate(BaseModel):
    email: EmailStr


class InviteOut(BaseModel):
    email: str
    role: str
    expires_at: datetime
    invite_url: str  # shown once; only its hash is stored


class InviteAccept(BaseModel):
    token: str = Field(min_length=32, max_length=128)


class InviteAcceptOut(BaseModel):
    business_id: uuid.UUID
    role: str


class ShareLinkOut(BaseModel):
    share_url: str
    expires_at: datetime
    customer_name: str
    customer_phone: str | None
    account_code: str | None
    reference: str
    balance_minor: int
    currency: str


class ShareLookup(BaseModel):
    token: str = Field(min_length=32, max_length=128)


class PublicInvoiceOut(BaseModel):
    """What a tenant may see through a payment link. No phone, email, other invoices or internal IDs."""

    business_name: str
    payment_account_name: str | None
    paybill_number: str | None
    till_number: str | None
    account_code: str | None
    reference: str
    currency: str
    amount_minor: int
    paid_minor: int
    balance_minor: int
    due_date: date
    status: str
