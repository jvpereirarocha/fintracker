import asyncio
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.entities.transactions import SaveTransaction, TransactionEntity
from app.domain.exceptions.accounts import AccountNotFoundException
from app.domain.exceptions.cards import CardNotFoundException
from app.domain.exceptions.invoices import InvoiceAlreadyPaidException
from app.domain.exceptions.transactions import TransactionNotFoundException
from app.domain.value_objects.transactions import PaymentMethod, TransactionStatus
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction
from app.infra.database.orm_user import User
from app.infra.repositories.accounts import AdapterAccountRepo
from app.infra.repositories.cards import AdapterCardRepo
from app.infra.repositories.categories import AdapterCategoryRepo
from app.infra.repositories.transactions import AdapterTransactionRepo
from app.infra.repositories.users import AdapterUserRepo
from app.usecases.transactions.create_transaction import CreateTransactionUseCase
from app.usecases.transactions.delete_transaction import DeleteTransactionUseCase
from app.usecases.transactions.edit_transaction import UpdateTransactionUseCase
from app.usecases.transactions.list_transactions import GetOneTransactionUseCase
from tests.conftest import seed_account, seed_card, seed_card_for, seed_category, seed_user


@dataclass(frozen=True)
class Ctx:
    session: Session
    user_id: int
    username: str
    account_id: int
    card_id: int


def _username(session: Session, user_id: int) -> str:
    user = session.get(User, user_id)
    assert user is not None
    return user.username


def _ctx(session: Session) -> Ctx:
    user_id, account_id, card_id = seed_card(session)
    seed_category(session)
    # commit the seeds, so a rollback inside apply only undoes apply's own work
    session.commit()
    return Ctx(session, user_id, _username(session, user_id), account_id, card_id)


def _repos(session: Session) -> dict[str, object]:
    return {
        "user_repo": AdapterUserRepo(session=session),
        "transaction_repo": AdapterTransactionRepo(session=session),
        "category_repo": AdapterCategoryRepo(session=session),
        "account_repo": AdapterAccountRepo(session=session),
        "card_repo": AdapterCardRepo(session=session),
    }


def _create(ctx: Ctx, transaction: SaveTransaction) -> list[TransactionEntity]:
    use_case = CreateTransactionUseCase(**_repos(ctx.session))  # type: ignore[arg-type]
    return asyncio.run(use_case.execute(new_transaction=transaction, username=ctx.username))


def _edit(
    ctx: Ctx, transaction_id: int, transaction: SaveTransaction, username: str | None = None
) -> list[TransactionEntity]:
    use_case = UpdateTransactionUseCase(**_repos(ctx.session))  # type: ignore[arg-type]
    return asyncio.run(
        use_case.execute(
            transaction_id=transaction_id,
            edit_transaction=transaction,
            username=username or ctx.username,
        )
    )


def _delete(ctx: Ctx, transaction_id: int, username: str | None = None) -> None:
    use_case = DeleteTransactionUseCase(
        user_repo=AdapterUserRepo(session=ctx.session),
        transaction_repo=AdapterTransactionRepo(session=ctx.session),
    )
    asyncio.run(use_case.execute(transaction_id=transaction_id, username=username or ctx.username))


def _get(ctx: Ctx, transaction_id: int, username: str) -> TransactionEntity:
    use_case = GetOneTransactionUseCase(
        user_repo=AdapterUserRepo(session=ctx.session),
        transaction_repo=AdapterTransactionRepo(session=ctx.session),
    )
    return asyncio.run(use_case.execute(transaction_id=transaction_id, username=username))


def _legacy(description: str = "Aluguel") -> SaveTransaction:
    return SaveTransaction(
        description=description,
        amount=Decimal("100.00"),
        type_of_transaction="expense",
        transaction_status="already_paid",
        registration_date=datetime(2026, 11, 20),
        due_date=datetime(2026, 11, 25),
        category="Teste",
    )


def _card(
    ctx: Ctx,
    purchase: datetime = datetime(2026, 12, 6),
    amount: str = "100.00",
    installments: int = 1,
    description: str = "Notebook",
) -> SaveTransaction:
    return SaveTransaction(
        description=description,
        amount=Decimal(amount),
        type_of_transaction="expense",
        transaction_status="already_paid",
        registration_date=purchase,
        due_date=datetime(2030, 1, 1),
        category="Teste",
        payment_method=PaymentMethod.CREDIT_CARD,
        card_id=ctx.card_id,
        installments=installments,
    )


def _cash(ctx: Ctx, description: str = "Padaria") -> SaveTransaction:
    return SaveTransaction(
        description=description,
        amount=Decimal("20.00"),
        type_of_transaction="expense",
        transaction_status="already_paid",
        registration_date=datetime(2026, 12, 6),
        due_date=datetime(2026, 12, 6),
        category="Teste",
        payment_method=PaymentMethod.CASH,
        account_id=ctx.account_id,
    )


