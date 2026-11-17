from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infra.database.orm_card import CreditCard
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction
from tests.conftest import seed_card


def _invoice(card_id: int, year: int = 2026, month: int = 12) -> Invoice:
    return Invoice(
        card_id=card_id,
        reference_year=year,
        reference_month=month,
        closing_date=date(year, month, 5),
        due_date=date(year, month, 10),
    )


def test_invoice_is_unique_per_card_and_reference_month(pg_session: Session) -> None:
    _, _, card_id = seed_card(pg_session)
    pg_session.add(_invoice(card_id))
    pg_session.flush()

    pg_session.add(_invoice(card_id))
    with pytest.raises(IntegrityError):
        pg_session.flush()


def test_card_rejects_closing_day_out_of_range(pg_session: Session) -> None:
    user_id, account_id, _ = seed_card(pg_session)
    pg_session.add(
        CreditCard(
            user_id=user_id,
            account_id=account_id,
            name="Bad",
            last_four_digits=None,
            closing_day=32,
            due_day=10,
            credit_limit=None,
        )
    )
    with pytest.raises(IntegrityError):
        pg_session.flush()


def test_transaction_can_point_to_invoice(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    invoice = _invoice(card_id)
    pg_session.add(invoice)
    pg_session.flush()

    transaction = Transaction(  # type: ignore[call-arg]
        description="Mercado",
        amount=Decimal("10.00"),
        type_of_transaction="expense",
        registration_date=date(2026, 12, 1),
        due_date=date(2026, 12, 10),
        user_id=user_id,
        category_id=None,
        status="not_paid",
        invoice_id=invoice.invoice_id,
    )
    pg_session.add(transaction)
    pg_session.flush()

    stored = pg_session.execute(
        select(Transaction.invoice_id).where(
            Transaction.transaction_id == transaction.transaction_id
        )
    ).scalar_one()
    assert stored == invoice.invoice_id
