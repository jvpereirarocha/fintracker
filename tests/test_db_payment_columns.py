from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.value_objects.transactions import TransactionStatus, TypeOfTransaction
from app.infra.database.orm_transaction import Transaction
from tests.conftest import seed_account, seed_card_for, seed_category, seed_user


def _expense(
    user_id: int,
    category_id: int,
    description: str = "iFood",
    **kwargs: Any,
) -> Transaction:
    return Transaction(  # type: ignore[call-arg]
        description=description,
        amount=Decimal("50.00"),
        type_of_transaction=TypeOfTransaction.EXPENSE,
        registration_date=date(2026, 11, 1),
        due_date=date(2026, 12, 10),
        user_id=user_id,
        category_id=category_id,
        status=TransactionStatus.NOT_PAID,
        **kwargs,
    )


def test_two_card_purchases_same_description_same_due_date_are_accepted(
    pg_session: Session,
) -> None:
    user_id = seed_user(pg_session)
    category_id = seed_category(pg_session)
    account_id = seed_account(pg_session, user_id)
    card_id = seed_card_for(pg_session, user_id, account_id)
    for _ in range(2):
        pg_session.add(
            _expense(user_id, category_id, payment_method="credit_card", card_id=card_id)
        )
    pg_session.flush()


@pytest.mark.parametrize("second_method", [None, "pix"])
def test_two_equal_non_card_expenses_same_due_date_still_conflict(
    pg_session: Session, second_method: str | None
) -> None:
    user_id = seed_user(pg_session)
    category_id = seed_category(pg_session)
    account_id = seed_account(pg_session, user_id)
    pg_session.add(_expense(user_id, category_id))
    pg_session.flush()
    extra: dict[str, Any] = {"account_id": account_id} if second_method else {}
    pg_session.add(_expense(user_id, category_id, payment_method=second_method, **extra))
    with pytest.raises(IntegrityError):
        pg_session.flush()


def test_unknown_payment_method_is_rejected(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    category_id = seed_category(pg_session)
    pg_session.add(_expense(user_id, category_id, payment_method="boleto"))
    with pytest.raises(IntegrityError):
        pg_session.flush()


def test_installment_number_above_total_is_rejected(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    category_id = seed_category(pg_session)
    pg_session.add(_expense(user_id, category_id, installment_number=3, installment_total=2))
    with pytest.raises(IntegrityError):
        pg_session.flush()
