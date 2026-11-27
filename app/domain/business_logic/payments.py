from datetime import date
from decimal import ROUND_DOWN, Decimal

from app.domain.business_logic.invoices import clamp_day, invoice_cycle_for
from app.domain.entities.invoices import InvoiceCycle
from app.domain.exceptions.transactions import InvalidPaymentException
from app.domain.value_objects.transactions import PaymentMethod, TypeOfTransaction

_CENT = Decimal("0.01")
_ACCOUNT_METHODS = (PaymentMethod.CASH, PaymentMethod.PIX)


def validate_payment(
    type_of_transaction: TypeOfTransaction,
    payment_method: PaymentMethod | None,
    account_id: int | None,
    card_id: int | None,
    installments: int,
) -> None:
    is_card = payment_method == PaymentMethod.CREDIT_CARD
    if is_card and type_of_transaction != TypeOfTransaction.EXPENSE:
        raise InvalidPaymentException("O cartão de crédito só pode ser usado em despesas")
    if payment_method in _ACCOUNT_METHODS and account_id is None:
        raise InvalidPaymentException("Informe a conta para pagamentos em dinheiro ou pix")
    if is_card and card_id is None:
        raise InvalidPaymentException("Informe o cartão para pagamentos no cartão de crédito")
    if account_id is not None and payment_method not in _ACCOUNT_METHODS:
        raise InvalidPaymentException(
            "A conta só pode ser informada para pagamentos em dinheiro ou pix"
        )
    if card_id is not None and not is_card:
        raise InvalidPaymentException(
            "O cartão só pode ser informado para pagamentos no cartão de crédito"
        )
    if installments > 1 and not is_card:
        raise InvalidPaymentException("O parcelamento só é permitido no cartão de crédito")


def split_installments(total: Decimal, count: int) -> list[Decimal]:
    """Each part is total / count rounded down to cents; leftover cents go to the first"""
    if total < count * _CENT:
        raise InvalidPaymentException("O valor é pequeno demais para o número de parcelas")
    base = (total / count).quantize(_CENT, rounding=ROUND_DOWN)
    first = total - base * (count - 1)
    return [first] + [base] * (count - 1)


def add_months(reference: date, months: int) -> date:
    index = reference.year * 12 + reference.month - 1 + months
    return clamp_day(index // 12, index % 12 + 1, reference.day)


def installment_cycle(
    purchase_date: date, closing_day: int, due_day: int, number: int
) -> InvoiceCycle:
    """Raises InvalidPaymentException when the cycle would fall after year 9999"""
    try:
        base = invoice_cycle_for(purchase_date, closing_day, due_day)
        shifted = add_months(base.closing_date, number - 1)
        closing = clamp_day(shifted.year, shifted.month, closing_day)
        return invoice_cycle_for(closing, closing_day, due_day)
    except ValueError as exc:
        raise InvalidPaymentException("A data da compra está fora do intervalo permitido") from exc
