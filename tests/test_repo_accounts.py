from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from sqlalchemy.orm import Session

from app.domain.entities.accounts import PartialUpdateAccount
from app.domain.entities.cards import CardSummary
from app.domain.value_objects.accounts import AccountType
from app.infra.repositories.accounts import AdapterAccountRepo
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

    assert spy.call_count == 3  # count + page + cards of the page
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
