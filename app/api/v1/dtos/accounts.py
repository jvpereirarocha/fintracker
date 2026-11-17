from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.api.v1.dtos.banks import BankResponse
from app.api.v1.dtos.pagination import Pagination
from app.domain.business_logic.conversor import (
    clean_signed_brl_format_to_decimal,
    format_date_to_brazilian_date_text_format,
    format_decimal_to_brl_format,
    validate_date_format,
)
from app.domain.value_objects.accounts import AccountType

ACCOUNT_TYPE = Literal["checking", "savings", "salary"]


def _parse_balance(amount: str | None) -> Decimal | None:
    return clean_signed_brl_format_to_decimal(amount=amount) if amount is not None else None


def _parse_date(date_reference: str | None) -> date | None:
    parsed: datetime | None = validate_date_format(date_reference=date_reference or "")
    return parsed.date() if parsed else None


class SaveAccountRequestDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    bank_id: int = Field(alias="bankId")
    account_type: ACCOUNT_TYPE = Field(alias="accountType")
    nickname: str | None = Field(default=None, max_length=60)
    initial_balance: Decimal = Field(alias="initialBalance")
    # omitted: the endpoint uses today
    initial_balance_date: date | None = Field(alias="initialBalanceDate", default=None)

    @field_validator("initial_balance", mode="before")
    @classmethod
    def validate_initial_balance(cls, amount: str) -> Decimal | None:
        return _parse_balance(amount)

    @field_validator("initial_balance_date", mode="before")
    @classmethod
    def validate_initial_balance_date(cls, date_reference: str | None) -> date | None:
        return _parse_date(date_reference)


class UpdateAccountRequestDTO(BaseModel):
    """Fields left out keep their current value"""

    model_config = ConfigDict(populate_by_name=True)

    bank_id: int | None = Field(alias="bankId", default=None)
    account_type: ACCOUNT_TYPE | None = Field(alias="accountType", default=None)
    nickname: str | None = Field(default=None, max_length=60)
    initial_balance: Decimal | None = Field(alias="initialBalance", default=None)
    initial_balance_date: date | None = Field(alias="initialBalanceDate", default=None)

    @field_validator("initial_balance", mode="before")
    @classmethod
    def validate_initial_balance(cls, amount: str | None) -> Decimal | None:
        return _parse_balance(amount)

    @field_validator("initial_balance_date", mode="before")
    @classmethod
    def validate_initial_balance_date(cls, date_reference: str | None) -> date | None:
        return _parse_date(date_reference)


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: int = Field(serialization_alias="accountId")
    bank: BankResponse
    account_type: AccountType = Field(serialization_alias="accountType")
    nickname: str | None
    initial_balance: Decimal = Field(serialization_alias="initialBalance")
    initial_balance_date: date = Field(serialization_alias="initialBalanceDate")
    current_balance: Decimal = Field(serialization_alias="currentBalance")

    @field_serializer("initial_balance", "current_balance")
    def serialize_money(self, amount: Decimal) -> str:
        return format_decimal_to_brl_format(amount=amount)

    @field_serializer("initial_balance_date")
    def serialize_date(self, date_reference: date) -> str:
        return format_date_to_brazilian_date_text_format(date_reference=date_reference)


class PaginatedAccounts(Pagination[AccountResponse]):
    items: list[AccountResponse] = Field(alias="accounts")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
