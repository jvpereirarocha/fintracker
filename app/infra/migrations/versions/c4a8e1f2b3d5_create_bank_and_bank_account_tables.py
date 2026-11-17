"""create bank and bank_account tables

Revision ID: c4a8e1f2b3d5
Revises: 9b1e7c2d4a10
Create Date: 2026-11-17 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4a8e1f2b3d5"
down_revision: str | None = "9b1e7c2d4a10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bank",
        sa.Column("bank_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.Integer(), nullable=True),
        sa.Column("ispb", sa.String(length=8), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("search_name", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("bank_id"),
    )
    op.create_index("bank_ispb_idx", "bank", ["ispb"], unique=True)
    op.create_index("bank_search_name_idx", "bank", ["search_name"], unique=False)

    op.create_table(
        "bank_account",
        sa.Column("account_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("bank_id", sa.Integer(), nullable=False),
        sa.Column("account_type", sa.String(length=20), nullable=False),
        sa.Column("nickname", sa.String(length=60), nullable=True),
        sa.Column("initial_balance", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("initial_balance_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["bank_id"], ["bank.bank_id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.PrimaryKeyConstraint("account_id"),
    )
    op.create_index("bank_account_user_id_idx", "bank_account", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("bank_account_user_id_idx", table_name="bank_account")
    op.drop_table("bank_account")
    op.drop_index("bank_search_name_idx", table_name="bank")
    op.drop_index("bank_ispb_idx", table_name="bank")
    op.drop_table("bank")
