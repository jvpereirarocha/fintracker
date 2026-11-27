from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractCardRepository,
    AbstractCategoryRepository,
    AbstractTransactionRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.transactions import (
    SaveTransaction,
    TransactionChanges,
    TransactionEntity,
)
from app.domain.exceptions.categories import CategoryNotFoundException
from app.domain.exceptions.users import UserNotFoundException
from app.usecases.transactions.common import build_rows, resolve_links


class CreateTransactionUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        transaction_repo: AbstractTransactionRepository,
        category_repo: AbstractCategoryRepository,
        account_repo: AbstractAccountRepository,
        card_repo: AbstractCardRepository,
    ):
        self.user_repo = user_repo
        self.transaction_repo = transaction_repo
        self.category_repo = category_repo
        self.account_repo = account_repo
        self.card_repo = card_repo

    async def execute(
        self,
        new_transaction: SaveTransaction,
        username: str,
    ) -> list[TransactionEntity]:
        user_id = self.user_repo.get_user_id_by_username(username=username)
        if not user_id:
            raise UserNotFoundException(f"User {username} not found")

        category_id = self.category_repo.get_category_id_by_name(name=new_transaction.category)
        if not category_id:
            raise CategoryNotFoundException(f"Category {new_transaction.category} not found")

        card = resolve_links(new_transaction, user_id, self.account_repo, self.card_repo)
        return self.transaction_repo.apply(
            TransactionChanges(user_id=user_id, rows=build_rows(new_transaction, category_id, card))
        )
