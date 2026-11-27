from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractCardRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.cards import CardEntity, SaveCard
from app.usecases.accounts.common import get_account_or_raise, get_user_id_or_raise


class CreateCardUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        account_repo: AbstractAccountRepository,
        card_repo: AbstractCardRepository,
    ) -> None:
        self.user_repo = user_repo
        self.account_repo = account_repo
        self.card_repo = card_repo

    async def execute(self, new_card: SaveCard, username: str) -> CardEntity:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_account_or_raise(
            account_repo=self.account_repo, account_id=new_card.account_id, user_id=user_id
        )
        return self.card_repo.save(new_card=new_card, user_id=user_id)
