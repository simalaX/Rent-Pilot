import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CURRENCY_PATTERN = r"^[A-Z]{3}$"
BILLING_PERIOD_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
CHARGE_TYPE_PATTERN = r"^(general|rent)$"


class BusinessCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    default_currency: str = Field(default="KES", pattern=CURRENCY_PATTERN)


class BusinessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    default_currency: str


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    unit_label: str | None = Field(default=None, max_length=64)
    # Setting all three rent fields creates a rent account that is billed each month.
    monthly_rent_minor: int | None = Field(default=None, gt=0)
    rent_currency: str | None = Field(default=None, pattern=CURRENCY_PATTERN)
    rent_due_day: int | None = Field(default=None, ge=1, le=31)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str | None
    country: str | None
    unit_label: str | None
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
    charge_type: str = Field(default="general", pattern=CHARGE_TYPE_PATTERN)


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