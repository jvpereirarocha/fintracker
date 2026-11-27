from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from app.domain.entities.invoices import InvoiceCycle


class TypeOfTransaction(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


class TransactionStatus(StrEnum):
    RECEIVED = "received"
    NOT_PAID = "not_paid"
    PAYING = "paying"
    ALREADY_PAID = "already_paid"


class PaymentMethod(StrEnum):
    CASH = "cash"
    PIX = "pix"
    CREDIT_CARD = "credit_card"


EXPENSE_STATUS_OF_TRANSACTIONS = ["paying", "already_paid", "not_paid"]
INCOME_STATUS_OF_TRANSACTIONS = ["received"]


class TransactionsOrder(StrEnum):
    """How GET /transactions/ sorts its results, always newest first"""

    REGISTRATION_DATE = "registrationDate"
    ID = "id"  # creation order, since transaction ids are sequential


STATUS_OF_TRANSACTION = Literal["paying", "already_paid", "not_paid", "received"]


@dataclass(frozen=True)
class TransactionsFilter:
    username: str
    month: int | None
    year: int | None
    description: str | None
    category: str | None
    type_of_transaction: TypeOfTransaction | None
    status_of_transaction: TransactionStatus | None
    order_by: TransactionsOrder = TransactionsOrder.REGISTRATION_DATE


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
