from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.api.v1.dtos.pagination import Pagination
from app.domain.business_logic.conversor import (
    clean_brl_format_to_decimal,
    format_date_to_brazilian_date_text_format,
    format_decimal_to_brl_format,
    validate_date_format,
    validate_if_due_date_was_provided_for_expense,
    validate_transaction_status_by_type_of_transaction,
)
from app.domain.value_objects.transactions import STATUS_OF_TRANSACTION, PaymentMethod


class TransactionResponse(BaseModel):
    transaction_id: int = Field(alias="id")
    description: str
    value: Decimal = Field(alias="amount", default="")
    type_of_transaction: Literal["income", "expense"] = Field(alias="typeOfTransaction")
    transaction_status: STATUS_OF_TRANSACTION = Field(alias="status")
    registration_date: date = Field(alias="registrationDate")
    due_date: date | None = Field(alias="dueDate", default=None)
    category_id: int | None = Field(alias="categoryId", default=None)
    payment_method: PaymentMethod | None = Field(alias="paymentMethod", default=None)
    account_id: int | None = Field(alias="accountId", default=None)
    card_id: int | None = Field(alias="cardId", default=None)
    invoice_id: int | None = Field(alias="invoiceId", default=None)
    purchase_amount: Decimal | None = Field(alias="purchaseAmount", default=None)
    purchase_date: date | None = Field(alias="purchaseDate", default=None)
    installment_number: int | None = Field(default=None, exclude=True)
    installment_total: int | None = Field(default=None, exclude=True)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def installment(self) -> str | None:
        if self.installment_number is None or self.installment_total is None:
            return None
        return f"{self.installment_number}/{self.installment_total}"

    @field_validator("type_of_transaction", "transaction_status", mode="before")
    @classmethod
    def unwrap_enum(cls, value: object) -> object:
        return value.value if isinstance(value, Enum) else value

    @field_serializer("value")
    def serialize_value(self, amount: Decimal) -> str:
        return format_decimal_to_brl_format(amount=amount)

    @field_serializer("purchase_amount")
    def serialize_purchase_amount(self, amount: Decimal | None) -> str | None:
        return format_decimal_to_brl_format(amount=amount) if amount is not None else None

    @field_serializer("purchase_date")
    def serialize_purchase_date(self, date_reference: date | None) -> str | None:
        if date_reference is None:
            return None
        return format_date_to_brazilian_date_text_format(date_reference=date_reference)

    @field_serializer("registration_date")
    def serialize_registration_date(self, date_reference: date) -> str:
        return format_date_to_brazilian_date_text_format(date_reference=date_reference)

    @field_serializer("due_date")
    def serialize_due_date(self, date_reference: date | None) -> str:
        if date_reference:
            return format_date_to_brazilian_date_text_format(date_reference=date_reference)

        return ""


class PaginatedTransactions(Pagination[TransactionResponse]):
    items: list[TransactionResponse] = Field(alias="transactions")


class SaveTransactionRequestDTO(BaseModel):
    description: str
    amount: Decimal
    type_of_transaction: Literal["income", "expense"] = Field(alias="typeOfTransaction")
    registration_date: datetime = Field(alias="registrationDate")
    due_date: datetime | None = Field(alias="dueDate", default=None)
    category: str = Field(alias="category")
    transaction_status: STATUS_OF_TRANSACTION = Field(alias="status")
    payment_method: Literal["cash", "pix", "credit_card"] | None = Field(
        alias="paymentMethod", default=None
    )
    account_id: int | None = Field(alias="accountId", default=None)
    card_id: int | None = Field(alias="cardId", default=None)
    installments: int = Field(default=1, ge=1, le=96)

    model_config = ConfigDict(from_attributes=True)

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amount(cls, amount: str) -> Decimal:
        return clean_brl_format_to_decimal(amount=amount)

    @field_validator("registration_date", mode="before")
    @classmethod
    def validate_registration_date(cls, registration_date: str) -> date | None:
        return validate_date_format(date_reference=registration_date)

    @field_validator("due_date", mode="before")
    @classmethod
    def validate_due_date(cls, due_date: str = "") -> date | None:
        return validate_date_format(date_reference=due_date)

    @model_validator(mode="after")
    def validate_transaction_status(self) -> "SaveTransactionRequestDTO":
        validate_transaction_status_by_type_of_transaction(
            type_of_transaction=self.type_of_transaction, transaction_status=self.transaction_status
        )
        if self.payment_method != "credit_card":
            validate_if_due_date_was_provided_for_expense(
                type_of_transaction=self.type_of_transaction,
                due_date=self.due_date,
            )

        return self
