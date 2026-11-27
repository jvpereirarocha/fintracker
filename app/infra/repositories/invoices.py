from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractInvoiceRepository
from app.domain.entities.invoices import InvoiceDetail, InvoiceEntity, InvoicePurchase
from app.domain.exceptions.invoices import InvoiceAlreadyPaidException
from app.domain.value_objects.transactions import TransactionStatus
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction


def _to_cents(value: Decimal | float | None) -> Decimal:
    """transactions.amount is a Float column: its sums carry binary noise"""
    return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class AdapterInvoiceRepo(AbstractInvoiceRepository):
    """Totals are summed on every read, never stored"""

    def __init__(self, session: SQLAlchemySession) -> None:
        self.session = session

    @staticmethod
    def _with_totals() -> Select[tuple[Invoice, Decimal]]:
        total = func.coalesce(func.sum(Transaction.amount), 0).label("total")
        return (
            select(Invoice, total)
            .outerjoin(Transaction, Transaction.invoice_id == Invoice.invoice_id)
            .group_by(Invoice.invoice_id)
        )

    @staticmethod
    def _to_entity(invoice: Invoice, total: Decimal | float | None) -> InvoiceEntity:
        return InvoiceEntity(
            invoice_id=invoice.invoice_id,
            card_id=invoice.card_id,
            reference_year=invoice.reference_year,
            reference_month=invoice.reference_month,
            closing_date=invoice.closing_date,
            due_date=invoice.due_date,
            paid_at=invoice.paid_at,
            total=_to_cents(total),
        )

    def list_by_card(self, card_id: int, year: int | None) -> list[InvoiceEntity]:
        query = self._with_totals().where(Invoice.card_id == card_id)
        if year is not None:
            query = query.where(Invoice.reference_year == year)
        query = query.order_by(Invoice.reference_year.desc(), Invoice.reference_month.desc())
        return [
            self._to_entity(invoice=invoice, total=total)
            for invoice, total in self.session.execute(query).all()
        ]

    def fetch_one(self, invoice_id: int, card_id: int) -> InvoiceDetail | None:
        query = self._with_totals().where(
            (Invoice.invoice_id == invoice_id) & (Invoice.card_id == card_id)
        )
        row = self.session.execute(query).one_or_none()
        if not row:
            return None
        invoice, total = row
        purchases_query = (
            select(Transaction)
            .where(Transaction.invoice_id == invoice_id)
            .order_by(Transaction.registration_date.asc(), Transaction.transaction_id.asc())
        )
        purchases = [
            InvoicePurchase(
                transaction_id=transaction.transaction_id,
                description=transaction.description,
                amount=_to_cents(transaction.amount),
                registration_date=transaction.registration_date,
                category_id=transaction.category_id,
            )
            for transaction in self.session.execute(purchases_query).scalars().all()
        ]
        return InvoiceDetail(
            invoice=self._to_entity(invoice=invoice, total=total), purchases=purchases
        )

    def pay(self, invoice_id: int, paid_at: date) -> None:
        """Only an unpaid invoice is paid: a concurrent second payment finds no row to update"""
        result = self.session.execute(
            update(Invoice)
            .where(Invoice.invoice_id == invoice_id)
            .where(Invoice.paid_at.is_(None))
            .values(paid_at=paid_at)
        )
        if result.rowcount == 0:
            self.session.rollback()
            raise InvoiceAlreadyPaidException()
        self.session.execute(
            update(Transaction)
            .where(Transaction.invoice_id == invoice_id)
            .values(status=TransactionStatus.ALREADY_PAID.value)
        )
        self.session.commit()
