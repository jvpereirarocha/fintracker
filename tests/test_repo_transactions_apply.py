from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.business_logic.invoices import invoice_cycle_for
from app.domain.business_logic.payments import add_months, installment_cycle
from app.domain.entities.invoices import InvoiceCycle
from app.domain.entities.transactions import InvoiceTarget, TransactionChanges, TransactionRow
from app.domain.exceptions.invoices import (
    InvoiceAlreadyPaidException,
    InvoiceCycleConflictException,
)
from app.domain.value_objects.transactions import (
    PaymentMethod,
    TransactionsFilter,
    TransactionStatus,
    TypeOfTransaction,
)
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction
from app.infra.repositories.transactions import AdapterTransactionRepo
from tests.conftest import seed_card, seed_category, seed_user


@dataclass(frozen=True)
class Ctx:
    user_id: int
    account_id: int
    card_id: int
    category_id: int
    repo: AdapterTransactionRepo


def _ctx(session: Session) -> Ctx:
    user_id, account_id, card_id = seed_card(session)
    category_id = seed_category(session)
    # commit the seeds, so a rollback inside apply only undoes apply's own work
    session.commit()
    return Ctx(user_id, account_id, card_id, category_id, AdapterTransactionRepo(session=session))


def _legacy_row(ctx: Ctx, description: str = "Aluguel", day: int = 20) -> TransactionRow:
    return TransactionRow(
        description=description,
        amount=Decimal("100.00"),
        type_of_transaction=TypeOfTransaction.EXPENSE,
        status=TransactionStatus.ALREADY_PAID,
        registration_date=date(2026, 11, day),
        due_date=date(2026, 11, 25),
        category_id=ctx.category_id,
    )


def _pix_row(ctx: Ctx, description: str = "Mercado") -> TransactionRow:
    return TransactionRow(
        description=description,
        amount=Decimal("50.00"),
        type_of_transaction=TypeOfTransaction.EXPENSE,
        status=TransactionStatus.ALREADY_PAID,
        registration_date=date(2026, 12, 6),
        due_date=date(2026, 12, 6),
        category_id=ctx.category_id,
        payment_method=PaymentMethod.PIX,
        account_id=ctx.account_id,
    )


def _card_row(
    ctx: Ctx,
    purchase: date,
    description: str = "iFood",
    cycle: InvoiceCycle | None = None,
    amount: str = "30.00",
) -> TransactionRow:
    return TransactionRow(
        description=description,
        amount=Decimal(amount),
        type_of_transaction=TypeOfTransaction.EXPENSE,
        status=TransactionStatus.NOT_PAID,
        registration_date=purchase,
        due_date=None,
        category_id=ctx.category_id,
        payment_method=PaymentMethod.CREDIT_CARD,
        card_id=ctx.card_id,
        invoice=InvoiceTarget(
            card_id=ctx.card_id, cycle=cycle or invoice_cycle_for(purchase, 5, 10)
        ),
    )


def _add_invoice(
    session: Session,
    card_id: int,
    year: int,
    month: int,
    closing: date,
    due: date,
    paid_at: date | None = None,
) -> int:
    invoice = Invoice(  # type: ignore[call-arg]
        card_id=card_id,
        reference_year=year,
        reference_month=month,
        closing_date=closing,
        due_date=due,
        paid_at=paid_at,
    )
    session.add(invoice)
    session.flush()
    session.commit()
    return invoice.invoice_id


def _invoices(session: Session, card_id: int) -> list[Invoice]:
    query = (
        select(Invoice)
        .where(Invoice.card_id == card_id)
        .order_by(Invoice.reference_year, Invoice.reference_month)
    )
    return list(session.execute(query).scalars().all())


def _count_transactions(session: Session, user_id: int) -> int:
    query = select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)
    return session.execute(query).scalar_one()


def _filters(**kwargs: object) -> TransactionsFilter:
    return TransactionsFilter(
        username="me",
        month=None,
        year=None,
        description=None,
        category=None,
        type_of_transaction=None,
        status_of_transaction=None,
        **kwargs,  # type: ignore[arg-type]
    )