def _invoices(session: Session, card_id: int) -> list[Invoice]:
    query = (
        select(Invoice)
        .where(Invoice.card_id == card_id)
        .order_by(Invoice.reference_year, Invoice.reference_month)
    )
    return list(session.execute(query).scalars().all())


def _row(session: Session, transaction_id: int) -> Transaction | None:
    session.expire_all()
    return session.get(Transaction, transaction_id)


def _pay_invoice(session: Session, invoice_id: int | None) -> None:
    invoice = session.get(Invoice, invoice_id)
    assert invoice is not None
    invoice.paid_at = date(2027, 1, 8)
    session.commit()


def test_create_legacy_transaction_unchanged(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    [entity] = _create(ctx, _legacy())

    assert entity.transaction_status == TransactionStatus.ALREADY_PAID
    assert entity.registration_date == date(2026, 11, 20)
    assert entity.due_date == date(2026, 11, 25)
    assert entity.user_id == ctx.user_id
    assert entity.payment_method is None
    assert entity.account_id is None
    assert entity.card_id is None
    assert entity.invoice_id is None
    assert entity.installment_group_id is None
    assert entity.installment_number is None
    assert entity.installment_total is None


def test_create_pix_income_links_account(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    income = SaveTransaction(
        description="Salário",
        amount=Decimal("5000.00"),
        type_of_transaction="income",
        transaction_status="received",
        registration_date=datetime(2026, 12, 5),
        due_date=None,
        category="Teste",
        payment_method=PaymentMethod.PIX,
        account_id=ctx.account_id,
    )

    [entity] = _create(ctx, income)

    assert entity.payment_method == PaymentMethod.PIX
    assert entity.account_id == ctx.account_id
    assert entity.transaction_status == TransactionStatus.RECEIVED
    assert entity.card_id is None
    assert entity.invoice_id is None


def test_create_with_other_users_account_raises_not_found(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    other = seed_user(pg_session)
    foreign_account = seed_account(pg_session, other)
    pg_session.commit()

    with pytest.raises(AccountNotFoundException) as exc:
        _create(ctx, replace(_cash(ctx), account_id=foreign_account))

    assert exc.value.message == f"Account with id {foreign_account} not found"


def test_create_with_other_users_card_raises_not_found(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    other = seed_user(pg_session)
    foreign_card = seed_card_for(pg_session, other, seed_account(pg_session, other))
    pg_session.commit()

    with pytest.raises(CardNotFoundException) as exc:
        _create(ctx, replace(_card(ctx), card_id=foreign_card))

    assert exc.value.message == f"Card with id {foreign_card} not found"
    assert _invoices(pg_session, foreign_card) == []


def test_create_card_purchase_ignores_status_and_due_date(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    [entity] = _create(ctx, _card(ctx))

    [invoice] = _invoices(pg_session, ctx.card_id)
    assert entity.transaction_status == TransactionStatus.NOT_PAID
    assert entity.due_date == invoice.due_date == date(2027, 1, 10)
    assert entity.invoice_id == invoice.invoice_id
    assert entity.card_id == ctx.card_id
    assert entity.account_id is None
    assert entity.installment_group_id is None
    assert entity.installment_number is None
    assert entity.installment_total is None


def test_create_card_purchase_spec_reference_case(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    [on_closing] = _create(ctx, _card(ctx, purchase=datetime(2026, 12, 5), description="A"))
    [after_closing] = _create(ctx, _card(ctx, purchase=datetime(2026, 12, 6), description="B"))

    assert on_closing.due_date == date(2026, 12, 10)
    assert after_closing.due_date == date(2027, 1, 10)
    assert on_closing.invoice_id != after_closing.invoice_id


def test_create_100_in_3x_returns_three_installments(pg_session: Session) -> None:
    ctx = _ctx(pg_session)

    rows = _create(ctx, _card(ctx, installments=3))

    assert [r.amount for r in rows] == [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")]
    assert [r.registration_date for r in rows] == [
        date(2026, 12, 6),
        date(2027, 1, 6),
        date(2027, 2, 6),
    ]
    assert [r.due_date for r in rows] == [date(2027, 1, 10), date(2027, 2, 10), date(2027, 3, 10)]
    invoices = _invoices(pg_session, ctx.card_id)
    assert [(i.reference_year, i.reference_month) for i in invoices] == [
        (2027, 1),
        (2027, 2),
        (2027, 3),
    ]
    assert [r.invoice_id for r in rows] == [i.invoice_id for i in invoices]
    group_ids = {r.installment_group_id for r in rows}
    assert len(group_ids) == 1 and None not in group_ids
    assert [r.installment_number for r in rows] == [1, 2, 3]
    assert {r.installment_total for r in rows} == {3}
    assert {r.description for r in rows} == {"Notebook"}
    assert {r.transaction_status for r in rows} == {TransactionStatus.NOT_PAID}


def test_create_into_paid_invoice_raises(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    pg_session.add(
        Invoice(  # type: ignore[call-arg]
            card_id=ctx.card_id,
            reference_year=2027,
            reference_month=1,
            closing_date=date(2027, 1, 5),
            due_date=date(2027, 1, 10),
            paid_at=date(2027, 1, 8),
        )
    )
    pg_session.commit()

    with pytest.raises(InvoiceAlreadyPaidException) as exc:
        _create(ctx, _card(ctx))

    assert exc.value.message == "A compra cairia em uma fatura já paga"


def test_edit_any_installment_regenerates_group(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    old = _create(ctx, _card(ctx, installments=3))
    old_ids = {r.transaction_id for r in old}

    new = _edit(ctx, old[1].transaction_id, _card(ctx, installments=2))

    assert len(new) == 2
    assert not old_ids & {r.transaction_id for r in new}
    assert all(_row(pg_session, i) is None for i in old_ids)
    assert [r.amount for r in new] == [Decimal("50.00"), Decimal("50.00")]
    assert [r.installment_number for r in new] == [1, 2]
    assert {r.installment_total for r in new} == {2}
    assert new[0].installment_group_id == new[1].installment_group_id is not None
    assert new[0].installment_group_id != old[0].installment_group_id
    # the March invoice lost its only purchase and is gone
    assert [(i.reference_year, i.reference_month) for i in _invoices(pg_session, ctx.card_id)] == [
        (2027, 1),
        (2027, 2),
    ]


def test_edit_installment_group_with_paid_invoice_raises(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    rows = _create(ctx, _card(ctx, installments=3))
    _pay_invoice(pg_session, rows[0].invoice_id)

    with pytest.raises(InvoiceAlreadyPaidException) as exc:
        _edit(ctx, rows[2].transaction_id, _card(ctx, amount="90.00"))

    assert exc.value.message == "A compra pertence a uma fatura paga e não pode ser alterada"
    assert all(_row(pg_session, r.transaction_id) is not None for r in rows)


def test_edit_single_card_purchase_keeps_id(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [created] = _create(ctx, _card(ctx))

    [edited] = _edit(ctx, created.transaction_id, _card(ctx, amount="80.00", description="X"))

    assert edited.transaction_id == created.transaction_id
    assert edited.amount == Decimal("80.00")
    assert edited.description == "X"
    assert edited.invoice_id == created.invoice_id


def test_edit_legacy_transaction_keeps_id(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [created] = _create(ctx, _legacy())

    [edited] = _edit(ctx, created.transaction_id, replace(_legacy(), amount=Decimal("120.00")))

    assert edited.transaction_id == created.transaction_id
    assert edited.amount == Decimal("120.00")
    assert edited.due_date == date(2026, 11, 25)
    assert edited.transaction_status == TransactionStatus.ALREADY_PAID
    assert edited.payment_method is None


def test_edit_cash_to_card_in_2x_returns_list(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [cash] = _create(ctx, _cash(ctx))

    rows = _edit(ctx, cash.transaction_id, _card(ctx, amount="20.00", installments=2))

    assert len(rows) == 2
    assert cash.transaction_id not in {r.transaction_id for r in rows}
    assert _row(pg_session, cash.transaction_id) is None
    assert {r.payment_method for r in rows} == {PaymentMethod.CREDIT_CARD}
    assert {r.account_id for r in rows} == {None}
    assert [r.amount for r in rows] == [Decimal("10.00"), Decimal("10.00")]


def test_delete_installment_deletes_whole_group_and_empty_invoices(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    rows = _create(ctx, _card(ctx, installments=3))

    _delete(ctx, rows[1].transaction_id)

    assert all(_row(pg_session, r.transaction_id) is None for r in rows)
    assert _invoices(pg_session, ctx.card_id) == []


def test_delete_purchase_in_paid_invoice_raises(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [row] = _create(ctx, _card(ctx))
    _pay_invoice(pg_session, row.invoice_id)

    with pytest.raises(InvoiceAlreadyPaidException) as exc:
        _delete(ctx, row.transaction_id)

    assert exc.value.message == "A compra pertence a uma fatura paga e não pode ser alterada"
    assert _row(pg_session, row.transaction_id) is not None


def test_get_edit_delete_other_users_transaction_raise_not_found(pg_session: Session) -> None:
    ctx = _ctx(pg_session)
    [row] = _create(ctx, _legacy())
    intruder = _username(pg_session, seed_user(pg_session))
    pg_session.commit()
    message = f"Transaction with id {row.transaction_id} not found"

    with pytest.raises(TransactionNotFoundException) as exc:
        _get(ctx, row.transaction_id, intruder)
    assert exc.value.message == message
    with pytest.raises(TransactionNotFoundException) as exc:
        _edit(ctx, row.transaction_id, _legacy("Hack"), username=intruder)
    assert exc.value.message == message
    with pytest.raises(TransactionNotFoundException) as exc:
        _delete(ctx, row.transaction_id, username=intruder)
    assert exc.value.message == message

    stored = _row(pg_session, row.transaction_id)
    assert stored is not None
    assert stored.description == "Aluguel"
    assert stored.user_id == ctx.user_id
    assert _get(ctx, row.transaction_id, ctx.username).transaction_id == row.transaction_id
