from datetime import datetime
from decimal import Decimal

from sqlalchemy import Date, Float, ForeignKey, Index, String, text
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    validates,
)

from app.domain.business_logic.validators import due_date_validator, status_validator
from app.domain.value_objects.transactions import TransactionStatus, TypeOfTransaction
from app.infra.database.base import mapped_registry as base_mapped_registry


@base_mapped_registry.mapped_as_dataclass
class Transaction:
    __tablename__ = "transactions"

    transaction_id: Mapped[int] = mapped_column(init=False, primary_key=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Float(asdecimal=True), nullable=False)
    type_of_transaction: Mapped[TypeOfTransaction] = mapped_column(String(20))
    registration_date: Mapped[datetime] = mapped_column(Date, nullable=True)
    due_date: Mapped[datetime] = mapped_column(Date, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("category.category_id"), nullable=True)
    status: Mapped[TransactionStatus] = mapped_column(
        String(20), default=TransactionStatus.ALREADY_PAID
    )
    # filled by the system for credit card purchases (stage 3)
    invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoice.invoice_id"), nullable=True, default=None
    )

    @validates("due_date")
    def validate_due_date(self, key, value):
        return due_date_validator(
            registration_date=self.registration_date,
            type_of_transaction=self.type_of_transaction,
            due_date=self.due_date,
            value=value,
        )

    @validates("status")
    def validate_status(self, key, value):
        return status_validator(type_of_transaction=self.type_of_transaction, value=value)

    __table_args__ = (
        Index("transactions_user_id_registration_date_idx", "user_id", "registration_date"),
        Index(
            "transactions_user_id_type_registration_date_idx",
            "user_id",
            "type_of_transaction",
            "registration_date",
        ),
        Index("transactions_category_id_idx", "category_id"),
        Index("transactions_invoice_id_idx", "invoice_id"),
        Index(
            "description_expense_due_date_idx",
            "user_id",
            "description",
            "type_of_transaction",
            "due_date",
            postgresql_where=text("type_of_transaction = 'expense'"),
            unique=True,
        ),
    )
