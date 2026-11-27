from datetime import date, datetime

from sqlalchemy import Date, ForeignKey, Index, Integer, SmallInteger, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database.base import mapped_registry as base_mapped_registry


@base_mapped_registry.mapped_as_dataclass
class Invoice:
    """Status and total are derived on read, never stored"""

    __tablename__ = "invoice"

    invoice_id: Mapped[int] = mapped_column(init=False, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("credit_card.card_id"), nullable=False)
    # month/year of the due date
    reference_year: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    closing_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    paid_at: Mapped[date | None] = mapped_column(Date, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(init=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        init=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index(
            "invoice_card_reference_idx",
            "card_id",
            "reference_year",
            "reference_month",
            unique=True,
        ),
    )
