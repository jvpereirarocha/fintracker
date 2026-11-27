from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.domain.value_objects.transactions import (
    PaymentMethod,
    TransactionStatus,
    TypeOfTransaction,
)


@dataclass()
class TransactionEntity:
    transaction_id: int
    description: str
    amount: Decimal
    type_of_transaction: TypeOfTransaction
    transaction_status: TransactionStatus
    registration_date: date
    due_date: date | None
    user_id: int
    category_id: int
    payment_method: PaymentMethod | None = None
    account_id: int | None = None
    card_id: int | None = None
    invoice_id: int | None = None
    installment_group_id: UUID | None = None
    installment_number: int | None = None
    installment_total: int | None = None


@dataclass(frozen=True)
class SaveTransaction:
    description: str
    amount: Decimal
    type_of_transaction: str
    transaction_status: str
    registration_date: datetime
    due_date: datetime | None
    category: str
    payment_method: PaymentMethod | None = None
    account_id: int | None = None
    card_id: int | None = None
    installments: int = 1

    def __post_init__(self):
        if (
            self.type_of_transaction == TypeOfTransaction.EXPENSE.value
            and not self.due_date
            and self.payment_method != PaymentMethod.CREDIT_CARD
        ):
            raise ValueError("Due date is required for expense transactions")
