from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from app.api.dependencies.base import get_current_user
from app.api.dependencies.cards import (
    get_create_card_use_case,
    get_delete_card_use_case,
    get_list_cards_use_case,
    get_list_invoices_use_case,
    get_one_card_use_case,
    get_one_invoice_use_case,
    get_pay_invoice_use_case,
    get_update_card_use_case,
)
from app.api.v1.dtos.invoices import InvoicePurchaseResponse
from app.domain.entities.accounts import SaveAccount
from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import SaveCard
from app.domain.entities.invoices import InvoiceDetail, InvoiceEntity, InvoicePurchase
from app.domain.value_objects.accounts import AccountType
from app.main import app
from app.usecases.cards.create_card import CreateCardUseCase
from app.usecases.cards.delete_card import DeleteCardUseCase
from app.usecases.cards.edit_card import UpdateCardUseCase
from app.usecases.cards.list_cards import GetOneCardUseCase, ListCardsUseCase
from app.usecases.invoices.list_invoices import GetOneInvoiceUseCase, ListInvoicesUseCase
from app.usecases.invoices.pay_invoice import PayInvoiceUseCase
from tests.fakes import FakeAccountRepo, FakeBankRepo, FakeCardRepo, FakeInvoiceRepo, FakeUserRepo

VALID: dict[str, Any] = {
    "accountId": 1,
    "name": "Nubank",
    "lastFourDigits": "1234",
    "closingDay": 5,
    "dueDay": 10,
    "creditLimit": "R$ 5.000,00",
}


def _logged_in_as_me(request: Request) -> SimpleNamespace:
    request.state.user = SimpleNamespace(sub="me")
    return request.state.user


@pytest.fixture
def cards() -> FakeCardRepo:
    return FakeCardRepo()


