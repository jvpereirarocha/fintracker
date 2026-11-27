from typing import Any

import pytest
from sqlalchemy.orm import Session

from tests.conftest import (
    api_client,
    seed_card,
    seed_card_for,
    seed_category,
    seed_user,
    username_of,
)


def _setup(session: Session) -> tuple[Any, int, int, int]:
    user_id, account_id, card_id = seed_card(session)
    seed_category(session)
    session.commit()
    return api_client(session, username_of(session, user_id)), user_id, account_id, card_id


def _legacy(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "description": "Aluguel",
        "amount": "R$ 100,00",
        "typeOfTransaction": "expense",
        "registrationDate": "20/11/2026",
        "dueDate": "25/11/2026",
        "category": "Teste",
        "status": "not_paid",
    }
    body.update(over)
    return body


def _card_body(card_id: int, **over: Any) -> dict[str, Any]:
    body = _legacy(
        description="iFood",
        paymentMethod="credit_card",
        cardId=card_id,
        registrationDate="03/11/2026",
    )
    del body["dueDate"]
    body.update(over)
    return body


def test_legacy_post_body_and_response_unchanged(pg_session: Session) -> None:
    client, *_ = _setup(pg_session)
    resp = client.post("/api/v1/transactions/", json=_legacy())
    assert resp.status_code == 201
    data = resp.json()
    assert data["description"] == "Aluguel"
    assert data["amount"] == "R$ 100,00"
    assert data["dueDate"] == "25/11/2026"
    for key in ("paymentMethod", "accountId", "cardId", "invoiceId", "installment"):
        assert data[key] is None


