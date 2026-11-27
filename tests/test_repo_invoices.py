from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.domain.exceptions.invoices import InvoiceAlreadyPaidException
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction
from app.infra.repositories.invoices import AdapterInvoiceRepo
from tests.conftest import seed_card


def _add_invoice(session: Session, card_id: int, year: int, month: int) -> int:
    invoice = Invoice(
        card_id=card_id,
        reference_year=year,
        reference_month=month,
        closing_date=date(year, month, 5),
        due_date=date(year, month, 10),
    )
    session.add(invoice)
    session.flush()
    return invoice.invoice_id


def _add_purchase(
    session: Session,
    user_id: int,
    invoice_id: int,
    description: str,
    amount: str,
    day: int,
    payment_method: str | None = None,
) -> int:
    transaction = Transaction(  # type: ignore[call-arg]
        description=description,
        amount=Decimal(amount),
        type_of_transaction="expense",
        registration_date=date(2026, 10, day),
        due_date=date(2026, 11, 10),
        user_id=user_id,
        category_id=None,
        status="not_paid",
        invoice_id=invoice_id,
        payment_method=payment_method,
    )
    session.add(transaction)
    session.flush()
    return transaction.transaction_id


def test_list_by_card_totals_purchases_and_orders_newest_first(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    november = _add_invoice(pg_session, card_id, 2026, 11)
    december = _add_invoice(pg_session, card_id, 2026, 12)
    _add_purchase(pg_session, user_id, november, "iFood", "10.10", 7)
    _add_purchase(pg_session, user_id, november, "Uber", "20.20", 8)

    invoices = AdapterInvoiceRepo(session=pg_session).list_by_card(card_id=card_id, year=None)

    assert [(i.invoice_id, i.total) for i in invoices] == [
        (december, Decimal("0.00")),
        (november, Decimal("30.30")),
    ]
    assert invoices[1].closing_date == date(2026, 11, 5)
    assert invoices[1].due_date == date(2026, 11, 10)
    assert invoices[1].paid_at is None


def test_list_by_card_filters_by_year(pg_session: Session) -> None:
    _, _, card_id = seed_card(pg_session)
    _add_invoice(pg_session, card_id, 2026, 12)
    january = _add_invoice(pg_session, card_id, 2027, 1)
    other_card = seed_card(pg_session)[2]
    _add_invoice(pg_session, other_card, 2027, 1)

    invoices = AdapterInvoiceRepo(session=pg_session).list_by_card(card_id=card_id, year=2027)

    assert [invoice.invoice_id for invoice in invoices] == [january]


def test_fetch_one_returns_purchases_and_total(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    invoice_id = _add_invoice(pg_session, card_id, 2026, 11)
    later = _add_purchase(pg_session, user_id, invoice_id, "Uber", "15.50", 20)
    earlier = _add_purchase(pg_session, user_id, invoice_id, "Mercado", "100.00", 7)

    detail = AdapterInvoiceRepo(session=pg_session).fetch_one(
        invoice_id=invoice_id, card_id=card_id
    )

    assert detail is not None
    assert detail.invoice.total == Decimal("115.50")
    assert [p.transaction_id for p in detail.purchases] == [earlier, later]
    assert detail.purchases[0].description == "Mercado"
    assert detail.purchases[0].amount == Decimal("100.00")
    assert detail.purchases[0].registration_date == date(2026, 10, 7)
    assert detail.purchases[0].category_id is None


def test_fetch_one_with_other_card_returns_none(pg_session: Session) -> None:
    _, _, card_id = seed_card(pg_session)
    invoice_id = _add_invoice(pg_session, card_id, 2026, 11)
    other_card = seed_card(pg_session)[2]

    repo = AdapterInvoiceRepo(session=pg_session)
    assert repo.fetch_one(invoice_id=invoice_id, card_id=other_card) is None


def test_pay_sets_paid_at_and_marks_purchases_already_paid(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    invoice_id = _add_invoice(pg_session, card_id, 2026, 11)
    other_invoice = _add_invoice(pg_session, card_id, 2026, 12)
    first = _add_purchase(pg_session, user_id, invoice_id, "Uber", "15.50", 20)
    untouched = _add_purchase(pg_session, user_id, other_invoice, "Mercado", "10.00", 21)

    repo = AdapterInvoiceRepo(session=pg_session)
    repo.pay(invoice_id=invoice_id, paid_at=date(2026, 11, 9))

    pg_session.expire_all()
    detail = repo.fetch_one(invoice_id=invoice_id, card_id=card_id)
    assert detail is not None
    assert detail.invoice.paid_at == date(2026, 11, 9)
    assert pg_session.get(Transaction, first).status == "already_paid"  # type: ignore[union-attr]
    assert pg_session.get(Transaction, untouched).status == "not_paid"  # type: ignore[union-attr]
    other = repo.fetch_one(invoice_id=other_invoice, card_id=card_id)
    assert other is not None
    assert other.invoice.paid_at is None


def test_pay_twice_raises_and_keeps_first_paid_at(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    invoice_id = _add_invoice(pg_session, card_id, 2026, 11)
    _add_purchase(pg_session, user_id, invoice_id, "Uber", "15.50", 20)
    pg_session.commit()

    repo = AdapterInvoiceRepo(session=pg_session)
    repo.pay(invoice_id=invoice_id, paid_at=date(2026, 11, 9))
    with pytest.raises(InvoiceAlreadyPaidException):
        repo.pay(invoice_id=invoice_id, paid_at=date(2026, 11, 20))

    pg_session.expire_all()
    detail = repo.fetch_one(invoice_id=invoice_id, card_id=card_id)
    assert detail is not None
    assert detail.invoice.paid_at == date(2026, 11, 9)


def test_fetch_one_purchases_carry_installment_and_purchase_amount(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    november = _add_invoice(pg_session, card_id, 2026, 11)
    december = _add_invoice(pg_session, card_id, 2026, 12)
    group_id = uuid4()
    for number, (invoice_id, amount) in enumerate(
        [(november, "33.34"), (december, "33.33")], start=1
    ):
        purchase_id = _add_purchase(
            pg_session, user_id, invoice_id, "Notebook", amount, 6, "credit_card"
        )
        row = pg_session.get(Transaction, purchase_id)
        assert row is not None
        row.installment_group_id = group_id
        row.installment_number = number
        row.installment_total = 3
    third = _add_purchase(pg_session, user_id, december, "Notebook", "33.33", 7, "credit_card")
    row = pg_session.get(Transaction, third)
    assert row is not None
    row.installment_group_id, row.installment_number, row.installment_total = group_id, 3, 3
    single = _add_purchase(pg_session, user_id, december, "Mercado", "50.00", 8)
    pg_session.flush()

    detail = AdapterInvoiceRepo(session=pg_session).fetch_one(invoice_id=december, card_id=card_id)

    assert detail is not None
    by_id = {p.transaction_id: p for p in detail.purchases}
    installment = detail.purchases[0]
    assert (installment.installment_number, installment.installment_total) == (2, 3)
    assert installment.purchase_amount == Decimal("100.00")
    assert by_id[single].installment_number is None
    assert by_id[single].installment_total is None
    assert by_id[single].purchase_amount is None
