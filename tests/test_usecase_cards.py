import asyncio
from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.accounts import SaveAccount
from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import CardEntity, PartialUpdateCard, SaveCard
from app.domain.exceptions.accounts import AccountNotFoundException
from app.domain.exceptions.cards import CardHasInvoicesException, CardNotFoundException
from app.domain.value_objects.accounts import AccountType
from app.domain.value_objects.pagination import PaginationParams
from app.usecases.cards.create_card import CreateCardUseCase
from app.usecases.cards.delete_card import DeleteCardUseCase
from app.usecases.cards.edit_card import UpdateCardUseCase
from app.usecases.cards.list_cards import GetOneCardUseCase, ListCardsUseCase
from tests.fakes import FakeAccountRepo, FakeBankRepo, FakeCardRepo, FakeUserRepo


@pytest.fixture
def account_repo() -> FakeAccountRepo:
    banks = FakeBankRepo(
        banks=[BankEntity(bank_id=1, code=341, ispb="60701190", name="ITAÚ", full_name="Itaú")]
    )
    return FakeAccountRepo(bank_repo=banks)


@pytest.fixture
def card_repo() -> FakeCardRepo:
    return FakeCardRepo()


def _account(account_repo: FakeAccountRepo, user_id: int) -> int:
    new = SaveAccount(
        bank_id=1,
        account_type=AccountType.CHECKING,
        nickname=None,
        initial_balance=Decimal("0"),
        initial_balance_date=date(2026, 11, 1),
    )
    return account_repo.save(new_account=new, user_id=user_id).account_id


def _new_card(account_id: int, name: str = "Nubank") -> SaveCard:
    return SaveCard(
        account_id=account_id,
        name=name,
        last_four_digits="1234",
        closing_day=5,
        due_day=10,
        credit_limit=Decimal("5000.00"),
    )


def _create(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo, new_card: SaveCard, user_id: int = 1
) -> CardEntity:
    use_case = CreateCardUseCase(
        user_repo=FakeUserRepo(user_id=user_id), account_repo=account_repo, card_repo=card_repo
    )
    return asyncio.run(use_case.execute(new_card=new_card, username="me"))


def test_create_card_returns_saved_card(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    account_id = _account(account_repo, user_id=1)

    card = _create(account_repo, card_repo, _new_card(account_id))

    assert card.user_id == 1
    assert card.account_id == account_id
    assert card_repo.cards[card.card_id] == card


def test_create_card_with_other_users_account_raises_not_found(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    others_account = _account(account_repo, user_id=2)

    with pytest.raises(AccountNotFoundException):
        _create(account_repo, card_repo, _new_card(others_account), user_id=1)
    assert card_repo.cards == {}


def test_get_card_of_other_user_raises_not_found(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    card = _create(account_repo, card_repo, _new_card(_account(account_repo, user_id=1)))
    use_case = GetOneCardUseCase(user_repo=FakeUserRepo(user_id=2), card_repo=card_repo)

    with pytest.raises(CardNotFoundException):
        asyncio.run(use_case.execute(card_id=card.card_id, username="other"))


def test_list_cards_filters_by_account(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    first = _account(account_repo, user_id=1)
    second = _account(account_repo, user_id=1)
    a = _create(account_repo, card_repo, _new_card(first, "A"))
    _create(account_repo, card_repo, _new_card(second, "B"))
    use_case = ListCardsUseCase(user_repo=FakeUserRepo(user_id=1), card_repo=card_repo)

    page = asyncio.run(
        use_case.execute(
            username="me", pagination=PaginationParams(page=1, page_size=10), account_id=first
        )
    )

    assert page.items == [a]
    assert page.total_count == 1


def test_update_card_to_other_users_account_raises_not_found(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    card = _create(account_repo, card_repo, _new_card(_account(account_repo, user_id=1)))
    others_account = _account(account_repo, user_id=2)
    use_case = UpdateCardUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, card_repo=card_repo
    )

    with pytest.raises(AccountNotFoundException):
        asyncio.run(
            use_case.execute(
                card_id=card.card_id,
                edit_card=PartialUpdateCard(account_id=others_account),
                username="me",
            )
        )
    assert card_repo.cards[card.card_id].account_id == card.account_id


def test_update_card_changes_fields(account_repo: FakeAccountRepo, card_repo: FakeCardRepo) -> None:
    card = _create(account_repo, card_repo, _new_card(_account(account_repo, user_id=1)))
    use_case = UpdateCardUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, card_repo=card_repo
    )

    updated = asyncio.run(
        use_case.execute(
            card_id=card.card_id,
            edit_card=PartialUpdateCard(closing_day=28, clear_credit_limit=True),
            username="me",
        )
    )

    assert updated.closing_day == 28
    assert updated.credit_limit is None


def test_delete_card_with_invoices_raises_bad_request(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    card = _create(account_repo, card_repo, _new_card(_account(account_repo, user_id=1)))
    card_repo.invoice_card_ids.add(card.card_id)
    use_case = DeleteCardUseCase(user_repo=FakeUserRepo(user_id=1), card_repo=card_repo)

    with pytest.raises(CardHasInvoicesException):
        asyncio.run(use_case.execute(card_id=card.card_id, username="me"))
    assert card.card_id in card_repo.cards


def test_delete_card_without_invoices_removes_it(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    card = _create(account_repo, card_repo, _new_card(_account(account_repo, user_id=1)))
    use_case = DeleteCardUseCase(user_repo=FakeUserRepo(user_id=1), card_repo=card_repo)

    asyncio.run(use_case.execute(card_id=card.card_id, username="me"))

    assert card_repo.cards == {}


def test_delete_card_of_other_user_raises_not_found(
    account_repo: FakeAccountRepo, card_repo: FakeCardRepo
) -> None:
    card = _create(account_repo, card_repo, _new_card(_account(account_repo, user_id=1)))
    use_case = DeleteCardUseCase(user_repo=FakeUserRepo(user_id=2), card_repo=card_repo)

    with pytest.raises(CardNotFoundException):
        asyncio.run(use_case.execute(card_id=card.card_id, username="other"))
    assert card.card_id in card_repo.cards
