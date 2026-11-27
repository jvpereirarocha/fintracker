from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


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
    account_id: int | None = None
    card_id: int | None = None
    payment_method: PaymentMethod | None = None
