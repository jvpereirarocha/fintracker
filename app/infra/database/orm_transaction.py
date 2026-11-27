from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.dialects import postgresql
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

    # payment method (stage 3): validated by transactions_payment_method_check
    payment_method: Mapped[str | None] = mapped_column(String(20), nullable=True, default=None)
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("bank_account.account_id", name="transactions_account_id_fkey"),
        nullable=True,
        default=None,
    )
    card_id: Mapped[int | None] = mapped_column(
        ForeignKey("credit_card.card_id", name="transactions_card_id_fkey"),
        nullable=True,
        default=None,
    )
    installment_group_id: Mapped[UUID | None] = mapped_column(
        postgresql.UUID(as_uuid=True), nullable=True, default=None
    )
    installment_number: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True, default=None
    )
    installment_total: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=None)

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
        Index("transactions_account_id_idx", "account_id"),
        Index("transactions_card_id_idx", "card_id"),
        Index("transactions_installment_group_idx", "installment_group_id"),
        CheckConstraint(
            "payment_method IS NULL OR payment_method IN ('cash','pix','credit_card')",
            name="transactions_payment_method_check",
        ),
        CheckConstraint(
            "installment_number IS NULL OR (installment_number BETWEEN 1 AND installment_total "
            "AND installment_total BETWEEN 1 AND 96)",
            name="transactions_installment_check",
        ),
        Index(
            "description_expense_due_date_idx",
            "user_id",
            "description",
            "type_of_transaction",
            "due_date",
            postgresql_where=text(
                "type_of_transaction = 'expense' "
                "AND (payment_method IS NULL OR payment_method <> 'credit_card')"
            ),
            unique=True,
        ),
    )
