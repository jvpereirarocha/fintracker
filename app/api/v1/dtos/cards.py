from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.api.v1.dtos.pagination import Pagination
from app.api.v1.dtos.parsers import parse_money
from app.domain.business_logic.conversor import format_decimal_to_brl_format
from app.domain.exceptions.transactions import InvalidFormatCurrencyException

LAST_FOUR_DIGITS = r"^\d{4}$"


def _parse_limit(value: object) -> Decimal | None:
    limit = parse_money(value)
    if limit is not None and limit <= 0:
        raise InvalidFormatCurrencyException(message="O limite deve ser maior que zero")
    return limit


class SaveCardRequestDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    account_id: int = Field(alias="accountId")
    name: str = Field(min_length=1, max_length=60)
    # never the full card number
    last_four_digits: str | None = Field(
        alias="lastFourDigits", default=None, pattern=LAST_FOUR_DIGITS
    )
    closing_day: int = Field(alias="closingDay", ge=1, le=31)
    due_day: int = Field(alias="dueDay", ge=1, le=31)
    credit_limit: Decimal | None = Field(alias="creditLimit", default=None)

    @field_validator("credit_limit", mode="before")
    @classmethod
    def validate_credit_limit(cls, value: object) -> Decimal | None:
        return _parse_limit(value)


class UpdateCardRequestDTO(BaseModel):
    """
    Fields left out keep their current value. Sending null clears lastFourDigits or
    creditLimit; null is rejected for every other field, since they cannot be empty
    """

    model_config = ConfigDict(populate_by_name=True)

    account_id: int | None = Field(alias="accountId", default=None)
    name: str | None = Field(default=None, min_length=1, max_length=60)
    last_four_digits: str | None = Field(
        alias="lastFourDigits", default=None, pattern=LAST_FOUR_DIGITS
    )
    closing_day: int | None = Field(alias="closingDay", default=None, ge=1, le=31)
    due_day: int | None = Field(alias="dueDay", default=None, ge=1, le=31)
    credit_limit: Decimal | None = Field(alias="creditLimit", default=None)

    @field_validator("credit_limit", mode="before")
    @classmethod
    def validate_credit_limit(cls, value: object) -> Decimal | None:
        return _parse_limit(value)

    @model_validator(mode="after")
    def reject_null_for_required_fields(self) -> "UpdateCardRequestDTO":
        required = ("account_id", "name", "closing_day", "due_day")
        sent_as_null = [
            field
            for field in required
            if field in self.model_fields_set and getattr(self, field) is None
        ]
        if sent_as_null:
            raise ValueError(f"cannot be null: {', '.join(sent_as_null)}")
        return self

    @property
    def clears_last_four_digits(self) -> bool:
        return "last_four_digits" in self.model_fields_set and self.last_four_digits is None

    @property
    def clears_credit_limit(self) -> bool:
        return "credit_limit" in self.model_fields_set and self.credit_limit is None


class CardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    card_id: int = Field(serialization_alias="cardId")
    account_id: int = Field(serialization_alias="accountId")
    name: str
    last_four_digits: str | None = Field(serialization_alias="lastFourDigits")
    closing_day: int = Field(serialization_alias="closingDay")
    due_day: int = Field(serialization_alias="dueDay")
    credit_limit: Decimal | None = Field(serialization_alias="creditLimit")

    @field_serializer("credit_limit")
    def serialize_limit(self, amount: Decimal | None) -> str | None:
        return format_decimal_to_brl_format(amount=amount) if amount is not None else None


class PaginatedCards(Pagination[CardResponse]):
    items: list[CardResponse] = Field(alias="cards")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