def test_post_card_purchase_without_due_date_returns_201(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    resp = client.post("/api/v1/transactions/", json=_card_body(card_id))
    assert resp.status_code == 201
    data = resp.json()
    assert isinstance(data, dict)
    assert data["paymentMethod"] == "credit_card"
    assert data["cardId"] == card_id
    assert data["invoiceId"] is not None
    assert data["dueDate"] == "10/11/2026"
    assert data["status"] == "not_paid"


def test_post_3x_returns_list_with_installment_labels(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    resp = client.post("/api/v1/transactions/", json=_card_body(card_id, installments=3))
    assert resp.status_code == 201
    data = resp.json()
    assert [t["installment"] for t in data] == ["1/3", "2/3", "3/3"]
    assert [t["amount"] for t in data] == ["R$ 33,34", "R$ 33,33", "R$ 33,33"]


def test_post_card_on_income_returns_400_message(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    body = _card_body(card_id, typeOfTransaction="income", status="received")
    resp = client.post("/api/v1/transactions/", json=body)
    assert resp.status_code == 400
    assert "O cartão de crédito só pode ser usado em despesas" in resp.text


def test_post_installments_97_returns_422(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    resp = client.post("/api/v1/transactions/", json=_card_body(card_id, installments=97))
    assert resp.status_code == 422


def test_put_installment_returns_regenerated_list(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    created = client.post("/api/v1/transactions/", json=_card_body(card_id, installments=3)).json()
    resp = client.put(
        f"/api/v1/transactions/{created[1]['id']}",
        json=_card_body(card_id, installments=2, amount="R$ 50,00"),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert [t["installment"] for t in data] == ["1/2", "2/2"]
    assert {t["id"] for t in data}.isdisjoint({t["id"] for t in created})


def test_put_legacy_keeps_id_and_object_response(pg_session: Session) -> None:
    client, *_ = _setup(pg_session)
    created = client.post("/api/v1/transactions/", json=_legacy()).json()
    resp = client.put(
        f"/api/v1/transactions/{created['id']}", json=_legacy(description="Aluguel 2")
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]
    assert resp.json()["description"] == "Aluguel 2"


def test_delete_installment_returns_204_and_group_gone(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    created = client.post("/api/v1/transactions/", json=_card_body(card_id, installments=3)).json()
    assert client.delete(f"/api/v1/transactions/{created[2]['id']}").status_code == 204
    for t in created:
        assert client.get(f"/api/v1/transactions/{t['id']}").status_code == 404


def test_two_ifood_same_invoice_201_and_two_equal_pix_expenses_409(pg_session: Session) -> None:
    client, _, account_id, card_id = _setup(pg_session)
    assert client.post("/api/v1/transactions/", json=_card_body(card_id)).status_code == 201
    assert client.post("/api/v1/transactions/", json=_card_body(card_id)).status_code == 201
    pix = _legacy(paymentMethod="pix", accountId=account_id, description="Mercado")
    assert client.post("/api/v1/transactions/", json=pix).status_code == 201
    assert client.post("/api/v1/transactions/", json=pix).status_code == 409


def test_get_other_users_transaction_404(pg_session: Session) -> None:
    client, *_ = _setup(pg_session)
    created = client.post("/api/v1/transactions/", json=_legacy()).json()
    other = api_client(pg_session, username_of(pg_session, seed_user(pg_session)))
    assert other.get(f"/api/v1/transactions/{created['id']}").status_code == 404


def test_list_filters_by_card_and_payment_method(pg_session: Session) -> None:
    client, user_id, account_id, card_id = _setup(pg_session)
    other_card = seed_card_for(pg_session, user_id, account_id, name="Master")
    client.post("/api/v1/transactions/", json=_card_body(card_id))
    client.post("/api/v1/transactions/", json=_card_body(other_card, description="Uber"))
    client.post("/api/v1/transactions/", json=_legacy())

    by_card = client.get(f"/api/v1/transactions/?cardId={card_id}").json()["transactions"]
    assert [t["description"] for t in by_card] == ["iFood"]
    by_method = client.get("/api/v1/transactions/?paymentMethod=credit_card").json()
    assert len(by_method["transactions"]) == 2
    assert client.get("/api/v1/transactions/?paymentMethod=boleto").status_code == 422


def _card_3x_on_06_12(client: Any, card_id: int) -> list[dict[str, Any]]:
    body = _card_body(card_id, installments=3, registrationDate="06/12/2026")
    created = client.post("/api/v1/transactions/", json=body).json()
    assert isinstance(created, list)
    return created


def test_get_installment_returns_purchase_amount_and_date(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    created = _card_3x_on_06_12(client, card_id)
    assert all(t["purchaseAmount"] == "R$ 100,00" for t in created)

    data = client.get(f"/api/v1/transactions/{created[1]['id']}").json()

    assert data["installment"] == "2/3"
    assert data["amount"] == "R$ 33,33"
    assert data["purchaseAmount"] == "R$ 100,00"
    assert data["purchaseDate"] == "06/12/2026"
    listed = client.get("/api/v1/transactions/").json()["transactions"]
    assert {t["purchaseAmount"] for t in listed} == {"R$ 100,00"}
    assert {t["purchaseDate"] for t in listed} == {"06/12/2026"}


def test_non_installment_rows_return_null_purchase_fields(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    legacy = client.post("/api/v1/transactions/", json=_legacy()).json()
    card_1x = client.post("/api/v1/transactions/", json=_card_body(card_id)).json()
    for created in (legacy, card_1x):
        assert created["purchaseAmount"] is None
        assert created["purchaseDate"] is None
        data = client.get(f"/api/v1/transactions/{created['id']}").json()
        assert data["purchaseAmount"] is None
        assert data["purchaseDate"] is None


def test_put_installment_with_purchase_fields_regenerates_same_group(pg_session: Session) -> None:
    client, _, _, card_id = _setup(pg_session)
    created = _card_3x_on_06_12(client, card_id)
    second = client.get(f"/api/v1/transactions/{created[1]['id']}").json()
    body = _card_body(
        card_id,
        description="iFood editado",
        amount=second["purchaseAmount"],
        registrationDate=second["purchaseDate"],
        installments=int(second["installment"].split("/")[1]),
    )

    resp = client.put(f"/api/v1/transactions/{second['id']}", json=body)

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3
    assert {t["description"] for t in data} == {"iFood editado"}
    assert [t["amount"] for t in data] == ["R$ 33,34", "R$ 33,33", "R$ 33,33"]
    assert [t["registrationDate"] for t in data] == [t["registrationDate"] for t in created]
    assert [t["dueDate"] for t in data] == [t["dueDate"] for t in created]
    assert {t["purchaseAmount"] for t in data} == {"R$ 100,00"}


@pytest.mark.parametrize("date_text,installments", [("31/12/9999", 1), ("15/06/9999", 12)])
def test_card_purchase_past_year_9999_returns_400(
    pg_session: Session, date_text: str, installments: int
) -> None:
    client, _, _, card_id = _setup(pg_session)
    body = _card_body(card_id, registrationDate=date_text, installments=installments)
    resp = client.post("/api/v1/transactions/", json=body)
    assert resp.status_code == 400
    assert resp.json()["detail"] == "A data da compra está fora do intervalo permitido"


@pytest.mark.parametrize("payment", [{}, {"paymentMethod": "pix"}])
def test_expense_without_due_date_still_returns_400(
    pg_session: Session, payment: dict[str, Any]
) -> None:
    client, _, account_id, _ = _setup(pg_session)
    body = _legacy(**payment)
    del body["dueDate"]
    if payment:
        body["accountId"] = account_id
    resp = client.post("/api/v1/transactions/", json=body)
    assert resp.status_code == 400
    assert resp.json()["detail"] == "A data de vencimento deve ser informada para despesas"
