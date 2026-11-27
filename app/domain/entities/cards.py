from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class SaveCard:
    account_id: int
    name: str
    last_four_digits: str | None
    closing_day: int
    due_day: int
    credit_limit: Decimal | None


@dataclass(frozen=True)
class PartialUpdateCard:
    """Fields left as None keep their current value; clear_* flags remove optional values"""

    account_id: int | None = None
    name: str | None = None
    last_four_digits: str | None = None
    closing_day: int | None = None
    due_day: int | None = None
    credit_limit: Decimal | None = None
    clear_last_four_digits: bool = False
    clear_credit_limit: bool = False


@dataclass(frozen=True)
class CardEntity:
    card_id: int
    user_id: int
    account_id: int
    name: str
    last_four_digits: str | None
    closing_day: int
    due_day: int
    credit_limit: Decimal | None


@dataclass(frozen=True)
class CardSummary:
    card_id: int
    name: str
    last_four_digits: str | None
