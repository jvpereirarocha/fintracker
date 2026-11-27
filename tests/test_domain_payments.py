from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest

from app.domain.business_logic.invoices import invoice_cycle_for
from app.domain.business_logic.payments import (
    add_months,
    installment_cycle,
    split_installments,
    validate_payment,
)
from app.domain.entities.transactions import SaveTransaction
from app.domain.exceptions.transactions import InvalidPaymentException
from app.domain.value_objects.transactions import PaymentMethod, TypeOfTransaction

EXPENSE = TypeOfTransaction.EXPENSE
INCOME = TypeOfTransaction.INCOME


def test_split_100_in_3_puts_leftover_cent_on_first():
    assert split_installments(Decimal("100.00"), 3) == [
        Decimal("33.34"),
        Decimal("33.33"),
        Decimal("33.33"),
    ]


def test_split_200_in_3_rounds_down():
    assert split_installments(Decimal("200.00"), 3) == [
        Decimal("66.68"),
        Decimal("66.66"),
        Decimal("66.66"),
    ]


def test_split_sums_back_to_total_and_first_is_largest():
    total = Decimal("0.10")
    while total <= Decimal("50.00"):
        for count in range(1, 97):
            if total < count * Decimal("0.01"):
                continue
            parts = split_installments(total, count)
            assert len(parts) == count
            assert sum(parts) == total
            assert all(part > 0 for part in parts)
            assert parts[0] >= max(parts[1:] or [Decimal(0)])
        total += Decimal("0.37")


def test_split_too_small_raises():
    with pytest.raises(InvalidPaymentException, match="pequeno demais"):
        split_installments(Decimal("0.05"), 10)


def test_add_months_clamps_to_month_end():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 12, 15), 2) == date(2027, 2, 15)


def test_installment_cycles_are_consecutive_months():
    purchase = date(2026, 12, 6)
    dues = [installment_cycle(purchase, 5, 10, n).due_date for n in (1, 2, 3)]
    assert dues == [date(2027, 1, 10), date(2027, 2, 10), date(2027, 3, 10)]


@pytest.mark.parametrize("closing_day,due_day", [(5, 10), (25, 5), (31, 31), (30, 31), (10, 10)])
@pytest.mark.parametrize("purchase", [date(2026, 1, 31), date(2026, 2, 28), date(2026, 12, 6)])
def test_installment_1_equals_invoice_cycle_for(purchase, closing_day, due_day):
    assert installment_cycle(purchase, closing_day, due_day, 1) == invoice_cycle_for(
        purchase, closing_day, due_day
    )


def test_installment_due_never_before_registration():
    day = date(2026, 1, 1)
    purchases = [date.fromordinal(day.toordinal() + i) for i in range(365)]
    for closing_day in range(1, 32, 3):
        for due_day in range(1, 32, 3):
            for purchase in purchases:
                for number in range(1, 14):
                    cycle = installment_cycle(purchase, closing_day, due_day, number)
                    assert cycle.due_date >= add_months(purchase, number - 1)


@pytest.mark.parametrize(
    "args,message",
    [
        ((INCOME, PaymentMethod.CREDIT_CARD, None, 1, 1), "só pode ser usado em despesas"),
        ((EXPENSE, PaymentMethod.CASH, None, None, 1), "Informe a conta"),
        ((INCOME, PaymentMethod.PIX, None, None, 1), "Informe a conta"),
        ((EXPENSE, PaymentMethod.CREDIT_CARD, None, None, 1), "Informe o cartão"),
        (
            (EXPENSE, PaymentMethod.CREDIT_CARD, 1, 1, 1),
            "A conta só pode ser informada",
        ),
        ((EXPENSE, None, 1, None, 1), "A conta só pode ser informada"),
        ((EXPENSE, PaymentMethod.CASH, 1, 1, 1), "O cartão só pode ser informado"),
        ((EXPENSE, None, None, 1, 1), "O cartão só pode ser informado"),
        ((EXPENSE, PaymentMethod.PIX, 1, None, 2), "O parcelamento só é permitido"),
        ((EXPENSE, None, None, None, 2), "O parcelamento só é permitido"),
    ],
)
def test_validate_payment_rejects(args, message):
    with pytest.raises(InvalidPaymentException, match=message):
        validate_payment(*args)


def test_validate_payment_accepts_legacy_and_valid_combinations():
    validate_payment(TypeOfTransaction.EXPENSE, None, None, None, 1)
    validate_payment(TypeOfTransaction.INCOME, PaymentMethod.PIX, 1, None, 1)
    validate_payment(TypeOfTransaction.EXPENSE, PaymentMethod.CREDIT_CARD, None, 1, 96)


def _save(**overrides: Any) -> SaveTransaction:
    values: dict[str, Any] = {
        "description": "Mercado",
        "amount": Decimal("10.00"),
        "type_of_transaction": "expense",
        "transaction_status": "not_paid",
        "registration_date": datetime(2026, 1, 1),
        "due_date": None,
        "category": "food",
    }
    return SaveTransaction(**{**values, **overrides})


def test_save_transaction_card_expense_without_due_date_is_allowed():
    _save(payment_method=PaymentMethod.CREDIT_CARD, card_id=1)


def test_save_transaction_non_card_expense_without_due_date_still_raises():
    with pytest.raises(ValueError, match="Due date is required"):
        _save()
    with pytest.raises(ValueError, match="Due date is required"):
        _save(payment_method=PaymentMethod.PIX, account_id=1)


@pytest.mark.parametrize("purchase,number", [(date(9999, 12, 31), 1), (date(9999, 6, 15), 12)])
def test_installment_cycle_past_year_9999_raises(purchase: date, number: int) -> None:
    with pytest.raises(InvalidPaymentException, match="fora do intervalo permitido"):
        installment_cycle(purchase, 5, 10, number)
