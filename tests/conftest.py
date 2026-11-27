from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.infra.configs.settings import Settings
from app.infra.database.orm_account import BankAccount
from app.infra.database.orm_bank import Bank
from app.infra.database.orm_card import CreditCard
from app.infra.database.orm_category import Category
from app.infra.database.orm_user import User


@pytest.fixture
def pg_session() -> Iterator[Session]:
    """
    Session on the real test Postgres (`make test`), inside an outer transaction that is
    rolled back at the end: nothing persists, and repo commit() calls only release savepoints
    """
    engine = sqlalchemy.create_engine(Settings().DATABASE_URL)  # type: ignore[call-arg]
    try:
        connection = engine.connect()
    except OperationalError:
        engine.dispose()
        pytest.skip("Postgres not available")
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()
        engine.dispose()


def seed_user(session: Session) -> int:
    suffix = uuid4().hex
    user = User(
        username=f"user_{suffix}",
        password_hash=b"x",
        email=f"{suffix}@example.com",
        updated_at=datetime.now(),
    )
    session.add(user)
    session.flush()
    return user.user_id


def seed_account(session: Session, user_id: int) -> int:
    bank = Bank(
        code=None,
        ispb=uuid4().hex[:8],
        name="BANCO TESTE",
        full_name="Banco Teste S.A.",
        search_name="banco teste",
    )
    session.add(bank)
    session.flush()
    account = BankAccount(
        user_id=user_id,
        bank_id=bank.bank_id,
        account_type="checking",
        nickname=None,
        initial_balance=Decimal("0.00"),
        initial_balance_date=date(2026, 11, 1),
    )
    session.add(account)
    session.flush()
    return account.account_id


def seed_card_for(session: Session, user_id: int, account_id: int, name: str = "Visa") -> int:
    card = CreditCard(
        user_id=user_id,
        account_id=account_id,
        name=name,
        last_four_digits="1234",
        closing_day=5,
        due_day=10,
        credit_limit=None,
    )
    session.add(card)
    session.flush()
    return card.card_id


def seed_card(session: Session) -> tuple[int, int, int]:
    """(user_id, account_id, card_id) of a fresh user with one account and one card"""
    user_id = seed_user(session)
    account_id = seed_account(session, user_id)
    return user_id, account_id, seed_card_for(session, user_id, account_id)


def seed_category(session: Session) -> int:
    category = Category(  # type: ignore[call-arg]
        name="Teste", description="Categoria de teste", updated_at=datetime.now()
    )
    session.add(category)
    session.flush()
    return category.category_id


def username_of(session: Session, user_id: int) -> str:
    return session.scalars(select(User.username).where(User.user_id == user_id)).one()


def api_client(pg_session: Session, username: str) -> TestClient:
    """TestClient on the real app, using `pg_session` and logged in as `username`.
    The overrides it sets are cleared after each test by the autouse
    `_clear_dependency_overrides` fixture"""
    from app.api.dependencies.base import get_current_user, get_db
    from app.main import app

    def _db() -> Iterator[Session]:
        yield pg_session

    def _user(request: Request) -> SimpleNamespace:
        request.state.user = SimpleNamespace(sub=username)
        return request.state.user

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = _user
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clear_dependency_overrides() -> Iterator[None]:
    yield
    from app.main import app

    app.dependency_overrides.clear()
