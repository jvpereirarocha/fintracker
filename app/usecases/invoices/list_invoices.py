from collections.abc import Callable
from datetime import date

from app.domain.abstractions.repositories import (
    AbstractCardRepository,
    AbstractInvoiceRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.business_logic.invoices import invoice_status
from app.domain.entities.invoices import InvoiceDetailView, InvoiceView
from app.domain.exceptions.invoices import InvoiceNotFoundException
from app.usecases.accounts.common import get_user_id_or_raise
from app.usecases.cards.common import get_card_or_raise


class ListInvoicesUseCase(AbstractUseCase):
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

    async def execute(self, card_id: int, username: str, year: int | None) -> list[InvoiceView]:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_card_or_raise(card_repo=self.card_repo, card_id=card_id, user_id=user_id)
        today = self.today()
        return [
            InvoiceView(
                invoice=invoice,
                status=invoice_status(
                    paid_at=invoice.paid_at, closing_date=invoice.closing_date, today=today
                ),
            )
            for invoice in self.invoice_repo.list_by_card(card_id=card_id, year=year)
        ]


class GetOneInvoiceUseCase(AbstractUseCase):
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

    async def execute(self, card_id: int, invoice_id: int, username: str) -> InvoiceDetailView:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_card_or_raise(card_repo=self.card_repo, card_id=card_id, user_id=user_id)
        detail = self.invoice_repo.fetch_one(invoice_id=invoice_id, card_id=card_id)
        if not detail:
            raise InvoiceNotFoundException(f"Invoice with id {invoice_id} not found")
        invoice = detail.invoice
        return InvoiceDetailView(
            invoice=invoice,
            status=invoice_status(
                paid_at=invoice.paid_at, closing_date=invoice.closing_date, today=self.today()
            ),
            purchases=detail.purchases,
        )
