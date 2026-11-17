from app.domain.abstractions.repositories import AbstractAccountRepository, AbstractUserRepository
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.accounts import AccountEntity
from app.domain.entities.base import PagedResponse
from app.domain.value_objects.pagination import PaginationParams
from app.usecases.accounts.common import get_account_or_raise, get_user_id_or_raise


class ListAccountsUseCase(AbstractUseCase):
    def __init__(
        self, user_repo: AbstractUserRepository, account_repo: AbstractAccountRepository
    ) -> None:
        self.user_repo = user_repo
        self.account_repo = account_repo

    async def execute(
        self, username: str, pagination: PaginationParams
    ) -> PagedResponse[AccountEntity]:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        accounts, total = self.account_repo.fetch_all(
            user_id=user_id, limit=pagination.page_size, offset=pagination.offset
        )
        return PagedResponse(
            items=accounts,
            total_count=total,
            page=pagination.page,
            items_per_page=pagination.page_size,
        )


class GetOneAccountUseCase(AbstractUseCase):
    def __init__(
        self, user_repo: AbstractUserRepository, account_repo: AbstractAccountRepository
    ) -> None:
        self.user_repo = user_repo
        self.account_repo = account_repo

    async def execute(self, account_id: int, username: str) -> AccountEntity:
        user_id = get_user_id_or_raise(user_repo=self.user_repo, username=username)
        return get_account_or_raise(
            account_repo=self.account_repo, account_id=account_id, user_id=user_id
        )
