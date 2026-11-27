from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from sqlalchemy.orm import Session

from app.domain.entities.accounts import PartialUpdateAccount
from app.domain.entities.cards import CardSummary
from app.domain.value_objects.accounts import AccountType
from app.infra.database.orm_account import BankAccount
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction
from app.infra.repositories.accounts import AdapterAccountRepo
from app.infra.repositories.invoices import AdapterInvoiceRepo
from tests.conftest import seed_account, seed_card, seed_card_for, seed_user


def _executed_sql(session: MagicMock, call: int = -1) -> str:
    statement = session.execute.call_args_list[call].args[0]
    return str(statement.compile(compile_kwargs={"literal_binds": True}))


def _account_row() -> tuple[SimpleNamespace, SimpleNamespace]:
    account = SimpleNamespace(
        account_id=5,
        user_id=7,
        bank_id=1,
        account_type="checking",
        nickname="Principal",
        initial_balance=Decimal("-150.00"),
        initial_balance_date=date(2026, 11, 1),
    )
    bank = SimpleNamespace(
        bank_id=1, code=341, ispb="60701190", name="ITAÚ", full_name="Itaú Unibanco"
    )
    return account, bank


def test_fetch_one_is_scoped_to_user() -> None:
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None

    assert AdapterAccountRepo(session=session).fetch_one(account_id=5, user_id=7) is None

    sql = _executed_sql(session)
    assert "bank_account.account_id = 5" in sql
    assert "bank_account.user_id = 7" in sql
    assert "JOIN bank ON bank.bank_id = bank_account.bank_id" in sql


def test_fetch_one_maps_row_with_bank_and_current_balance() -> None:
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = _account_row()

    account = AdapterAccountRepo(session=session).fetch_one(account_id=5, user_id=7)

    assert account is not None
    assert account.account_type == AccountType.CHECKING
    assert account.bank.code == 341
    assert account.current_balance == Decimal("-150.00")


def test_fetch_all_is_scoped_to_user_and_paginated() -> None:
    session = MagicMock()
    session.execute.return_value.scalar.return_value = 0
    session.execute.return_value.all.return_value = []

    items, total = AdapterAccountRepo(session=session).fetch_all(user_id=7, limit=10, offset=20)

    assert (items, total) == ([], 0)
    count_sql = _executed_sql(session, call=0)
    page_sql = _executed_sql(session, call=1)
    assert "bank_account.user_id = 7" in count_sql
    assert "bank_account.user_id = 7" in page_sql
    assert "ORDER BY bank_account.account_id ASC" in page_sql
    assert "LIMIT 10 OFFSET 20" in page_sql


def test_update_changes_only_given_fields_and_is_scoped() -> None:
    session = MagicMock()
    account, bank = _account_row()
    session.execute.return_value.scalar_one.return_value = account
    session.execute.return_value.one_or_none.return_value = (account, bank)

    AdapterAccountRepo(session=session).update(
        account_id=5, user_id=7, edit_account=PartialUpdateAccount(nickname="Reserva")
    )

    assert account.nickname == "Reserva"
    assert account.account_type == "checking"
    assert account.initial_balance == Decimal("-150.00")
    assert "bank_account.user_id = 7" in _executed_sql(session, call=0)
    session.commit.assert_called_once()


def test_delete_is_scoped_to_user() -> None:
    session = MagicMock()
    account, _ = _account_row()
    session.execute.return_value.scalar_one.return_value = account

    AdapterAccountRepo(session=session).delete(account_id=5, user_id=7)

    assert "bank_account.user_id = 7" in _executed_sql(session)
    session.delete.assert_called_once_with(account)
    session.commit.assert_called_once()


def test_update_with_clear_nickname_sets_it_to_none() -> None:
    session = MagicMock()
    account, bank = _account_row()
    session.execute.return_value.scalar_one.return_value = account
    session.execute.return_value.one_or_none.return_value = (account, bank)

    AdapterAccountRepo(session=session).update(
        account_id=5, user_id=7, edit_account=PartialUpdateAccount(clear_nickname=True)
    )

    assert account.nickname is None