def test_apply_inserts_legacy_row_like_before(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    [entity] = ctx.repo.apply(TransactionChanges(user_id=ctx.user_id, rows=(_legacy_row(ctx),)))

    assert entity.transaction_id > 0
    assert entity.description == "Aluguel"
    assert entity.amount == Decimal("100.00")
    assert entity.type_of_transaction == TypeOfTransaction.EXPENSE
    assert entity.transaction_status == TransactionStatus.ALREADY_PAID
    assert entity.registration_date == date(2026, 11, 20)
    assert entity.due_date == date(2026, 11, 25)
    assert entity.user_id == ctx.user_id
    assert entity.category_id == ctx.category_id
    assert entity.payment_method is None
    assert entity.account_id is None
    assert entity.card_id is None
    assert entity.invoice_id is None
    assert entity.installment_group_id is None
    assert entity.installment_number is None
    assert entity.installment_total is None


def test_apply_creates_invoice_on_demand_with_cycle_dates(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    [entity] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2026, 12, 6)),))
    )

    [invoice] = _invoices(pg_session, ctx.card_id)
    assert (invoice.reference_year, invoice.reference_month) == (2027, 1)
    assert invoice.closing_date == date(2027, 1, 5)
    assert invoice.due_date == date(2027, 1, 10)
    assert entity.invoice_id == invoice.invoice_id
    assert entity.due_date == date(2027, 1, 10)
    assert entity.payment_method == PaymentMethod.CREDIT_CARD
    assert entity.card_id == ctx.card_id
    assert entity.transaction_status == TransactionStatus.NOT_PAID


def test_apply_reuses_invoice_of_same_reference_month(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    [first] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2026, 12, 6)),))
    )
    [second] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2026, 12, 20), "Uber"),))
    )

    [invoice] = _invoices(pg_session, ctx.card_id)
    assert first.invoice_id == second.invoice_id == invoice.invoice_id


def test_apply_reuses_existing_invoice_dates_after_card_day_change(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    existing = _add_invoice(
        pg_session, ctx.card_id, 2026, 12, closing=date(2026, 12, 5), due=date(2026, 12, 10)
    )
    other_dates = InvoiceCycle(
        reference_year=2026,
        reference_month=12,
        closing_date=date(2026, 12, 1),
        due_date=date(2026, 12, 8),
    )

    [entity] = ctx.repo.apply(
        TransactionChanges(
            user_id=ctx.user_id,
            rows=(_card_row(ctx, date(2026, 12, 4), cycle=other_dates),),
        )
    )

    [invoice] = _invoices(pg_session, ctx.card_id)
    assert invoice.invoice_id == existing == entity.invoice_id
    assert invoice.closing_date == date(2026, 12, 5)
    assert entity.due_date == date(2026, 12, 10)


def test_apply_rejects_purchase_after_closing_of_reused_invoice(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    existing = _add_invoice(
        pg_session, ctx.card_id, 2026, 12, closing=date(2026, 12, 5), due=date(2026, 12, 10)
    )
    other_dates = InvoiceCycle(
        reference_year=2026,
        reference_month=12,
        closing_date=date(2026, 12, 1),
        due_date=date(2026, 12, 8),
    )
    changes = TransactionChanges(
        user_id=ctx.user_id,
        rows=(_legacy_row(ctx), _card_row(ctx, date(2026, 12, 6), cycle=other_dates)),
    )

    with pytest.raises(InvoiceCycleConflictException) as exc_info:
        ctx.repo.apply(changes)

    assert exc_info.value.message == (
        "A compra cairia na fatura que vence em 10/12/2026, já fechada em 05/12/2026"
    )
    assert _count_transactions(pg_session, ctx.user_id) == 0
    assert [i.invoice_id for i in _invoices(pg_session, ctx.card_id)] == [existing]


def test_apply_rejects_row_into_paid_invoice_and_rolls_back(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    paid = _add_invoice(
        pg_session,
        ctx.card_id,
        2027,
        2,
        closing=date(2027, 2, 5),
        due=date(2027, 2, 10),
        paid_at=date(2027, 2, 9),
    )
    # first row creates the 01/2027 invoice, second falls into the paid 02/2027 one
    changes = TransactionChanges(
        user_id=ctx.user_id,
        rows=(_card_row(ctx, date(2026, 12, 6)), _card_row(ctx, date(2027, 1, 6), "Uber")),
    )

    with pytest.raises(InvoiceAlreadyPaidException) as exc_info:
        ctx.repo.apply(changes)

    assert exc_info.value.message == "A compra cairia em uma fatura já paga"
    assert _count_transactions(pg_session, ctx.user_id) == 0
    assert [i.invoice_id for i in _invoices(pg_session, ctx.card_id)] == [paid]


def test_apply_update_keeps_id_and_moves_invoice_removing_empty_one(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [created] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2026, 12, 1)),))
    )
    [december] = _invoices(pg_session, ctx.card_id)
    assert (december.reference_year, december.reference_month) == (2026, 12)
    december_id = december.invoice_id

    [updated] = ctx.repo.apply(
        TransactionChanges(
            user_id=ctx.user_id,
            rows=(_card_row(ctx, date(2026, 12, 6), "iFood editado"),),
            update_id=created.transaction_id,
        )
    )

    [january] = _invoices(pg_session, ctx.card_id)
    assert january.invoice_id != december_id
    assert (january.reference_year, january.reference_month) == (2027, 1)
    assert updated.transaction_id == created.transaction_id
    assert updated.description == "iFood editado"
    assert updated.invoice_id == january.invoice_id
    assert updated.due_date == date(2027, 1, 10)


