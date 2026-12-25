"""rent ledger foundation: rent fields on customers, charge type and billing period on invoices

Revision ID: 7f3b2d9a1e4c
Revises: c13a8e74d2f1
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7f3b2d9a1e4c"
down_revision: Union[str, None] = "c13a8e74d2f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RENT_PERIOD_WHERE = "charge_type = 'rent' AND billing_period IS NOT NULL"


def _is_postgres() -> bool:
    # SQLite cannot add table-level CHECK constraints to an existing table, so those are applied on PostgreSQL only.
    # The service layer still validates the same rules on SQLite.
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    op.add_column("customers", sa.Column("unit_label", sa.String(length=64), nullable=True))
    op.add_column("customers", sa.Column("monthly_rent_minor", sa.Integer(), nullable=True))
    op.add_column("customers", sa.Column("rent_currency", sa.String(length=3), nullable=True))
    op.add_column("customers", sa.Column("rent_due_day", sa.Integer(), nullable=True))

    op.add_column(
        "invoices",
        sa.Column("charge_type", sa.String(length=20), nullable=False, server_default="general"),
    )
    op.add_column("invoices", sa.Column("billing_period", sa.String(length=7), nullable=True))

    op.create_index(
        "uq_invoice_rent_period",
        "invoices",
        ["business_id", "customer_id", "charge_type", "billing_period"],
        unique=True,
        sqlite_where=sa.text(RENT_PERIOD_WHERE),
        postgresql_where=sa.text(RENT_PERIOD_WHERE),
    )

    if _is_postgres():
        op.create_check_constraint(
            "ck_customer_rent_positive",
            "customers",
            "monthly_rent_minor IS NULL OR monthly_rent_minor > 0",
        )
        op.create_check_constraint(
            "ck_customer_rent_due_day",
            "customers",
            "rent_due_day IS NULL OR rent_due_day BETWEEN 1 AND 31",
        )
        op.create_check_constraint(
            "ck_invoice_paid_within_amount",
            "invoices",
            "paid_minor <= amount_minor",
        )


def downgrade() -> None:
    if _is_postgres():
        op.drop_constraint("ck_invoice_paid_within_amount", "invoices", type_="check")
        op.drop_constraint("ck_customer_rent_due_day", "customers", type_="check")
        op.drop_constraint("ck_customer_rent_positive", "customers", type_="check")

    op.drop_index("uq_invoice_rent_period", table_name="invoices")
    op.drop_column("invoices", "billing_period")
    op.drop_column("invoices", "charge_type")
    op.drop_column("customers", "rent_due_day")
    op.drop_column("customers", "rent_currency")
    op.drop_column("customers", "monthly_rent_minor")
    op.drop_column("customers", "unit_label")