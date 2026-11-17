from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database.base import mapped_registry as base_mapped_registry


@base_mapped_registry.mapped_as_dataclass
class CreditCard:
    __tablename__ = "credit_card"

    card_id: Mapped[int] = mapped_column(init=False, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("bank_account.account_id"), nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    # never the full card number
    last_four_digits: Mapped[str | None] = mapped_column(String(4), nullable=True)
    closing_day: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    due_day: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    credit_limit: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(init=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        init=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("credit_card_user_id_idx", "user_id"),
        Index("credit_card_account_id_idx", "account_id"),
        CheckConstraint("closing_day BETWEEN 1 AND 31", name="credit_card_closing_day_check"),
        CheckConstraint("due_day BETWEEN 1 AND 31", name="credit_card_due_day_check"),
    )