def test_apply_update_card_to_pix_clears_invoice_and_card(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [created] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2026, 12, 6)),))
    )

    [updated] = ctx.repo.apply(
        TransactionChanges(
            user_id=ctx.user_id, rows=(_pix_row(ctx),), update_id=created.transaction_id
        )
    )

    assert updated.transaction_id == created.transaction_id
    assert updated.payment_method == PaymentMethod.PIX
    assert updated.account_id == ctx.account_id
    assert updated.card_id is None
    assert updated.invoice_id is None
    assert updated.due_date == date(2026, 12, 6)
    assert updated.transaction_status == TransactionStatus.ALREADY_PAID
    assert _invoices(pg_session, ctx.card_id) == []


def test_apply_delete_removes_empty_unpaid_invoice_but_keeps_paid(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [unpaid_row] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2026, 12, 6)),))
    )
    [paid_row] = ctx.repo.apply(
        TransactionChanges(user_id=ctx.user_id, rows=(_card_row(ctx, date(2027, 1, 6), "Uber"),))
    )
    paid_invoice = pg_session.get(Invoice, paid_row.invoice_id)
    assert paid_invoice is not None
    paid_invoice.paid_at = date(2027, 2, 9)
    pg_session.commit()

    result = ctx.repo.apply(
        TransactionChanges(
            user_id=ctx.user_id,
            delete_ids=(unpaid_row.transaction_id, paid_row.transaction_id),
        )
    )

    assert result == []
    assert _count_transactions(pg_session, ctx.user_id) == 0
    assert [i.invoice_id for i in _invoices(pg_session, ctx.card_id)] == [paid_row.invoice_id]


