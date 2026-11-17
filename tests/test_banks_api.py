from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app.api.dependencies.banks import get_list_banks_use_case
from app.api.dependencies.base import get_current_user
from app.domain.entities.banks import BankEntity
from app.main import app
from app.usecases.banks.list_banks import ListBanksUseCase
from tests.fakes import FakeBankRepo

ITAU = BankEntity(
    bank_id=1,
    code=341,
    ispb="60701190",
    name="ITAÚ UNIBANCO S.A.",
    full_name="Itaú Unibanco S.A.",
)


def _logged_in_as_me(request: Request) -> SimpleNamespace:
    request.state.user = SimpleNamespace(sub="me")
    return request.state.user


@pytest.fixture
def repo() -> FakeBankRepo:
    return FakeBankRepo(banks=[ITAU])


@pytest.fixture
def client(repo: FakeBankRepo) -> Iterator[TestClient]:
    app.dependency_overrides[get_current_user] = _logged_in_as_me
    app.dependency_overrides[get_list_banks_use_case] = lambda: ListBanksUseCase(bank_repo=repo)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_list_banks_returns_camel_case(client: TestClient, repo: FakeBankRepo) -> None:
    response = client.get("/api/v1/banks/", params={"search": "itau"})

    assert response.status_code == 200
    assert response.json() == [
        {
            "bankId": 1,
            "code": 341,
            "ispb": "60701190",
            "name": "ITAÚ UNIBANCO S.A.",
            "fullName": "Itaú Unibanco S.A.",
        }
    ]
    assert repo.searched == ["itau"]


def test_list_banks_without_search_passes_none(client: TestClient, repo: FakeBankRepo) -> None:
    assert client.get("/api/v1/banks/").status_code == 200
    assert repo.searched == [None]


def test_list_banks_requires_auth() -> None:
    app.dependency_overrides.clear()
    assert TestClient(app).get("/api/v1/banks/").status_code == 401