@pytest.fixture
def client(cards: FakeCardRepo) -> Iterator[TestClient]:
    users = FakeUserRepo(user_id=1)
    banks = FakeBankRepo(
        banks=[BankEntity(bank_id=1, code=341, ispb="60701190", name="ITAÚ", full_name="Itaú")]
    )
    accounts = FakeAccountRepo(bank_repo=banks)
    for _ in range(2):  # accounts 1 and 2, both of user 1
        accounts.save(
            new_account=SaveAccount(
                bank_id=1,
                account_type=AccountType.CHECKING,
                nickname=None,
                initial_balance=Decimal("0"),
                initial_balance_date=date(2026, 11, 1),
            ),
            user_id=1,
        )
    invoice = InvoiceEntity(
        invoice_id=7,
        card_id=1,
        reference_year=2026,
        reference_month=11,
        closing_date=date(2026, 11, 5),
        due_date=date(2026, 11, 10),
        paid_at=None,
        total=Decimal("1150.50"),
    )
    purchase = InvoicePurchase(
        transaction_id=9,
        description="Mercado",
        amount=Decimal("1150.50"),
        registration_date=date(2026, 10, 20),
        category_id=3,
    )
    invoices = FakeInvoiceRepo(invoices=[InvoiceDetail(invoice=invoice, purchases=[purchase])])
    today = lambda: date(2026, 11, 6)  # noqa: E731
    overrides = app.dependency_overrides
    overrides[get_current_user] = _logged_in_as_me
    overrides[get_create_card_use_case] = lambda: CreateCardUseCase(
        user_repo=users, account_repo=accounts, card_repo=cards
    )
    overrides[get_list_cards_use_case] = lambda: ListCardsUseCase(user_repo=users, card_repo=cards)
    overrides[get_one_card_use_case] = lambda: GetOneCardUseCase(user_repo=users, card_repo=cards)
    overrides[get_update_card_use_case] = lambda: UpdateCardUseCase(
        user_repo=users, account_repo=accounts, card_repo=cards
    )
    overrides[get_delete_card_use_case] = lambda: DeleteCardUseCase(
        user_repo=users, card_repo=cards
    )
    overrides[get_list_invoices_use_case] = lambda: ListInvoicesUseCase(
        user_repo=users, card_repo=cards, invoice_repo=invoices, today=today
    )
    overrides[get_one_invoice_use_case] = lambda: GetOneInvoiceUseCase(
        user_repo=users, card_repo=cards, invoice_repo=invoices, today=today
    )
    overrides[get_pay_invoice_use_case] = lambda: PayInvoiceUseCase(
        user_repo=users, card_repo=cards, invoice_repo=invoices, today=today
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def _seed_card(cards: FakeCardRepo, account_id: int = 1) -> int:
    new = SaveCard(
        account_id=account_id,
        name="Visa",
        last_four_digits=None,
        closing_day=5,
        due_day=10,
        credit_limit=Decimal("2000.00"),
    )
    return cards.save(new_card=new, user_id=1).card_id


def test_create_card_returns_201_with_brl_limit(client: TestClient) -> None:
    response = client.post("/api/v1/cards/", json=VALID)

    assert response.status_code == 201
    assert response.json() == {
        "cardId": 1,
        "accountId": 1,
        "name": "Nubank",
        "lastFourDigits": "1234",
        "closingDay": 5,
        "dueDay": 10,
        "creditLimit": "R$ 5.000,00",
    }


def test_create_card_without_optional_fields(client: TestClient) -> None:
    payload = {key: VALID[key] for key in ("accountId", "name", "closingDay", "dueDay")}

    response = client.post("/api/v1/cards/", json=payload)

    assert response.status_code == 201
    assert response.json()["creditLimit"] is None
    assert response.json()["lastFourDigits"] is None


@pytest.mark.parametrize("digits", ["12345", "12a4", "123"])
def test_create_card_rejects_bad_last_four_digits(client: TestClient, digits: str) -> None:
    response = client.post("/api/v1/cards/", json={**VALID, "lastFourDigits": digits})
    assert response.status_code == 422


@pytest.mark.parametrize("field, value", [("closingDay", 0), ("dueDay", 32)])
def test_create_card_rejects_day_out_of_range(client: TestClient, field: str, value: int) -> None:
    response = client.post("/api/v1/cards/", json={**VALID, field: value})
    assert response.status_code == 422


def test_create_card_rejects_zero_limit(client: TestClient) -> None:
    response = client.post("/api/v1/cards/", json={**VALID, "creditLimit": "R$ 0,00"})

    assert response.status_code == 400
    assert response.json()["detail"] == "O limite deve ser maior que zero"


@pytest.mark.parametrize("limit", ["-R$ 10,00", "5000"])
def test_create_card_rejects_malformed_limit(client: TestClient, limit: str) -> None:
    assert client.post("/api/v1/cards/", json={**VALID, "creditLimit": limit}).status_code == 400


def test_create_card_rejects_numeric_limit(client: TestClient) -> None:
    assert client.post("/api/v1/cards/", json={**VALID, "creditLimit": 5000}).status_code == 422


def test_create_card_with_unknown_account_returns_404(client: TestClient) -> None:
    assert client.post("/api/v1/cards/", json={**VALID, "accountId": 99}).status_code == 404


def test_patch_card_null_limit_clears_it_and_null_name_is_422(
    client: TestClient, cards: FakeCardRepo
) -> None:
    card_id = _seed_card(cards)

    response = client.patch(f"/api/v1/cards/{card_id}", json={"creditLimit": None})
    assert response.status_code == 200
    assert response.json()["creditLimit"] is None
    assert response.json()["name"] == "Visa"

    assert client.patch(f"/api/v1/cards/{card_id}", json={"name": None}).status_code == 422


def test_list_cards_filters_by_account_id(client: TestClient, cards: FakeCardRepo) -> None:
    first = _seed_card(cards, account_id=1)
    _seed_card(cards, account_id=2)

    body = client.get("/api/v1/cards/", params={"accountId": 1}).json()

    assert [card["cardId"] for card in body["cards"]] == [first]
    assert body["totalItems"] == 1


def test_get_missing_card_returns_404(client: TestClient) -> None:
    assert client.get("/api/v1/cards/42").status_code == 404


def test_delete_card_returns_204(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)

    assert client.delete(f"/api/v1/cards/{card_id}").status_code == 204
    assert client.get(f"/api/v1/cards/{card_id}").status_code == 404


def test_delete_card_with_invoices_returns_400(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)
    cards.invoice_card_ids.add(card_id)

    response = client.delete(f"/api/v1/cards/{card_id}")

    assert response.status_code == 400
    assert response.json()["detail"] == "O cartão possui faturas e não pode ser excluído"


def test_list_invoices_returns_status_and_brl_total(
    client: TestClient, cards: FakeCardRepo
) -> None:
    card_id = _seed_card(cards)

    response = client.get(f"/api/v1/cards/{card_id}/invoices", params={"year": 2026})

    assert response.status_code == 200
    assert response.json() == [
        {
            "invoiceId": 7,
            "cardId": 1,
            "referenceMonth": 11,
            "referenceYear": 2026,
            "closingDate": "05/11/2026",
            "dueDate": "10/11/2026",
            "paidAt": None,
            "status": "closed",
            "total": "R$ 1.150,50",
        }
    ]
    assert client.get(f"/api/v1/cards/{card_id}/invoices", params={"year": 2025}).json() == []


def test_get_invoice_detail_lists_purchases(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)

    body = client.get(f"/api/v1/cards/{card_id}/invoices/7").json()

    assert body["status"] == "closed"
    assert body["purchases"] == [
        {
            "transactionId": 9,
            "description": "Mercado",
            "amount": "R$ 1.150,50",
            "registrationDate": "20/10/2026",
            "categoryId": 3,
            "installment": None,
            "purchaseAmount": None,
        }
    ]


def test_get_invoice_unknown_returns_404(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)

    assert client.get(f"/api/v1/cards/{card_id}/invoices/99").status_code == 404
    assert client.get("/api/v1/cards/42/invoices").status_code == 404


def test_cards_require_auth() -> None:
    app.dependency_overrides.clear()
    assert TestClient(app).get("/api/v1/cards/").status_code == 401


def test_pay_without_body_returns_200_paid(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)

    response = client.post(f"/api/v1/cards/{card_id}/invoices/7/pay")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "paid"
    assert body["paidAt"] == "06/11/2026"
    assert len(body["purchases"]) == 1


def test_pay_with_paid_at(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)

    response = client.post(f"/api/v1/cards/{card_id}/invoices/7/pay", json={"paidAt": "08/11/2026"})

    assert response.status_code == 200
    assert response.json()["paidAt"] == "08/11/2026"


def test_pay_with_bad_date_returns_400(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)

    response = client.post(f"/api/v1/cards/{card_id}/invoices/7/pay", json={"paidAt": "2026-11-08"})

    assert response.status_code == 400


def test_pay_twice_returns_400(client: TestClient, cards: FakeCardRepo) -> None:
    card_id = _seed_card(cards)
    client.post(f"/api/v1/cards/{card_id}/invoices/7/pay")

    response = client.post(f"/api/v1/cards/{card_id}/invoices/7/pay")

    assert response.status_code == 400
    assert "A fatura já está paga" in response.text


def test_invoice_purchase_response_shows_installment_and_purchase_amount() -> None:
    purchase = InvoicePurchase(
        transaction_id=10,
        description="Notebook",
        amount=Decimal("450.00"),
        registration_date=date(2026, 11, 6),
        category_id=None,
        installment_number=2,
        installment_total=10,
        purchase_amount=Decimal("4500.00"),
    )

    body = InvoicePurchaseResponse.model_validate(purchase).model_dump(by_alias=True)

    assert body["installment"] == "2/10"
    assert body["purchaseAmount"] == "R$ 4.500,00"
    assert body["amount"] == "R$ 450,00"
