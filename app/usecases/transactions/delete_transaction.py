from app.domain.abstractions.repositories import (
    AbstractTransactionRepository,
    AbstractUserRepository,
)
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.transactions import TransactionChanges
from app.domain.exceptions.invoices import InvoiceAlreadyPaidException
from app.domain.exceptions.transactions import TransactionNotFoundException
from app.domain.exceptions.users import UserNotFoundException
from app.usecases.transactions.common import PAID_GROUP_MESSAGE


class DeleteTransactionUseCase(AbstractUseCase):
    def __init__(
        self,
        user_repo: AbstractUserRepository,
        transaction_repo: AbstractTransactionRepository,
    ):
        self.user_repo = user_repo
        self.transaction_repo = transaction_repo

    async def execute(
        self,
        transaction_id: int,
        username: str,
    ) -> None:
        """Deleting any installment deletes its whole group"""
        user_id = self.user_repo.get_user_id_by_username(username=username)
        if not user_id:
            raise UserNotFoundException(f"User {username} not found")

        group = self.transaction_repo.fetch_group(transaction_id=transaction_id, user_id=user_id)
        if not group:
            raise TransactionNotFoundException(f"Transaction with id {transaction_id} not found")
        group_ids = tuple(t.transaction_id for t in group)
        if self.transaction_repo.any_in_paid_invoice(group_ids):
            raise InvoiceAlreadyPaidException(PAID_GROUP_MESSAGE)

        self.transaction_repo.apply(TransactionChanges(user_id=user_id, delete_ids=group_ids))
