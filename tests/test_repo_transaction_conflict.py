from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.api.handlers import get_status_code_by_exception_type
from app.domain.entities.transactions import TransactionChanges, TransactionRow
from app.domain.exceptions.base import ExceptionType
from app.domain.exceptions.transactions import TransactionAlreadyExistsException
from app.domain.value_objects.transactions import TransactionStatus, TypeOfTransaction
from app.infra.repositories.transactions import AdapterTransactionRepo


def _new_expense() -> TransactionRow:
    return TransactionRow(
        description="Lanche",
        amount=Decimal("20.00"),
        type_of_transaction=TypeOfTransaction.EXPENSE,
        status=TransactionStatus.ALREADY_PAID,
        registration_date=date(2026, 10, 26),
        due_date=date(2026, 10, 26),
        category_id=1,
    )


def test_apply_raises_conflict_and_rolls_back_on_integrity_error():
    session = MagicMock()
    session.commit.side_effect = IntegrityError("INSERT ...", params=None, orig=Exception())
    repo = AdapterTransactionRepo(session=session)

    with pytest.raises(TransactionAlreadyExistsException) as exc_info:
        repo.apply(TransactionChanges(user_id=1, rows=(_new_expense(),)))

    assert exc_info.value.type == ExceptionType.CONFLICT
    session.rollback.assert_called_once()
    session.refresh.assert_not_called()


def test_apply_raises_conflict_when_flush_hits_unique_index():
    session = MagicMock()
    session.flush.side_effect = IntegrityError("INSERT ...", params=None, orig=Exception())
    repo = AdapterTransactionRepo(session=session)

    with pytest.raises(TransactionAlreadyExistsException):
        repo.apply(TransactionChanges(user_id=1, rows=(_new_expense(),)))

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_conflict_exception_type_maps_to_http_409():
    assert get_status_code_by_exception_type(exception_type=ExceptionType.CONFLICT) == 409
