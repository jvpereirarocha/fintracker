from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.api.v1.dtos.banks import BankResponse
from app.api.v1.dtos.pagination import Pagination
from app.domain.business_logic.conversor import (
    clean_signed_brl_format_to_decimal,
    format_date_to_brazilian_date_text_format,
    format_decimal_to_brl_format,
    validate_date_format,
)
from app.domain.exceptions.transactions import InvalidFormatCurrencyException
from app.domain.value_objects.accounts import AccountType

ACCOUNT_TYPE = Literal["checking", "savings", "salary"]


# bank_account.initial_balance is Numeric(14, 2): 12 digits before the decimal point
BALANCE_LIMIT = Decimal("1000000000000")


def _parse_balance(amount: object) -> Decimal | None:
    if amount is None:
        return None
    if not isinstance(amount, str):
        # ValueError becomes a 422 naming the field, instead of crashing the request
        raise ValueError("must be a BRL text such as 'R$ 1.000,00' or '-R$ 150,00'")
    balance = clean_signed_brl_format_to_decimal(amount=amount)
    if abs(balance) >= BALANCE_LIMIT:
        raise InvalidFormatCurrencyException(
            message="Valor muito alto. O máximo é R$ 999.999.999.999,99"
        )
    return balance


def _parse_date(date_reference: object) -> date | None:
    if date_reference is None:
        return None
    if not isinstance(date_reference, str):
        raise ValueError("must be a date text such as '01/11/2026'")
    parsed: datetime | None = validate_date_format(date_reference=date_reference)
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
    """
    Fields left out keep their current value. Sending null clears the nickname; null is
    rejected for every other field, since they cannot be empty
    """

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

    @model_validator(mode="after")
    def reject_null_for_required_fields(self) -> "UpdateAccountRequestDTO":
        required = ("bank_id", "account_type", "initial_balance", "initial_balance_date")
        sent_as_null = [
            field
            for field in required
            if field in self.model_fields_set and getattr(self, field) is None
        ]
        if sent_as_null:
            raise ValueError(f"cannot be null: {', '.join(sent_as_null)}")
        return self

    @property
    def clears_nickname(self) -> bool:
        return "nickname" in self.model_fields_set and self.nickname is None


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