def test_fetch_all_loads_cards_with_one_query(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    first = seed_account(pg_session, user_id)
    second = seed_account(pg_session, user_id)
    without_cards = seed_account(pg_session, user_id)
    a = seed_card_for(pg_session, user_id, first, name="A")
    b = seed_card_for(pg_session, user_id, first, name="B")
    c = seed_card_for(pg_session, user_id, second, name="C")
    repo = AdapterAccountRepo(session=pg_session)

    with patch.object(pg_session, "execute", wraps=pg_session.execute) as spy:
        accounts, total = repo.fetch_all(user_id=user_id, limit=10, offset=0)

    assert spy.call_count == 4  # count + page + cards + balances of the page
    assert total == 3
    by_id = {account.account_id: account for account in accounts}
    assert [card.card_id for card in by_id[first].cards] == [a, b]
    assert by_id[second].cards == (CardSummary(card_id=c, name="C", last_four_digits="1234"),)
    assert by_id[without_cards].cards == ()


def test_fetch_one_loads_cards(pg_session: Session) -> None:
    user_id, account_id, card_id = seed_card(pg_session)

    account = AdapterAccountRepo(session=pg_session).fetch_one(
        account_id=account_id, user_id=user_id
    )

    assert account is not None
    assert [card.card_id for card in account.cards] == [card_id]


def _add_movement(
    session: Session,
    user_id: int,
    description: str,
    amount: str,
    type_of_transaction: str = "expense",
    status: str = "already_paid",
    payment_method: str | None = "pix",
    account_id: int | None = None,
    card_id: int | None = None,
    invoice_id: int | None = None,
    registration_date: date = date(2026, 11, 10),
) -> int:
    transaction = Transaction(  # type: ignore[call-arg]
        description=description,
        amount=Decimal(amount),
        type_of_transaction=type_of_transaction,
        registration_date=registration_date,
        due_date=registration_date if type_of_transaction == "expense" else None,
        user_id=user_id,
        category_id=None,
        status=status,
        payment_method=payment_method,
        account_id=account_id,
        card_id=card_id,
        invoice_id=invoice_id,
    )
    session.add(transaction)
    session.flush()
    return transaction.transaction_id


def _add_invoice(session: Session, card_id: int, paid_at: date | None = None) -> int:
    invoice = Invoice(  # type: ignore[call-arg]
        card_id=card_id,
        reference_year=2026,
        reference_month=12,
        closing_date=date(2026, 12, 5),
        due_date=date(2026, 12, 10),
        paid_at=paid_at,
    )
    session.add(invoice)
    session.flush()
    return invoice.invoice_id


def _balance(session: Session, user_id: int, account_id: int) -> Decimal:
    account = AdapterAccountRepo(session=session).fetch_one(account_id=account_id, user_id=user_id)
    assert account is not None
    return account.current_balance


def _set_initial(session: Session, account_id: int, amount: str, when: date) -> None:
    account = session.get(BankAccount, account_id)
    assert account is not None
    account.initial_balance = Decimal(amount)
    account.initial_balance_date = when
    session.flush()


def test_balance_initial_only(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    _set_initial(pg_session, account_id, "123.45", date(2026, 11, 1))

    assert _balance(pg_session, user_id, account_id) == Decimal("123.45")


def test_balance_adds_received_income_and_subtracts_paid_expenses(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    _add_movement(
        pg_session,
        user_id,
        "Salario",
        "1000.00",
        type_of_transaction="income",
        status="received",
        account_id=account_id,
    )
    _add_movement(
        pg_session, user_id, "Mercado", "200.00", payment_method="cash", account_id=account_id
    )

    assert _balance(pg_session, user_id, account_id) == Decimal("800.00")


def test_balance_ignores_not_paid_and_paying(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    _add_movement(pg_session, user_id, "Luz", "50.00", status="not_paid", account_id=account_id)
    _add_movement(pg_session, user_id, "Agua", "30.00", status="paying", account_id=account_id)

    assert _balance(pg_session, user_id, account_id) == Decimal("0.00")


def test_balance_ignores_transactions_without_payment_method(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    _add_movement(
        pg_session, user_id, "Legado", "70.00", payment_method=None, account_id=account_id
    )

    assert _balance(pg_session, user_id, account_id) == Decimal("0.00")


def test_balance_ignores_movements_before_initial_balance_date(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    _add_movement(
        pg_session,
        user_id,
        "Antes",
        "90.00",
        account_id=account_id,
        registration_date=date(2026, 10, 31),
    )
    _add_movement(
        pg_session,
        user_id,
        "No dia",
        "10.00",
        account_id=account_id,
        registration_date=date(2026, 11, 1),
    )

    assert _balance(pg_session, user_id, account_id) == Decimal("-10.00")


def test_balance_card_purchases_count_only_after_invoice_paid(pg_session: Session) -> None:
    user_id, account_id, card_id = seed_card(pg_session)
    invoice_id = _add_invoice(pg_session, card_id)
    _add_movement(
        pg_session,
        user_id,
        "TV",
        "300.00",
        status="not_paid",
        payment_method="credit_card",
        card_id=card_id,
        invoice_id=invoice_id,
    )

    assert _balance(pg_session, user_id, account_id) == Decimal("0.00")

    AdapterInvoiceRepo(session=pg_session).pay(invoice_id=invoice_id, paid_at=date(2026, 12, 9))
    pg_session.expire_all()

    assert _balance(pg_session, user_id, account_id) == Decimal("-300.00")


def test_balance_card_purchase_uses_paid_at_for_cutoff(pg_session: Session) -> None:
    user_id, account_id, card_id = seed_card(pg_session)
    _set_initial(pg_session, account_id, "0.00", date(2026, 12, 15))
    invoice_id = _add_invoice(pg_session, card_id, paid_at=date(2026, 12, 9))
    _add_movement(
        pg_session,
        user_id,
        "TV",
        "300.00",
        payment_method="credit_card",
        card_id=card_id,
        invoice_id=invoice_id,
        registration_date=date(2026, 12, 20),
    )

    assert _balance(pg_session, user_id, account_id) == Decimal("0.00")


def test_balance_of_other_account_unaffected(pg_session: Session) -> None:
    user_id, account_id, card_id = seed_card(pg_session)
    other = seed_account(pg_session, user_id)
    invoice_id = _add_invoice(pg_session, card_id, paid_at=date(2026, 12, 9))
    _add_movement(
        pg_session,
        user_id,
        "TV",
        "300.00",
        payment_method="credit_card",
        card_id=card_id,
        invoice_id=invoice_id,
    )
    _add_movement(pg_session, user_id, "Mercado", "20.00", account_id=account_id)

    assert _balance(pg_session, user_id, account_id) == Decimal("-320.00")
    assert _balance(pg_session, user_id, other) == Decimal("0.00")


def test_balance_float_sums_are_rounded_to_cents(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    for description, amount in (("A", "0.1"), ("B", "0.2")):
        _add_movement(
            pg_session,
            user_id,
            description,
            amount,
            type_of_transaction="income",
            status="received",
            account_id=account_id,
        )

    balance = _balance(pg_session, user_id, account_id)

    assert balance == Decimal("0.30")
    assert str(balance) == "0.30"


def test_fetch_all_balances_per_account(pg_session: Session) -> None:
    user_id, first, card_id = seed_card(pg_session)
    second = seed_account(pg_session, user_id)
    third = seed_account(pg_session, user_id)
    _set_initial(pg_session, third, "50.00", date(2026, 11, 1))
    invoice_id = _add_invoice(pg_session, card_id, paid_at=date(2026, 12, 9))
    _add_movement(
        pg_session,
        user_id,
        "TV",
        "300.00",
        payment_method="credit_card",
        card_id=card_id,
        invoice_id=invoice_id,
    )
    _add_movement(
        pg_session,
        user_id,
        "Salario",
        "1000.00",
        type_of_transaction="income",
        status="received",
        account_id=second,
    )

    accounts, _ = AdapterAccountRepo(session=pg_session).fetch_all(
        user_id=user_id, limit=10, offset=0
    )

    balances = {account.account_id: account.current_balance for account in accounts}
    assert balances == {
        first: Decimal("-300.00"),
        second: Decimal("1000.00"),
        third: Decimal("50.00"),
    }


def test_has_transactions(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    used = seed_account(pg_session, user_id)
    unused = seed_account(pg_session, user_id)
    _add_movement(pg_session, user_id, "Mercado", "20.00", account_id=used)
    repo = AdapterAccountRepo(session=pg_session)

    assert repo.has_transactions(account_id=used) is True
    assert repo.has_transactions(account_id=unused) is False
