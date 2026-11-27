import asyncio
from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.accounts import PartialUpdateAccount, SaveAccount
from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import SaveCard
from app.domain.exceptions.accounts import (
    AccountHasCardsException,
    AccountHasTransactionsException,
    AccountNotFoundException,
)
from app.domain.exceptions.banks import BankNotFoundException
from app.domain.exceptions.users import UserNotFoundException
from app.domain.value_objects.accounts import AccountType
from app.domain.value_objects.pagination import PaginationParams
from app.usecases.accounts.create_account import CreateAccountUseCase
from app.usecases.accounts.delete_account import DeleteAccountUseCase
from app.usecases.accounts.edit_account import UpdateAccountUseCase
from app.usecases.accounts.list_accounts import GetOneAccountUseCase, ListAccountsUseCase
from tests.fakes import FakeAccountRepo, FakeBankRepo, FakeCardRepo, FakeUserRepo

NEW = SaveAccount(
    bank_id=1,
    account_type=AccountType.CHECKING,
    nickname="Principal",
    initial_balance=Decimal("-150.00"),
    initial_balance_date=date(2026, 11, 1),
)


@pytest.fixture
def bank_repo() -> FakeBankRepo:
    return FakeBankRepo(
        banks=[
            BankEntity(bank_id=1, code=341, ispb="60701190", name="ITAÚ", full_name="Itaú"),
            BankEntity(bank_id=2, code=260, ispb="18236120", name="NU", full_name="Nubank"),
        ]
    )


@pytest.fixture
def account_repo(bank_repo: FakeBankRepo) -> FakeAccountRepo:
    return FakeAccountRepo(bank_repo=bank_repo)


def _create(account_repo: FakeAccountRepo, bank_repo: FakeBankRepo, user_id: int = 1, new=NEW):  # type: ignore[no-untyped-def]
    use_case = CreateAccountUseCase(
        user_repo=FakeUserRepo(user_id=user_id), account_repo=account_repo, bank_repo=bank_repo
    )
    return asyncio.run(use_case.execute(new_account=new, username="me"))


def test_create_account_returns_entity_with_bank_and_balance(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    account = _create(account_repo, bank_repo)

    assert account.user_id == 1
    assert account.bank.bank_id == 1
    assert account.current_balance == Decimal("-150.00")


def test_create_account_with_unknown_bank_raises_bank_not_found(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    unknown_bank = SaveAccount(
        bank_id=99,
        account_type=AccountType.SAVINGS,
        nickname=None,
        initial_balance=Decimal("0"),
        initial_balance_date=date(2026, 11, 1),
    )
    with pytest.raises(BankNotFoundException):
        _create(account_repo, bank_repo, new=unknown_bank)
    assert account_repo.accounts == {}


def test_unknown_user_raises_user_not_found(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    with pytest.raises(UserNotFoundException):
        _create(account_repo, bank_repo, user_id=None)  # type: ignore[arg-type]


def test_get_account_returns_own_account(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo)
    use_case = GetOneAccountUseCase(user_repo=FakeUserRepo(user_id=1), account_repo=account_repo)

    assert asyncio.run(use_case.execute(account_id=created.account_id, username="me")) == created


def test_get_account_of_other_user_raises_not_found(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo, user_id=1)
    use_case = GetOneAccountUseCase(user_repo=FakeUserRepo(user_id=2), account_repo=account_repo)

    with pytest.raises(AccountNotFoundException):
        asyncio.run(use_case.execute(account_id=created.account_id, username="other"))


def test_update_account_of_other_user_raises_not_found(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo, user_id=1)
    use_case = UpdateAccountUseCase(
        user_repo=FakeUserRepo(user_id=2), account_repo=account_repo, bank_repo=bank_repo
    )

    with pytest.raises(AccountNotFoundException):
        asyncio.run(
            use_case.execute(
                account_id=created.account_id,
                edit_account=PartialUpdateAccount(nickname="x"),
                username="other",
            )
        )
    assert account_repo.accounts[created.account_id].nickname == "Principal"


def test_delete_account_of_other_user_raises_not_found(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo, user_id=1)
    use_case = DeleteAccountUseCase(
        user_repo=FakeUserRepo(user_id=2), account_repo=account_repo, card_repo=FakeCardRepo()
    )

    with pytest.raises(AccountNotFoundException):
        asyncio.run(use_case.execute(account_id=created.account_id, username="other"))
    assert created.account_id in account_repo.accounts


def test_delete_own_account_removes_it(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo)
    use_case = DeleteAccountUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, card_repo=FakeCardRepo()
    )

    asyncio.run(use_case.execute(account_id=created.account_id, username="me"))

    assert account_repo.accounts == {}


def test_update_account_with_unknown_bank_raises_bank_not_found(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo)
    use_case = UpdateAccountUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, bank_repo=bank_repo
    )

    with pytest.raises(BankNotFoundException):
        asyncio.run(
            use_case.execute(
                account_id=created.account_id,
                edit_account=PartialUpdateAccount(bank_id=99),
                username="me",
            )
        )


def test_update_account_changes_only_given_fields(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo)
    use_case = UpdateAccountUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, bank_repo=bank_repo
    )

    updated = asyncio.run(
        use_case.execute(
            account_id=created.account_id,
            edit_account=PartialUpdateAccount(nickname="Reserva", bank_id=2),
            username="me",
        )
    )

    assert updated.nickname == "Reserva"
    assert updated.bank.bank_id == 2
    assert updated.account_type == AccountType.CHECKING
    assert updated.initial_balance == Decimal("-150.00")


def test_list_accounts_paginates_only_own_accounts(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    for _ in range(3):
        _create(account_repo, bank_repo, user_id=1)
    _create(account_repo, bank_repo, user_id=2)
    use_case = ListAccountsUseCase(user_repo=FakeUserRepo(user_id=1), account_repo=account_repo)

    page = asyncio.run(
        use_case.execute(username="me", pagination=PaginationParams(page=2, page_size=2))
    )

    assert len(page.items) == 1
    assert page.total_count == 3
    assert page.page == 2
    assert all(account.user_id == 1 for account in page.items)


def test_delete_account_with_cards_raises_bad_request(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo)
    card_repo = FakeCardRepo()
    card_repo.save(
        new_card=SaveCard(
            account_id=created.account_id,
            name="Visa",
            last_four_digits=None,
            closing_day=5,
            due_day=10,
            credit_limit=None,
        ),
        user_id=1,
    )
    use_case = DeleteAccountUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, card_repo=card_repo
    )

    with pytest.raises(AccountHasCardsException):
        asyncio.run(use_case.execute(account_id=created.account_id, username="me"))
    assert created.account_id in account_repo.accounts


def test_delete_account_with_transactions_raises_bad_request(
    account_repo: FakeAccountRepo, bank_repo: FakeBankRepo
) -> None:
    created = _create(account_repo, bank_repo)
    account_repo.transaction_account_ids.add(created.account_id)
    use_case = DeleteAccountUseCase(
        user_repo=FakeUserRepo(user_id=1), account_repo=account_repo, card_repo=FakeCardRepo()
    )

    with pytest.raises(AccountHasTransactionsException) as error:
        asyncio.run(use_case.execute(account_id=created.account_id, username="me"))
    assert error.value.message == "A conta possui transações vinculadas e não pode ser excluída"
    assert created.account_id in account_repo.accounts
