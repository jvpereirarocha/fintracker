from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app.api.dependencies.accounts import (
    get_create_account_use_case,
    get_delete_account_use_case,
    get_list_accounts_use_case,
    get_one_account_use_case,
    get_update_account_use_case,
)
from app.api.dependencies.base import get_current_user
from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import SaveCard
from app.main import app
from app.usecases.accounts.create_account import CreateAccountUseCase
from app.usecases.accounts.delete_account import DeleteAccountUseCase
from app.usecases.accounts.edit_account import UpdateAccountUseCase
from app.usecases.accounts.list_accounts import GetOneAccountUseCase, ListAccountsUseCase
from tests.fakes import FakeAccountRepo, FakeBankRepo, FakeCardRepo, FakeUserRepo

VALID: dict[str, Any] = {
    "bankId": 1,
    "accountType": "checking",
    "nickname": "Principal",
    "initialBalance": "-R$ 1.150,50",
    "initialBalanceDate": "01/11/2026",
}


def _logged_in_as_me(request: Request) -> SimpleNamespace:
    request.state.user = SimpleNamespace(sub="me")
    return request.state.user


@pytest.fixture
def card_repo() -> FakeCardRepo:
    return FakeCardRepo()


@pytest.fixture
def client(card_repo: FakeCardRepo) -> Iterator[TestClient]:
    users = FakeUserRepo(user_id=1)
    banks = FakeBankRepo(
        banks=[BankEntity(bank_id=1, code=341, ispb="60701190", name="ITAÚ", full_name="Itaú")]
    )
    accounts = FakeAccountRepo(bank_repo=banks)
    accounts.card_repo = card_repo
    overrides = app.dependency_overrides
    overrides[get_current_user] = _logged_in_as_me
    overrides[get_create_account_use_case] = lambda: CreateAccountUseCase(
        user_repo=users, account_repo=accounts, bank_repo=banks
    )
    overrides[get_list_accounts_use_case] = lambda: ListAccountsUseCase(
        user_repo=users, account_repo=accounts
    )
    overrides[get_one_account_use_case] = lambda: GetOneAccountUseCase(
        user_repo=users, account_repo=accounts
    )
    overrides[get_update_account_use_case] = lambda: UpdateAccountUseCase(
        user_repo=users, account_repo=accounts, bank_repo=banks
    )
    overrides[get_delete_account_use_case] = lambda: DeleteAccountUseCase(
        user_repo=users, account_repo=accounts, card_repo=card_repo
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_create_account_returns_201_with_brl_values(client: TestClient) -> None:
    response = client.post("/api/v1/accounts/", json=VALID)

    assert response.status_code == 201
    assert response.json() == {
        "accountId": 1,
        "bank": {"bankId": 1, "code": 341, "ispb": "60701190", "name": "ITAÚ", "fullName": "Itaú"},
        "accountType": "checking",
        "nickname": "Principal",
        "initialBalance": "R$ -1.150,50",
        "initialBalanceDate": "01/11/2026",
        "currentBalance": "R$ -1.150,50",
        "cards": [],
    }


def test_create_account_defaults_balance_date_to_today(client: TestClient) -> None:
    from datetime import date

    payload = {key: value for key, value in VALID.items() if key != "initialBalanceDate"}
    response = client.post("/api/v1/accounts/", json=payload)

    assert response.status_code == 201
    assert response.json()["initialBalanceDate"] == date.today().strftime("%d/%m/%Y")


@pytest.mark.parametrize("balance", ["150", "R$ -150,00"])
def test_create_account_rejects_malformed_balance(client: TestClient, balance: str) -> None:
    response = client.post("/api/v1/accounts/", json={**VALID, "initialBalance": balance})

    assert response.status_code == 400


def test_create_account_rejects_unknown_type(client: TestClient) -> None:
    response = client.post("/api/v1/accounts/", json={**VALID, "accountType": "investment"})

    assert response.status_code == 422


def test_create_account_rejects_too_long_nickname(client: TestClient) -> None:
    response = client.post("/api/v1/accounts/", json={**VALID, "nickname": "x" * 61})

    assert response.status_code == 422


def test_create_account_with_unknown_bank_returns_404(client: TestClient) -> None:
    response = client.post("/api/v1/accounts/", json={**VALID, "bankId": 99})

    assert response.status_code == 404


def test_get_missing_account_returns_404(client: TestClient) -> None:
    assert client.get("/api/v1/accounts/42").status_code == 404


def test_patch_account_updates_nickname_only(client: TestClient) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    response = client.patch("/api/v1/accounts/1", json={"nickname": "Reserva"})

    assert response.status_code == 200
    assert response.json()["nickname"] == "Reserva"
    assert response.json()["initialBalance"] == "R$ -1.150,50"


def test_patch_account_accepts_new_balance(client: TestClient) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    response = client.patch("/api/v1/accounts/1", json={"initialBalance": "R$ 10,00"})

    assert response.json()["currentBalance"] == "R$ 10,00"


def test_delete_account_returns_204_then_404(client: TestClient) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    assert client.delete("/api/v1/accounts/1").status_code == 204
    assert client.get("/api/v1/accounts/1").status_code == 404


def test_list_accounts_uses_accounts_key(client: TestClient) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    body = client.get("/api/v1/accounts/").json()

    assert body["totalItems"] == 1
    assert body["accounts"][0]["accountId"] == 1


def test_accounts_require_auth() -> None:
    app.dependency_overrides.clear()
    assert TestClient(app).get("/api/v1/accounts/").status_code == 401


@pytest.mark.parametrize(
    "field, value",
    [("initialBalance", 150), ("initialBalanceDate", 20261101), ("initialBalance", None)],
)
def test_create_account_rejects_non_string_money_and_dates_with_422(
    client: TestClient, field: str, value: Any
) -> None:
    response = client.post("/api/v1/accounts/", json={**VALID, field: value})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field, value", [("initialBalance", 150), ("initialBalanceDate", 20261101)]
)
def test_patch_account_rejects_non_string_money_and_dates_with_422(
    client: TestClient, field: str, value: Any
) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    assert client.patch("/api/v1/accounts/1", json={field: value}).status_code == 422


