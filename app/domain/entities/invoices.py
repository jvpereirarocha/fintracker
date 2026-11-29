from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.value_objects.invoices import InvoiceStatus


@dataclass(frozen=True)
class InvoiceCycle:
    """Reference month/year is the month of the due date"""

    reference_year: int
    reference_month: int
    closing_date: date
    due_date: date


@dataclass(frozen=True)
class InvoiceEntity:
    invoice_id: int
    card_id: int
    reference_year: int
    reference_month: int
    closing_date: date
    due_date: date
    paid_at: date | None
    total: Decimal


@dataclass(frozen=True)
class InvoicePurchase:
    transaction_id: int
    description: str
    amount: Decimal
    registration_date: date
    category_id: int | None
    # installments only: k/N and the whole purchase's total
    installment_number: int | None = None
    installment_total: int | None = None
    purchase_amount: Decimal | None = None


@dataclass(frozen=True)
class InvoiceDetail:
    invoice: InvoiceEntity
    purchases: list[InvoicePurchase]


@dataclass(frozen=True)
class InvoiceView:
    invoice: InvoiceEntity
    status: InvoiceStatus


@dataclass(frozen=True)
class InvoiceDetailView:
    invoice: InvoiceEntity
    status: InvoiceStatus
    purchases: list[InvoicePurchase]