def test_apply_delete_is_user_scoped(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [row] = ctx.repo.apply(TransactionChanges(user_id=ctx.user_id, rows=(_legacy_row(ctx),)))
    intruder = seed_user(pg_session)

    ctx.repo.apply(TransactionChanges(user_id=intruder, delete_ids=(row.transaction_id,)))

    assert _count_transactions(pg_session, ctx.user_id) == 1


def test_apply_installment_31_jan_2x(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    purchase = date(2027, 1, 31)
    group = uuid4()
    rows = tuple(
        TransactionRow(
            description="TV",
            amount=Decimal("500.00"),
            type_of_transaction=TypeOfTransaction.EXPENSE,
            status=TransactionStatus.NOT_PAID,
            registration_date=add_months(purchase, k - 1),
            due_date=None,
            category_id=ctx.category_id,
            payment_method=PaymentMethod.CREDIT_CARD,
            card_id=ctx.card_id,
            invoice=InvoiceTarget(card_id=ctx.card_id, cycle=installment_cycle(purchase, 5, 10, k)),
            installment_group_id=group,
            installment_number=k,
            installment_total=2,
        )
        for k in (1, 2)
    )

    first, second = ctx.repo.apply(TransactionChanges(user_id=ctx.user_id, rows=rows))

    assert first.registration_date == date(2027, 1, 31)
    assert first.due_date == date(2027, 2, 10)
    assert second.registration_date == date(2027, 2, 28)
    assert second.due_date == date(2027, 3, 10)
    assert second.due_date >= second.registration_date
    assert (first.installment_group_id, first.installment_number) == (group, 1)
    assert (second.installment_number, second.installment_total) == (2, 2)
    assert len(_invoices(pg_session, ctx.card_id)) == 2


def _insert_installments(ctx: Ctx, count: int) -> list[int]:
    group = uuid4()
    purchase = date(2026, 12, 6)
    rows = tuple(
        TransactionRow(
            description="Geladeira",
            amount=Decimal("100.00"),
            type_of_transaction=TypeOfTransaction.EXPENSE,
            status=TransactionStatus.NOT_PAID,
            registration_date=add_months(purchase, k - 1),
            due_date=None,
            category_id=ctx.category_id,
            payment_method=PaymentMethod.CREDIT_CARD,
            card_id=ctx.card_id,
            invoice=InvoiceTarget(card_id=ctx.card_id, cycle=installment_cycle(purchase, 5, 10, k)),
            installment_group_id=group,
            installment_number=k,
            installment_total=count,
        )
        for k in range(1, count + 1)
    )
    return [e.transaction_id for e in ctx.repo.apply(TransactionChanges(ctx.user_id, rows))]


def test_fetch_one_and_group_are_user_scoped(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [row] = ctx.repo.apply(TransactionChanges(user_id=ctx.user_id, rows=(_legacy_row(ctx),)))
    installment_ids = _insert_installments(ctx, 2)
    intruder = seed_user(pg_session)

    fetched = ctx.repo.fetch_one(transaction_id=row.transaction_id, user_id=ctx.user_id)
    assert fetched is not None
    assert fetched.transaction_id == row.transaction_id
    assert ctx.repo.fetch_one(transaction_id=row.transaction_id, user_id=intruder) is None
    assert ctx.repo.fetch_group(transaction_id=installment_ids[0], user_id=intruder) == []
    assert [
        e.transaction_id
        for e in ctx.repo.fetch_group(transaction_id=row.transaction_id, user_id=ctx.user_id)
    ] == [row.transaction_id]


def test_fetch_group_returns_installments_in_order(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    ids = _insert_installments(ctx, 3)

    group = ctx.repo.fetch_group(transaction_id=ids[1], user_id=ctx.user_id)

    assert [e.transaction_id for e in group] == ids
    assert [e.installment_number for e in group] == [1, 2, 3]


def test_fetch_all_filters_by_account_card_and_payment_method(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [legacy, pix, card] = ctx.repo.apply(
        TransactionChanges(
            user_id=ctx.user_id,
            rows=(_legacy_row(ctx), _pix_row(ctx), _card_row(ctx, date(2026, 12, 6))),
        )
    )

    def ids(filters: TransactionsFilter) -> list[int]:
        items, total = ctx.repo.fetch_all(
            user_id=ctx.user_id, filters=filters, page=1, page_size=10
        )
        assert total == len(items)
        return sorted(e.transaction_id for e in items)

    assert ids(_filters(account_id=ctx.account_id)) == [pix.transaction_id]
    assert ids(_filters(card_id=ctx.card_id)) == [card.transaction_id]
    assert ids(_filters(payment_method=PaymentMethod.CREDIT_CARD)) == [card.transaction_id]
    assert ids(_filters(payment_method=PaymentMethod.PIX)) == [pix.transaction_id]
    assert ids(_filters()) == sorted(
        [legacy.transaction_id, pix.transaction_id, card.transaction_id]
    )


def test_any_in_paid_invoice(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [legacy, unpaid, paid] = ctx.repo.apply(
        TransactionChanges(
            user_id=ctx.user_id,
            rows=(
                _legacy_row(ctx),
                _card_row(ctx, date(2026, 12, 6)),
                _card_row(ctx, date(2027, 1, 6), "Uber"),
            ),
        )
    )
    invoice = pg_session.get(Invoice, paid.invoice_id)
    assert invoice is not None
    invoice.paid_at = date(2027, 2, 9)
    pg_session.commit()

    assert ctx.repo.any_in_paid_invoice([legacy.transaction_id, unpaid.transaction_id]) is False
    assert ctx.repo.any_in_paid_invoice([unpaid.transaction_id, paid.transaction_id]) is True
    assert ctx.repo.any_in_paid_invoice([]) is False


def test_purchase_amount_and_date_filled_for_installments_only(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [legacy] = ctx.repo.apply(TransactionChanges(user_id=ctx.user_id, rows=(_legacy_row(ctx),)))
    assert (legacy.purchase_amount, legacy.purchase_date) == (None, None)
    ids = _insert_installments(ctx, 3)

    applied = ctx.repo.fetch_group(transaction_id=ids[0], user_id=ctx.user_id)
    one = ctx.repo.fetch_one(transaction_id=ids[1], user_id=ctx.user_id)
    items, _ = ctx.repo.fetch_all(user_id=ctx.user_id, filters=_filters(), page=1, page_size=10)

    assert one is not None
    for entity in [*applied, one, *[e for e in items if e.installment_group_id]]:
        assert entity.purchase_amount == Decimal("300.00")
        assert entity.purchase_date == date(2026, 12, 6)
    [legacy_listed] = [e for e in items if e.installment_group_id is None]
    assert (legacy_listed.purchase_amount, legacy_listed.purchase_date) == (None, None)


def test_apply_returns_purchase_fields_on_inserted_installments(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    group = uuid4()
    rows = tuple(
        TransactionRow(
            description="TV",
            amount=amount,
            type_of_transaction=TypeOfTransaction.EXPENSE,
            status=TransactionStatus.NOT_PAID,
            registration_date=add_months(date(2026, 12, 6), k - 1),
            due_date=None,
            category_id=ctx.category_id,
            payment_method=PaymentMethod.CREDIT_CARD,
            card_id=ctx.card_id,
            invoice=InvoiceTarget(
                card_id=ctx.card_id, cycle=installment_cycle(date(2026, 12, 6), 5, 10, k)
            ),
            installment_group_id=group,
            installment_number=k,
            installment_total=2,
        )
        for k, amount in ((1, Decimal("0.10")), (2, Decimal("0.20")))
    )
    applied = ctx.repo.apply(TransactionChanges(ctx.user_id, rows))
    assert [e.purchase_amount for e in applied] == [Decimal("0.30")] * 2
    assert [e.purchase_date for e in applied] == [date(2026, 12, 6)] * 2