@pytest.mark.parametrize("balance", ["R$ 1.000.000.000.000,00", "-R$ 1.000.000.000.000,00"])
def test_create_account_rejects_balance_too_large_for_the_column(
    client: TestClient, balance: str
) -> None:
    response = client.post("/api/v1/accounts/", json={**VALID, "initialBalance": balance})

    assert response.status_code == 400


def test_create_account_accepts_largest_balance_that_fits(client: TestClient) -> None:
    response = client.post(
        "/api/v1/accounts/", json={**VALID, "initialBalance": "R$ 999.999.999.999,99"}
    )

    assert response.status_code == 201


def test_patch_account_with_null_nickname_clears_it(client: TestClient) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    response = client.patch("/api/v1/accounts/1", json={"nickname": None})

    assert response.status_code == 200
    assert response.json()["nickname"] is None
    assert client.get("/api/v1/accounts/1").json()["nickname"] is None


@pytest.mark.parametrize("field", ["bankId", "accountType", "initialBalance", "initialBalanceDate"])
def test_patch_account_with_null_required_field_returns_422(client: TestClient, field: str) -> None:
    client.post("/api/v1/accounts/", json=VALID)

    assert client.patch("/api/v1/accounts/1", json={field: None}).status_code == 422


def test_account_response_lists_cards(client: TestClient, card_repo: FakeCardRepo) -> None:
    client.post("/api/v1/accounts/", json=VALID)
    card_repo.save(
        new_card=SaveCard(
            account_id=1,
            name="Visa",
            last_four_digits="4321",
            closing_day=5,
            due_day=10,
            credit_limit=None,
        ),
        user_id=1,
    )

    expected = [{"cardId": 1, "name": "Visa", "lastFourDigits": "4321"}]
    assert client.get("/api/v1/accounts/1").json()["cards"] == expected
    assert client.get("/api/v1/accounts/").json()["accounts"][0]["cards"] == expected
