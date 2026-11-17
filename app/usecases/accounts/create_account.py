from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractBankRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.accounts import AccountEntity, SaveAccount
from app.usecases.accounts.common import ensure_bank_exists, get_user_id_or_raise


class CreateAccountUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        account_repo: AbstractAccountRepository,
        bank_repo: AbstractBankRepository,
    ) -> None:
        self.user_repo = user_repo
        self.account_repo = account_repo
        self.bank_repo = bank_repo

    async def execute(self, new_account: SaveAccount, username: str) -> AccountEntity:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        ensure_bank_exists(bank_repo=self.bank_repo, bank_id=new_account.bank_id)
        return self.account_repo.save(new_account=new_account, user_id=user_id)
