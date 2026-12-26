"""tenant contact details, house numbers, deposits, archiving, team invites and invoice share links

Revision ID: a9d4c1e7b2f0
Revises: 7f3b2d9a1e4c
Create Date: 2026-12-26

"""
import re
import secrets
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "a9d4c1e7b2f0"
down_revision: Union[str, None] = "7f3b2d9a1e4c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _backfill_account_codes() -> None:
    """Give every existing tenant a unique account code, so the unique index can be created."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id, business_id, unit_label FROM customers ORDER BY created_at")
    ).fetchall()
    used: dict[str, set[str]] = {}
    for customer_id, business_id, unit_label in rows:
        prefix = re.sub(r"[^A-Za-z0-9]", "", unit_label or "").upper()[:8] or "T"
        taken = used.setdefault(str(business_id), set())
        code = f"{prefix}-{secrets.randbelow(10000):04d}"
        while code in taken:
            code = f"{prefix}-{secrets.randbelow(10000):04d}"
        taken.add(code)
        bind.execute(
            sa.text("UPDATE customers SET account_code = :code WHERE id = :id"),
            {"code": code, "id": customer_id},
        )


def upgrade() -> None:
    op.add_column("businesses", sa.Column("paybill_number", sa.String(length=10), nullable=True))
    op.add_column("businesses", sa.Column("till_number", sa.String(length=10), nullable=True))
    op.add_column("businesses", sa.Column("payment_account_name", sa.String(length=100), nullable=True))

    op.add_column("customers", sa.Column("phone", sa.String(length=20), nullable=True))
    op.add_column("customers", sa.Column("account_code", sa.String(length=16), nullable=True))
    op.add_column("customers", sa.Column("deposit_minor", sa.Integer(), nullable=True))
    op.add_column("customers", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    _backfill_account_codes()
    op.create_index("uq_customer_account_code", "customers", ["business_id", "account_code"], unique=True)

    op.add_column("invoices", sa.Column("share_token_hash", sa.String(length=64), nullable=True))
    op.add_column("invoices", sa.Column("share_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("uq_invoice_share_token", "invoices", ["share_token_hash"], unique=True)

    op.create_table(
        "business_invites",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(op.f("ix_business_invites_business_id"), "business_invites", ["business_id"], unique=False)
    op.create_index(op.f("ix_business_invites_email"), "business_invites", ["email"], unique=False)

    if _is_postgres():
        op.create_check_constraint(
            "ck_customer_deposit_nonnegative",
            "customers",
            "deposit_minor IS NULL OR deposit_minor >= 0",
        )


def downgrade() -> None:
    if _is_postgres():
        op.drop_constraint("ck_customer_deposit_nonnegative", "customers", type_="check")

    op.drop_index(op.f("ix_business_invites_email"), table_name="business_invites")
    op.drop_index(op.f("ix_business_invites_business_id"), table_name="business_invites")
    op.drop_table("business_invites")

    op.drop_index("uq_invoice_share_token", table_name="invoices")
    op.drop_column("invoices", "share_expires_at")
    op.drop_column("invoices", "share_token_hash")

    op.drop_index("uq_customer_account_code", table_name="customers")
    op.drop_column("customers", "archived_at")
    op.drop_column("customers", "deposit_minor")
    op.drop_column("customers", "account_code")
    op.drop_column("customers", "phone")

    op.drop_column("businesses", "payment_account_name")
    op.drop_column("businesses", "till_number")
    op.drop_column("businesses", "paybill_number")
