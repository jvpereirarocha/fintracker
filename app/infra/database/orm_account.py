from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, func
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.infra.database.base import mapped_registry as base_mapped_registry


@base_mapped_registry.mapped_as_dataclass
class BankAccount:
    __tablename__ = "bank_account"

    account_id: Mapped[int] = mapped_column(init=False, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    bank_id: Mapped[int] = mapped_column(ForeignKey("bank.bank_id"), nullable=False)
    account_type: Mapped[str] = mapped_column(String(20), nullable=False)
    nickname: Mapped[str | None] = mapped_column(String(60), nullable=True)
    initial_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    initial_balance_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(init=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        init=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (Index("bank_account_user_id_idx", "user_id"),)
