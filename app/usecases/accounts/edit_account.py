from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractBankRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.accounts import AccountEntity, PartialUpdateAccount
from app.usecases.accounts.common import (
    ensure_bank_exists,
    get_account_or_raise,
    get_user_id_or_raise,
)


class UpdateAccountUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        account_repo: AbstractAccountRepository,
        bank_repo: AbstractBankRepository,
    ) -> None:
        self.user_repo = user_repo
        self.account_repo = account_repo
        self.bank_repo = bank_repo

    async def execute(
        self, account_id: int, edit_account: PartialUpdateAccount, username: str
    ) -> AccountEntity:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        get_account_or_raise(account_repo=self.account_repo, account_id=account_id, user_id=user_id)
        if edit_account.bank_id is not None:
            ensure_bank_exists(bank_repo=self.bank_repo, bank_id=edit_account.bank_id)
        return self.account_repo.update(
            account_id=account_id, user_id=user_id, edit_account=edit_account
        )
