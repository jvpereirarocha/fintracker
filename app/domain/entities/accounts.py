from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import CardSummary
from app.domain.value_objects.accounts import AccountType


@dataclass(frozen=True)
class SaveAccount:
    bank_id: int
    account_type: AccountType
    nickname: str | None
    initial_balance: Decimal
    initial_balance_date: date


@dataclass(frozen=True)
class PartialUpdateAccount:
    """Fields left as None keep their current value; clear_nickname removes the nickname"""

    bank_id: int | None = None
    account_type: AccountType | None = None
    nickname: str | None = None
    initial_balance: Decimal | None = None
    initial_balance_date: date | None = None
    clear_nickname: bool = False


@dataclass(frozen=True)
class AccountEntity:
    account_id: int
    user_id: int
    bank: BankEntity
    account_type: AccountType
    nickname: str | None
    initial_balance: Decimal
    initial_balance_date: date
    current_balance: Decimal
    cards: tuple[CardSummary, ...] = ()
