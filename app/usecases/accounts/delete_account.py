from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractCardRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.exceptions.accounts import (
    AccountHasCardsException,
    AccountHasTransactionsException,
)
from app.usecases.accounts.common import get_account_or_raise, get_user_id_or_raise


class DeleteAccountUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        account_repo: AbstractAccountRepository,
        card_repo: AbstractCardRepository,
    ) -> None:
        self.user_repo = user_repo
        self.account_repo = account_repo
        self.card_repo = card_repo

    async def execute(self, account_id: int, username: str) -> None:
        # stage 4 adds the "has investments" block here
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_account_or_raise(account_repo=self.account_repo, account_id=account_id, user_id=user_id)
        if self.card_repo.account_has_cards(account_id=account_id):
            raise AccountHasCardsException()
        if self.account_repo.has_transactions(account_id=account_id):
            raise AccountHasTransactionsException()
        self.account_repo.delete(account_id=account_id, user_id=user_id)
