"""create credit_card and invoice tables, link transactions to invoices

Revision ID: d7b2f9a1c6e4
Revises: c4a8e1f2b3d5
Create Date: 2026-11-17 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d7b2f9a1c6e4"
down_revision: str | None = "c4a8e1f2b3d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "credit_card",
        sa.Column("card_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("last_four_digits", sa.String(length=4), nullable=True),
        sa.Column("closing_day", sa.SmallInteger(), nullable=False),
        sa.Column("due_day", sa.SmallInteger(), nullable=False),
        sa.Column("credit_limit", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("closing_day BETWEEN 1 AND 31", name="credit_card_closing_day_check"),
        sa.CheckConstraint("due_day BETWEEN 1 AND 31", name="credit_card_due_day_check"),
        sa.ForeignKeyConstraint(["account_id"], ["bank_account.account_id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.PrimaryKeyConstraint("card_id"),
    )
    op.create_index("credit_card_user_id_idx", "credit_card", ["user_id"], unique=False)
    op.create_index("credit_card_account_id_idx", "credit_card", ["account_id"], unique=False)

    op.create_table(
        "invoice",
        sa.Column("invoice_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("card_id", sa.Integer(), nullable=False),
        sa.Column("reference_year", sa.Integer(), nullable=False),
        sa.Column("reference_month", sa.SmallInteger(), nullable=False),
        sa.Column("closing_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("paid_at", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["card_id"], ["credit_card.card_id"]),
        sa.PrimaryKeyConstraint("invoice_id"),
    )
    op.create_index(
        "invoice_card_reference_idx",
        "invoice",
        ["card_id", "reference_year", "reference_month"],
        unique=True,
    )

    op.add_column("transactions", sa.Column("invoice_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "transactions_invoice_id_fkey", "transactions", "invoice", ["invoice_id"], ["invoice_id"]
    )
    op.create_index("transactions_invoice_id_idx", "transactions", ["invoice_id"], unique=False)


def downgrade() -> None:
    op.drop_index("transactions_invoice_id_idx", table_name="transactions")
    op.drop_constraint("transactions_invoice_id_fkey", "transactions", type_="foreignkey")
    op.drop_column("transactions", "invoice_id")
    op.drop_index("invoice_card_reference_idx", table_name="invoice")
    op.drop_table("invoice")
    op.drop_index("credit_card_account_id_idx", table_name="credit_card")
    op.drop_index("credit_card_user_id_idx", table_name="credit_card")
    op.drop_table("credit_card")
