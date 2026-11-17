from unittest.mock import MagicMock

from app.infra.repositories.banks import AdapterBankRepo


def _session() -> MagicMock:
    session = MagicMock()
    session.execute.return_value.scalars.return_value.all.return_value = []
    session.execute.return_value.scalar_one_or_none.return_value = None
    return session


def _executed_sql(session: MagicMock) -> str:
    statement = session.execute.call_args.args[0]
    return str(statement.compile(compile_kwargs={"literal_binds": True}))


def test_search_by_name_normalizes_accents_and_case() -> None:
    session = _session()

    AdapterBankRepo(session=session).search(search="  Itaú ")

    sql = _executed_sql(session)
    assert "bank.search_name LIKE" in sql
    assert "itau" in sql
    assert "Itaú" not in sql


def test_search_by_digits_filters_by_code() -> None:
    session = _session()

    AdapterBankRepo(session=session).search(search="341")

    sql = _executed_sql(session)
    assert "bank.code = 341" in sql
    assert "search_name LIKE" not in sql


def test_search_without_term_lists_all_ordered_by_code_then_name() -> None:
    session = _session()

    AdapterBankRepo(session=session).search(search=None)

    sql = _executed_sql(session)
    assert "WHERE" not in sql
    assert "ORDER BY bank.code ASC NULLS LAST, bank.name ASC" in sql


def test_blank_search_lists_all() -> None:
    session = _session()

    AdapterBankRepo(session=session).search(search="   ")

    assert "WHERE" not in _executed_sql(session)


def test_get_by_id_returns_none_when_missing() -> None:
    session = _session()

    assert AdapterBankRepo(session=session).get_by_id(bank_id=9) is None
    assert "bank.bank_id = 9" in _executed_sql(session)
