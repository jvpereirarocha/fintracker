from app.domain.abstractions.repositories import AbstractCardRepository, AbstractUserRepository
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.base import PagedResponse
from app.domain.entities.cards import CardEntity
from app.domain.value_objects.pagination import PaginationParams
from app.usecases.accounts.common import get_user_id_or_raise
from app.usecases.cards.common import get_card_or_raise


class ListCardsUseCase(AbstractUseCase):
    def __init__(
        self, user_repo: AbstractUserRepository, card_repo: AbstractCardRepository
    ) -> None:
        self.user_repo = user_repo
        self.card_repo = card_repo

    async def execute(
        self, username: str, pagination: PaginationParams, account_id: int | None
    ) -> PagedResponse[CardEntity]:
        """An account_id that isn't the user's simply matches no card"""
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        cards, total = self.card_repo.fetch_all(
            user_id=user_id,
            account_id=account_id,
            limit=pagination.page_size,
            offset=pagination.offset,
        )
        return PagedResponse(
            items=cards,
            total_count=total,
            page=pagination.page,
            items_per_page=pagination.page_size,
        )


class GetOneCardUseCase(AbstractUseCase):
    def __init__(
        self, user_repo: AbstractUserRepository, card_repo: AbstractCardRepository
    ) -> None:
        self.user_repo = user_repo
        self.card_repo = card_repo

    async def execute(self, card_id: int, username: str) -> CardEntity:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        return get_card_or_raise(card_repo=self.card_repo, card_id=card_id, user_id=user_id)
