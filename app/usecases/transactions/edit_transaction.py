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
from app.domain.exceptions.invoices import InvoiceAlreadyPaidException
from app.domain.exceptions.transactions import TransactionNotFoundException
from app.domain.exceptions.users import UserNotFoundException
from app.usecases.transactions.common import PAID_GROUP_MESSAGE, build_rows, resolve_links


class UpdateTransactionUseCase(AbstractUseCase):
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
        transaction_id: int,
        edit_transaction: SaveTransaction,
        username: str,
    ) -> list[TransactionEntity]:
        """
        Editing any installment applies to its whole group. A single row edited into a single
        row keeps its id; otherwise the group is regenerated (delete + insert, new ids)
        """
        user_id = self.user_repo.get_user_id_by_username(username=username)
        if not user_id:
            raise UserNotFoundException(f"User {username} not found")

        group = self.transaction_repo.fetch_group(transaction_id=transaction_id, user_id=user_id)
        if not group:
            raise TransactionNotFoundException(f"Transaction with id {transaction_id} not found")
        group_ids = tuple(t.transaction_id for t in group)
        if self.transaction_repo.any_in_paid_invoice(group_ids):
            raise InvoiceAlreadyPaidException(PAID_GROUP_MESSAGE)

        category_id = self.category_repo.get_category_id_by_name(name=edit_transaction.category)
        if not category_id:
            raise CategoryNotFoundException(f"Category {edit_transaction.category} not found")

        card = resolve_links(edit_transaction, user_id, self.account_repo, self.card_repo)
        rows = build_rows(edit_transaction, category_id, card)
        if len(group) == 1 and len(rows) == 1:
            changes = TransactionChanges(user_id=user_id, rows=rows, update_id=group_ids[0])
        else:
            changes = TransactionChanges(user_id=user_id, rows=rows, delete_ids=group_ids)
        return self.transaction_repo.apply(changes)
