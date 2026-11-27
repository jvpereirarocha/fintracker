from collections.abc import Sequence
from datetime import date
from typing import Any, Protocol

from app.domain.entities.accounts import AccountEntity, PartialUpdateAccount, SaveAccount
from app.domain.entities.banks import BankData, BankEntity
from app.domain.entities.cards import CardEntity, PartialUpdateCard, SaveCard
from app.domain.entities.categories import CategoryEntity, PartialUpdateCategory
from app.domain.entities.invoices import InvoiceDetail, InvoiceEntity
from app.domain.entities.transactions import TransactionChanges, TransactionEntity
from app.domain.entities.users import UserEntity
from app.domain.value_objects.auth import SavedUser, UserLogin
from app.domain.value_objects.dashboard import CategoryAmount, DashboardValues, MonthlyTotals
from app.domain.value_objects.transactions import TransactionsFilter


class AbstractRepository(Protocol):
    pass


class AbstractTransactionRepository(AbstractRepository):
    def fetch_all(
        self,
        user_id: int,
        filters: TransactionsFilter,
        page: int,
        page_size: int,
    ) -> tuple[list[TransactionEntity], int]: ...

    def fetch_one(self, transaction_id: int, user_id: int) -> TransactionEntity | None: ...

    def fetch_group(self, transaction_id: int, user_id: int) -> list[TransactionEntity]:
        """The row plus its installment siblings, by installment number; [] if not the user's"""
        ...

    def any_in_paid_invoice(self, transaction_ids: Sequence[int]) -> bool: ...

    def apply(self, changes: TransactionChanges) -> list[TransactionEntity]:
        """
        Writes the changes in one commit, allocating card rows to invoices. Returns the
        updated row (if `update_id`) followed by the inserted ones, in `rows` order
        """
        ...

    def get_sum_of_transactions_by_interval(
        self,
        user_id: int,
        start_date: date,
        end_date: date,
    ) -> DashboardValues: ...

    def get_monthly_totals_by_year(self, user_id: int, year: int) -> list[MonthlyTotals]: ...

    def get_expenses_by_category(
        self,
        user_id: int,
        start_date: date,
        end_date: date,
    ) -> list[CategoryAmount]: ...


class AbstractUserRepository(AbstractRepository):
    def get_user_id_by_username(self, username: str) -> int | None: ...

    def save(self, user: UserEntity) -> SavedUser: ...

    def get_user_password_by_id(self, user_id: int) -> UserLogin: ...

    def user_already_exists(self, username: str, email: str) -> bool: ...


class AbstractCategoryRepository(AbstractRepository):
    def get_category_id_by_name(self, name: str) -> int: ...

    def get_category_by_id(self, category_id: int) -> CategoryEntity | None: ...

    def save(self, *args, **kwargs) -> Any: ...

    def fetch_all(self, *args, **kwargs) -> Any: ...

    def fetch_one(self, *args, **kwargs) -> Any: ...

    def update(self, category_id: int, edit_category: PartialUpdateCategory) -> CategoryEntity: ...

    def delete(self, category_id: int) -> None: ...


class AbstractBankRepository(AbstractRepository):
    def search(self, search: str | None) -> list[BankEntity]: ...

    def get_by_id(self, bank_id: int) -> BankEntity | None: ...

    def upsert_many(self, banks: list[BankData]) -> int: ...


class AbstractAccountRepository(AbstractRepository):
    def save(self, new_account: SaveAccount, user_id: int) -> AccountEntity: ...

    def fetch_one(self, account_id: int, user_id: int) -> AccountEntity | None: ...

    def fetch_all(
        self, user_id: int, limit: int, offset: int
    ) -> tuple[list[AccountEntity], int]: ...

    def update(
        self, account_id: int, user_id: int, edit_account: PartialUpdateAccount
    ) -> AccountEntity: ...

    def delete(self, account_id: int, user_id: int) -> None: ...

    def has_transactions(self, account_id: int) -> bool: ...


class AbstractCardRepository(AbstractRepository):
    def save(self, new_card: SaveCard, user_id: int) -> CardEntity: ...

    def fetch_one(self, card_id: int, user_id: int) -> CardEntity | None: ...

    def fetch_all(
        self, user_id: int, account_id: int | None, limit: int, offset: int
    ) -> tuple[list[CardEntity], int]: ...

    def update(self, card_id: int, user_id: int, edit_card: PartialUpdateCard) -> CardEntity: ...

    def delete(self, card_id: int, user_id: int) -> None: ...

    def has_invoices(self, card_id: int) -> bool: ...

    def account_has_cards(self, account_id: int) -> bool: ...


class AbstractInvoiceRepository(AbstractRepository):
    """Card ownership is checked by the use case before any call"""

    def list_by_card(self, card_id: int, year: int | None) -> list[InvoiceEntity]: ...

    def fetch_one(self, invoice_id: int, card_id: int) -> InvoiceDetail | None: ...

    def pay(self, invoice_id: int, paid_at: date) -> None:
        """One commit: sets paid_at and marks every purchase of the invoice as already paid"""
        ...
