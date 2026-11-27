from dataclasses import replace
from datetime import date
from typing import Any

from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractBankRepository,
    AbstractCardRepository,
    AbstractInvoiceRepository,
    AbstractTransactionRepository,
    AbstractUserRepository,
)
from app.domain.entities.accounts import AccountEntity, PartialUpdateAccount, SaveAccount
from app.domain.entities.banks import BankData, BankEntity
from app.domain.entities.cards import CardEntity, CardSummary, PartialUpdateCard, SaveCard
from app.domain.entities.invoices import InvoiceDetail, InvoiceEntity
from app.domain.value_objects.dashboard import CategoryAmount, MonthlyTotals


class FakeUserRepo(AbstractUserRepository):
    def __init__(self, user_id: int | None = 1) -> None:
        self.user_id = user_id

    def get_user_id_by_username(self, username: str) -> int | None:
        return self.user_id


class FakeTransactionRepo(AbstractTransactionRepository):
    def __init__(
        self,
        monthly_totals: list[MonthlyTotals] | None = None,
        category_amounts: list[CategoryAmount] | None = None,
    ) -> None:
        self.monthly_totals = monthly_totals or []
        self.category_amounts = category_amounts or []
        self.calls: list[dict[str, Any]] = []

    def get_monthly_totals_by_year(self, user_id: int, year: int) -> list[MonthlyTotals]:
        self.calls.append({"user_id": user_id, "year": year})
        return self.monthly_totals

    def get_expenses_by_category(
        self, user_id: int, start_date: date, end_date: date
    ) -> list[CategoryAmount]:
        self.calls.append({"user_id": user_id, "start_date": start_date, "end_date": end_date})
        return self.category_amounts


class FakeBankRepo(AbstractBankRepository):
    def __init__(self, banks: list[BankEntity] | None = None) -> None:
        self.banks = banks or []
        self.upserted: list[BankData] = []
        self.searched: list[str | None] = []

    def search(self, search: str | None) -> list[BankEntity]:
        self.searched.append(search)
        return self.banks

    def get_by_id(self, bank_id: int) -> BankEntity | None:
        return next((bank for bank in self.banks if bank.bank_id == bank_id), None)

    def upsert_many(self, banks: list[BankData]) -> int:
        self.upserted.extend(banks)
        return len(banks)


class FakeAccountRepo(AbstractAccountRepository):
    """In-memory accounts honoring user scoping; needs the bank repo to fill `bank`"""

    def __init__(self, bank_repo: FakeBankRepo) -> None:
        self.bank_repo = bank_repo
        # optional: fills AccountEntity.cards from these cards on every read
        self.card_repo: FakeCardRepo | None = None
        self.accounts: dict[int, AccountEntity] = {}
        # accounts that have transactions linked to them
        self.transaction_account_ids: set[int] = set()
        self.next_id = 1

    def _bank(self, bank_id: int) -> BankEntity:
        bank = self.bank_repo.get_by_id(bank_id=bank_id)
        assert bank is not None, f"fake bank {bank_id} missing"
        return bank

    def save(self, new_account: SaveAccount, user_id: int) -> AccountEntity:
        account = AccountEntity(
            account_id=self.next_id,
            user_id=user_id,
            bank=self._bank(new_account.bank_id),
            account_type=new_account.account_type,
            nickname=new_account.nickname,
            initial_balance=new_account.initial_balance,
            initial_balance_date=new_account.initial_balance_date,
            current_balance=new_account.initial_balance,
        )
        self.accounts[account.account_id] = account
        self.next_id += 1
        return account

    def _with_cards(self, account: AccountEntity) -> AccountEntity:
        if self.card_repo is None:
            return account
        cards = tuple(
            CardSummary(
                card_id=card.card_id, name=card.name, last_four_digits=card.last_four_digits
            )
            for card in self.card_repo.cards.values()
            if card.account_id == account.account_id
        )
        return replace(account, cards=cards)

    def fetch_one(self, account_id: int, user_id: int) -> AccountEntity | None:
        account = self.accounts.get(account_id)
        return self._with_cards(account) if account and account.user_id == user_id else None

    def fetch_all(self, user_id: int, limit: int, offset: int) -> tuple[list[AccountEntity], int]:
        mine = [account for account in self.accounts.values() if account.user_id == user_id]
        return [self._with_cards(account) for account in mine[offset : offset + limit]], len(mine)

    def update(
        self, account_id: int, user_id: int, edit_account: PartialUpdateAccount
    ) -> AccountEntity:
        account = self.fetch_one(account_id=account_id, user_id=user_id)
        assert account is not None
        changes = {
            field: value
            for field, value in vars(edit_account).items()
            if value is not None and field not in ("bank_id", "clear_nickname")
        }
        if edit_account.clear_nickname:
            changes["nickname"] = None
        if edit_account.bank_id is not None:
            changes["bank"] = self._bank(edit_account.bank_id)
        updated = replace(account, **changes)
        updated = replace(updated, current_balance=updated.initial_balance)
        self.accounts[account_id] = updated
        return updated

    def delete(self, account_id: int, user_id: int) -> None:
        assert self.fetch_one(account_id=account_id, user_id=user_id) is not None
        del self.accounts[account_id]

    def has_transactions(self, account_id: int) -> bool:
        return account_id in self.transaction_account_ids


