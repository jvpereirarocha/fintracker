from app.domain.abstractions.repositories import AbstractCardRepository, AbstractUserRepository
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.exceptions.cards import CardHasInvoicesException
from app.usecases.accounts.common import get_user_id_or_raise
from app.usecases.cards.common import get_card_or_raise


class DeleteCardUseCase(AbstractUseCase):
    def __init__(
        self, user_repo: AbstractUserRepository, card_repo: AbstractCardRepository
    ) -> None:
        self.user_repo = user_repo
        self.card_repo = card_repo

    async def execute(self, card_id: int, username: str) -> None:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_card_or_raise(card_repo=self.card_repo, card_id=card_id, user_id=user_id)
        if self.card_repo.has_invoices(card_id=card_id):
            raise CardHasInvoicesException()
        self.card_repo.delete(card_id=card_id, user_id=user_id)
