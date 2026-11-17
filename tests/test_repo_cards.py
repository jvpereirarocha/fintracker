from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain.entities.cards import PartialUpdateCard, SaveCard
from app.infra.database.orm_invoice import Invoice
from app.infra.repositories.cards import AdapterCardRepo
from tests.conftest import seed_account, seed_card, seed_user


def _new_card(account_id: int, name: str = "Nubank") -> SaveCard:
    return SaveCard(
        account_id=account_id,
        name=name,
        last_four_digits="1234",
        closing_day=5,
        due_day=10,
        credit_limit=Decimal("5000.00"),
    )


def test_save_and_fetch_one_round_trip(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    repo = AdapterCardRepo(session=pg_session)

    saved = repo.save(new_card=_new_card(account_id), user_id=user_id)

    fetched = repo.fetch_one(card_id=saved.card_id, user_id=user_id)
    assert fetched == saved
    assert fetched.account_id == account_id
    assert fetched.credit_limit == Decimal("5000.00")
    assert fetched.last_four_digits == "1234"
    assert (fetched.closing_day, fetched.due_day) == (5, 10)


def test_fetch_one_of_other_user_returns_none(pg_session: Session) -> None:
    _, _, card_id = seed_card(pg_session)
    other_user = seed_user(pg_session)

    assert (
        AdapterCardRepo(session=pg_session).fetch_one(card_id=card_id, user_id=other_user) is None
    )


def test_fetch_all_filters_by_account_and_counts(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    first = seed_account(pg_session, user_id)
    second = seed_account(pg_session, user_id)
    repo = AdapterCardRepo(session=pg_session)
    a = repo.save(new_card=_new_card(first, "A"), user_id=user_id)
    b = repo.save(new_card=_new_card(first, "B"), user_id=user_id)
    repo.save(new_card=_new_card(second, "C"), user_id=user_id)
    seed_card(pg_session)  # another user's card never shows up

    page, total = repo.fetch_all(user_id=user_id, account_id=first, limit=10, offset=0)
    assert [card.card_id for card in page] == [a.card_id, b.card_id]
    assert total == 2

    page, total = repo.fetch_all(user_id=user_id, account_id=None, limit=1, offset=1)
    assert [card.card_id for card in page] == [b.card_id]
    assert total == 3


def test_update_clears_credit_limit_and_keeps_omitted_fields(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    repo = AdapterCardRepo(session=pg_session)
    saved = repo.save(new_card=_new_card(account_id), user_id=user_id)

    updated = repo.update(
        card_id=saved.card_id,
        user_id=user_id,
        edit_card=PartialUpdateCard(name="Roxinho", due_day=15, clear_credit_limit=True),
    )

    assert updated.name == "Roxinho"
    assert updated.due_day == 15
    assert updated.credit_limit is None
    assert updated.last_four_digits == "1234"
    assert updated.closing_day == 5


def test_delete_removes_card(pg_session: Session) -> None:
    user_id, _, card_id = seed_card(pg_session)
    repo = AdapterCardRepo(session=pg_session)

    repo.delete(card_id=card_id, user_id=user_id)

    assert repo.fetch_one(card_id=card_id, user_id=user_id) is None


def test_has_invoices_and_account_has_cards(pg_session: Session) -> None:
    user_id = seed_user(pg_session)
    account_id = seed_account(pg_session, user_id)
    repo = AdapterCardRepo(session=pg_session)
    assert repo.account_has_cards(account_id=account_id) is False

    card = repo.save(new_card=_new_card(account_id), user_id=user_id)
    assert repo.account_has_cards(account_id=account_id) is True
    assert repo.has_invoices(card_id=card.card_id) is False

    pg_session.add(
        Invoice(
            card_id=card.card_id,
            reference_year=2026,
            reference_month=12,
            closing_date=date(2026, 12, 5),
            due_date=date(2026, 12, 10),
        )
    )
    pg_session.flush()
    assert repo.has_invoices(card_id=card.card_id) is True
