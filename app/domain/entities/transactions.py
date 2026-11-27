from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.domain.entities.invoices import InvoiceCycle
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
    # installments only: the whole purchase (sum of the group) and installment 1's date
    purchase_amount: Decimal | None = None
    purchase_date: date | None = None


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

    def __post_init__(self) -> None:
        if (
            self.type_of_transaction == TypeOfTransaction.EXPENSE.value
            and not self.due_date
            and self.payment_method != PaymentMethod.CREDIT_CARD
        ):
            raise ValueError("Due date is required for expense transactions")


@dataclass(frozen=True)
class InvoiceTarget:
    card_id: int
    cycle: InvoiceCycle


@dataclass(frozen=True)
class TransactionRow:
    """With `invoice` set, `due_date` is ignored and replaced by the invoice's"""

    description: str
    amount: Decimal
    type_of_transaction: TypeOfTransaction
    status: TransactionStatus
    registration_date: date
    due_date: date | None
    category_id: int
    payment_method: PaymentMethod | None = None
    account_id: int | None = None
    card_id: int | None = None
    invoice: InvoiceTarget | None = None
    installment_group_id: UUID | None = None
    installment_number: int | None = None
    installment_total: int | None = None


@dataclass(frozen=True)
class TransactionChanges:
    """With `update_id`, rows[0] is written onto that existing row; the rest are inserted"""

    user_id: int
    rows: tuple[TransactionRow, ...] = ()
    delete_ids: tuple[int, ...] = ()
    update_id: int | None = None
