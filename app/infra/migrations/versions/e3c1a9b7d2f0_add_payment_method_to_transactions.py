"""add payment method, account, card and installment columns to transactions

Revision ID: e3c1a9b7d2f0
Revises: d7b2f9a1c6e4
Create Date: 2026-11-27 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "e3c1a9b7d2f0"
down_revision: str | None = "d7b2f9a1c6e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_EXPENSE_WHERE = "type_of_transaction = 'expense'"
NEW_EXPENSE_WHERE = (
    "type_of_transaction = 'expense' "
    "AND (payment_method IS NULL OR payment_method <> 'credit_card')"
)


def upgrade() -> None:
    op.add_column("transactions", sa.Column("payment_method", sa.String(length=20), nullable=True))
    op.add_column("transactions", sa.Column("account_id", sa.Integer(), nullable=True))
    op.add_column("transactions", sa.Column("card_id", sa.Integer(), nullable=True))
    op.add_column(
        "transactions",
        sa.Column("installment_group_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("transactions", sa.Column("installment_number", sa.SmallInteger(), nullable=True))
    op.add_column("transactions", sa.Column("installment_total", sa.SmallInteger(), nullable=True))

    op.create_foreign_key(
        "transactions_account_id_fkey",
        "transactions",
        "bank_account",
        ["account_id"],
        ["account_id"],
    )
    op.create_foreign_key(
        "transactions_card_id_fkey", "transactions", "credit_card", ["card_id"], ["card_id"]
    )
    op.create_check_constraint(
        "transactions_payment_method_check",
        "transactions",
        "payment_method IS NULL OR payment_method IN ('cash','pix','credit_card')",
    )
    op.create_check_constraint(
        "transactions_installment_check",
        "transactions",
        "installment_number IS NULL OR (installment_number BETWEEN 1 AND installment_total "
        "AND installment_total BETWEEN 1 AND 96)",
    )
    op.create_index("transactions_account_id_idx", "transactions", ["account_id"], unique=False)
    op.create_index("transactions_card_id_idx", "transactions", ["card_id"], unique=False)
    op.create_index(
        "transactions_installment_group_idx",
        "transactions",
        ["installment_group_id"],
        unique=False,
    )

    op.drop_index(
        "description_expense_due_date_idx",
        table_name="transactions",
        postgresql_where=sa.text(OLD_EXPENSE_WHERE),
    )
    op.create_index(
        "description_expense_due_date_idx",
        "transactions",
        ["user_id", "description", "type_of_transaction", "due_date"],
        unique=True,
        postgresql_where=sa.text(NEW_EXPENSE_WHERE),
    )


def downgrade() -> None:
    op.drop_index(
        "description_expense_due_date_idx",
        table_name="transactions",
        postgresql_where=sa.text(NEW_EXPENSE_WHERE),
    )
    op.create_index(
        "description_expense_due_date_idx",
        "transactions",
        ["user_id", "description", "type_of_transaction", "due_date"],
        unique=True,
        postgresql_where=sa.text(OLD_EXPENSE_WHERE),
    )

    op.drop_index("transactions_installment_group_idx", table_name="transactions")
    op.drop_index("transactions_card_id_idx", table_name="transactions")
    op.drop_index("transactions_account_id_idx", table_name="transactions")
    op.drop_constraint("transactions_installment_check", "transactions", type_="check")
    op.drop_constraint("transactions_payment_method_check", "transactions", type_="check")
    op.drop_constraint("transactions_card_id_fkey", "transactions", type_="foreignkey")
    op.drop_constraint("transactions_account_id_fkey", "transactions", type_="foreignkey")
    op.drop_column("transactions", "installment_total")
    op.drop_column("transactions", "installment_number")
    op.drop_column("transactions", "installment_group_id")
    op.drop_column("transactions", "card_id")
    op.drop_column("transactions", "account_id")
    op.drop_column("transactions", "payment_method")