class FakeCardRepo(AbstractCardRepository):
    """In-memory cards honoring user scoping; `invoice_card_ids` are cards that have invoices"""

    def __init__(self) -> None:
        self.cards: dict[int, CardEntity] = {}
        self.invoice_card_ids: set[int] = set()
        self.next_id = 1

    def save(self, new_card: SaveCard, user_id: int) -> CardEntity:
        card = CardEntity(card_id=self.next_id, user_id=user_id, **vars(new_card))
        self.cards[card.card_id] = card
        self.next_id += 1
        return card

    def fetch_one(self, card_id: int, user_id: int) -> CardEntity | None:
        card = self.cards.get(card_id)
        return card if card and card.user_id == user_id else None

    def fetch_all(
        self, user_id: int, account_id: int | None, limit: int, offset: int
    ) -> tuple[list[CardEntity], int]:
        mine = [
            card
            for card in self.cards.values()
            if card.user_id == user_id and account_id in (None, card.account_id)
        ]
        return mine[offset : offset + limit], len(mine)

    def update(self, card_id: int, user_id: int, edit_card: PartialUpdateCard) -> CardEntity:
        card = self.fetch_one(card_id=card_id, user_id=user_id)
        assert card is not None
        changes: dict[str, Any] = {
            field: value
            for field, value in vars(edit_card).items()
            if value is not None and not field.startswith("clear_")
        }
        if edit_card.clear_last_four_digits:
            changes["last_four_digits"] = None
        if edit_card.clear_credit_limit:
            changes["credit_limit"] = None
        updated = replace(card, **changes)
        self.cards[card_id] = updated
        return updated

    def delete(self, card_id: int, user_id: int) -> None:
        assert self.fetch_one(card_id=card_id, user_id=user_id) is not None
        del self.cards[card_id]

    def has_invoices(self, card_id: int) -> bool:
        return card_id in self.invoice_card_ids

    def account_has_cards(self, account_id: int) -> bool:
        return any(card.account_id == account_id for card in self.cards.values())


class FakeInvoiceRepo(AbstractInvoiceRepository):
    def __init__(self, invoices: list[InvoiceDetail] | None = None) -> None:
        self.invoices = invoices or []

    def list_by_card(self, card_id: int, year: int | None) -> list[InvoiceEntity]:
        return [
            detail.invoice
            for detail in self.invoices
            if detail.invoice.card_id == card_id and year in (None, detail.invoice.reference_year)
        ]

    def fetch_one(self, invoice_id: int, card_id: int) -> InvoiceDetail | None:
        for detail in self.invoices:
            if detail.invoice.invoice_id == invoice_id and detail.invoice.card_id == card_id:
                return detail
        return None

    def pay(self, invoice_id: int, paid_at: date) -> None:
        for index, detail in enumerate(self.invoices):
            if detail.invoice.invoice_id == invoice_id:
                paid = replace(detail.invoice, paid_at=paid_at)
                self.invoices[index] = replace(detail, invoice=paid)
