import asyncio
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.domain.entities.banks import BankData
from app.domain.exceptions.banks import BankSyncException
from app.infra.banks.brasilapi import fetch_banks, parse_banks
from app.usecases.banks.sync_banks import SyncBanksUseCase
from tests.fakes import FakeBankRepo


def test_parse_banks_skips_invalid_and_keeps_null_code() -> None:
    payload: list[dict[str, Any]] = [
        {
            "ispb": "00000000",
            "name": "BCO DO BRASIL S.A.",
            "code": 1,
            "fullName": "Banco do Brasil S.A.",
        },
        {"ispb": "60701190", "name": "ITAÚ UNIBANCO S.A.", "code": 341, "fullName": None},
        {"ispb": "11111111", "name": "SEM CODIGO", "code": None, "fullName": "Sem Codigo"},
        {"ispb": "", "name": "SEM ISPB", "code": 999, "fullName": "x"},
        {"ispb": "22222222", "name": None, "code": 998, "fullName": "x"},
        {"ispb": "00000000", "name": "BCO DO BRASIL S.A.", "code": 1, "fullName": "BB atualizado"},
    ]

    assert parse_banks(payload) == [
        BankData(code=1, ispb="00000000", name="BCO DO BRASIL S.A.", full_name="BB atualizado"),
        BankData(
            code=341, ispb="60701190", name="ITAÚ UNIBANCO S.A.", full_name="ITAÚ UNIBANCO S.A."
        ),
        BankData(code=None, ispb="11111111", name="SEM CODIGO", full_name="Sem Codigo"),
    ]


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_banks_parses_a_successful_response() -> None:
    body = [{"ispb": "00000000", "name": "BB", "code": 1, "fullName": "Banco do Brasil"}]
    banks = fetch_banks(_client(lambda request: httpx.Response(200, json=body)))
    assert banks == [BankData(code=1, ispb="00000000", name="BB", full_name="Banco do Brasil")]


def test_fetch_banks_raises_sync_error_on_http_500() -> None:
    with pytest.raises(BankSyncException):
        fetch_banks(_client(lambda request: httpx.Response(500)))


def test_fetch_banks_raises_sync_error_on_non_list_body() -> None:
    with pytest.raises(BankSyncException):
        fetch_banks(_client(lambda request: httpx.Response(200, json={"message": "x"})))


def test_fetch_banks_raises_sync_error_on_transport_error() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(BankSyncException):
        fetch_banks(_client(fail))


def test_sync_refuses_empty_list_and_leaves_repo_untouched() -> None:
    repo = FakeBankRepo()
    with pytest.raises(BankSyncException):
        asyncio.run(SyncBanksUseCase(bank_repo=repo, fetcher=lambda: []).execute())
    assert repo.upserted == []


def test_sync_upserts_fetched_banks_and_returns_count() -> None:
    repo = FakeBankRepo()
    banks = [BankData(code=1, ispb="00000000", name="BB", full_name="Banco do Brasil")]
    assert asyncio.run(SyncBanksUseCase(bank_repo=repo, fetcher=lambda: banks).execute()) == 1
    assert repo.upserted == banks
