from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    computed_field,
    field_serializer,
)

from app.api.v1.dtos.parsers import parse_br_date
from app.domain.business_logic.conversor import (
    format_date_to_brazilian_date_text_format,
    format_decimal_to_brl_format,
)
from app.domain.entities.invoices import InvoiceDetailView, InvoiceView
from app.domain.value_objects.invoices import InvoiceStatus


class InvoicePurchaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    transaction_id: int = Field(serialization_alias="transactionId")
    description: str
    amount: Decimal
    registration_date: date = Field(serialization_alias="registrationDate")
    category_id: int | None = Field(serialization_alias="categoryId")
    installment_number: int | None = Field(default=None, exclude=True)
    installment_total: int | None = Field(default=None, exclude=True)
    purchase_amount: Decimal | None = Field(default=None, serialization_alias="purchaseAmount")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def installment(self) -> str | None:
        """ "k/N" on installments, None otherwise"""
        if self.installment_number is None or self.installment_total is None:
            return None
        return f"{self.installment_number}/{self.installment_total}"

    @field_serializer("amount")
    def serialize_amount(self, amount: Decimal) -> str:
        return format_decimal_to_brl_format(amount=amount)

    @field_serializer("purchase_amount")
    def serialize_purchase_amount(self, amount: Decimal | None) -> str | None:
        if amount is None:
            return None
        return format_decimal_to_brl_format(amount=amount)

    @field_serializer("registration_date")
    def serialize_date(self, date_reference: date) -> str:
        return format_date_to_brazilian_date_text_format(date_reference=date_reference)


def _invoice_fields(view: InvoiceView | InvoiceDetailView) -> dict[str, Any]:
    invoice = view.invoice
    return {
        "invoice_id": invoice.invoice_id,
        "card_id": invoice.card_id,
        "reference_month": invoice.reference_month,
        "reference_year": invoice.reference_year,
        "closing_date": invoice.closing_date,
        "due_date": invoice.due_date,
        "paid_at": invoice.paid_at,
        "status": view.status,
        "total": invoice.total,
    }


class InvoiceResponse(BaseModel):
    invoice_id: int = Field(serialization_alias="invoiceId")
    card_id: int = Field(serialization_alias="cardId")
    reference_month: int = Field(serialization_alias="referenceMonth")
    reference_year: int = Field(serialization_alias="referenceYear")
    closing_date: date = Field(serialization_alias="closingDate")
    due_date: date = Field(serialization_alias="dueDate")
    paid_at: date | None = Field(serialization_alias="paidAt")
    status: InvoiceStatus
    total: Decimal

    @classmethod
    def from_view(cls, view: InvoiceView) -> "InvoiceResponse":
        return cls(**_invoice_fields(view))

    @field_serializer("total")
    def serialize_total(self, amount: Decimal) -> str:
        return format_decimal_to_brl_format(amount=amount)

    @field_serializer("closing_date", "due_date")
    def serialize_date(self, date_reference: date) -> str:
        return format_date_to_brazilian_date_text_format(date_reference=date_reference)

    @field_serializer("paid_at")
    def serialize_paid_at(self, date_reference: date | None) -> str | None:
        if date_reference is None:
            return None
        return format_date_to_brazilian_date_text_format(date_reference=date_reference)


class InvoiceDetailResponse(InvoiceResponse):
    purchases: list[InvoicePurchaseResponse]

    @classmethod
    def from_detail(cls, view: InvoiceDetailView) -> "InvoiceDetailResponse":
        return cls(
            **_invoice_fields(view),
            purchases=[InvoicePurchaseResponse.model_validate(p) for p in view.purchases],
        )


class PayInvoiceRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    paid_at: Annotated[date | None, BeforeValidator(parse_br_date)] = Field(
        default=None, alias="paidAt"
    )
