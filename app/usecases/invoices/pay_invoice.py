from collections.abc import Callable
from datetime import date

from app.domain.abstractions.repositories import (
    AbstractCardRepository,
    AbstractInvoiceRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.business_logic.invoices import invoice_status
from app.domain.entities.invoices import InvoiceDetailView
from app.domain.exceptions.invoices import InvoiceAlreadyPaidException, InvoiceNotFoundException
from app.usecases.accounts.common import get_user_id_or_raise
from app.usecases.cards.common import get_card_or_raise


class PayInvoiceUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        card_repo: AbstractCardRepository,
        invoice_repo: AbstractInvoiceRepository,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.user_repo = user_repo
        self.card_repo = card_repo
        self.invoice_repo = invoice_repo
        self.today = today

    async def execute(
        self, card_id: int, invoice_id: int, username: str, paid_at: date | None
    ) -> InvoiceDetailView:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_card_or_raise(card_repo=self.card_repo, card_id=card_id, user_id=user_id)
        detail = self.invoice_repo.fetch_one(invoice_id=invoice_id, card_id=card_id)
        if not detail:
            raise InvoiceNotFoundException(f"Invoice with id {invoice_id} not found")
        if detail.invoice.paid_at is not None:
            raise InvoiceAlreadyPaidException()
        self.invoice_repo.pay(invoice_id=invoice_id, paid_at=paid_at or self.today())
        paid = self.invoice_repo.fetch_one(invoice_id=invoice_id, card_id=card_id)
        if not paid:
            raise InvoiceNotFoundException(f"Invoice with id {invoice_id} not found")
        invoice = paid.invoice
        return InvoiceDetailView(
            invoice=invoice,
            status=invoice_status(
                paid_at=invoice.paid_at, closing_date=invoice.closing_date, today=self.today()
            ),
            purchases=paid.purchases,
        )
