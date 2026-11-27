import asyncio
from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.cards import SaveCard
from app.domain.entities.invoices import InvoiceDetail, InvoiceEntity, InvoicePurchase
from app.domain.exceptions.cards import CardNotFoundException
from app.domain.exceptions.invoices import InvoiceAlreadyPaidException, InvoiceNotFoundException
from app.domain.value_objects.invoices import InvoiceStatus
from app.usecases.invoices.list_invoices import GetOneInvoiceUseCase, ListInvoicesUseCase
from app.usecases.invoices.pay_invoice import PayInvoiceUseCase
from tests.fakes import FakeCardRepo, FakeInvoiceRepo, FakeUserRepo

TODAY = date(2026, 12, 6)


def _invoice(
    invoice_id: int, card_id: int, month: int, paid_at: date | None = None
) -> InvoiceEntity:
    year = 2026 if month > 1 else 2027
    return InvoiceEntity(
        invoice_id=invoice_id,
        card_id=card_id,
        reference_year=year,
        reference_month=month,
        closing_date=date(year, month, 5),
        due_date=date(year, month, 10),
        paid_at=paid_at,
        total=Decimal("30.30"),
    )


@pytest.fixture
def card_repo() -> FakeCardRepo:
    repo = FakeCardRepo()
    for user_id in (1, 2):
        repo.save(
            new_card=SaveCard(
                account_id=1,
                name="Visa",
                last_four_digits=None,
                closing_day=5,
                due_day=10,
                credit_limit=None,
            ),
            user_id=user_id,
        )
    return repo  # card 1 belongs to user 1, card 2 to user 2


PURCHASE = InvoicePurchase(
    transaction_id=9,
    description="Mercado",
    amount=Decimal("30.30"),
    registration_date=date(2026, 11, 20),
    category_id=None,
)


@pytest.fixture
def invoice_repo() -> FakeInvoiceRepo:
    return FakeInvoiceRepo(
        invoices=[
            InvoiceDetail(invoice=_invoice(1, 1, 12), purchases=[PURCHASE]),
            InvoiceDetail(invoice=_invoice(2, 1, 1), purchases=[]),
            InvoiceDetail(invoice=_invoice(3, 1, 11, paid_at=date(2026, 11, 9)), purchases=[]),
            InvoiceDetail(invoice=_invoice(4, 2, 12), purchases=[]),
        ]
    )


def test_list_invoices_derives_status_from_today(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = ListInvoicesUseCase(
        user_repo=FakeUserRepo(user_id=1),
        card_repo=card_repo,
        invoice_repo=invoice_repo,
        today=lambda: TODAY,
    )

    views = asyncio.run(use_case.execute(card_id=1, username="me", year=None))

    assert [(view.invoice.invoice_id, view.status) for view in views] == [
        (1, InvoiceStatus.CLOSED),
        (2, InvoiceStatus.OPEN),
        (3, InvoiceStatus.PAID),
    ]


def test_list_invoices_of_other_users_card_raises_card_not_found(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = ListInvoicesUseCase(
        user_repo=FakeUserRepo(user_id=1), card_repo=card_repo, invoice_repo=invoice_repo
    )

    with pytest.raises(CardNotFoundException):
        asyncio.run(use_case.execute(card_id=2, username="me", year=None))


def test_get_invoice_of_other_card_raises_invoice_not_found(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = GetOneInvoiceUseCase(
        user_repo=FakeUserRepo(user_id=1), card_repo=card_repo, invoice_repo=invoice_repo
    )

    with pytest.raises(InvoiceNotFoundException):
        asyncio.run(use_case.execute(card_id=1, invoice_id=4, username="me"))


def test_get_invoice_returns_purchases(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = GetOneInvoiceUseCase(
        user_repo=FakeUserRepo(user_id=1),
        card_repo=card_repo,
        invoice_repo=invoice_repo,
        today=lambda: TODAY,
    )

    view = asyncio.run(use_case.execute(card_id=1, invoice_id=1, username="me"))

    assert view.invoice.invoice_id == 1
    assert view.status == InvoiceStatus.CLOSED
    assert view.purchases == [PURCHASE]


def _pay_use_case(card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo) -> PayInvoiceUseCase:
    return PayInvoiceUseCase(
        user_repo=FakeUserRepo(user_id=1),
        card_repo=card_repo,
        invoice_repo=invoice_repo,
        today=lambda: TODAY,
    )


def test_pay_defaults_to_today(card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo) -> None:
    use_case = _pay_use_case(card_repo, invoice_repo)

    view = asyncio.run(use_case.execute(card_id=1, invoice_id=1, username="me", paid_at=None))

    assert view.invoice.paid_at == TODAY
    assert view.status == InvoiceStatus.PAID
    assert view.purchases == [PURCHASE]


def test_pay_open_invoice_is_allowed(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = _pay_use_case(card_repo, invoice_repo)

    view = asyncio.run(
        use_case.execute(card_id=1, invoice_id=2, username="me", paid_at=date(2026, 12, 1))
    )

    assert view.invoice.paid_at == date(2026, 12, 1)
    assert view.status == InvoiceStatus.PAID


def test_pay_twice_raises_bad_request(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = _pay_use_case(card_repo, invoice_repo)

    with pytest.raises(InvoiceAlreadyPaidException) as error:
        asyncio.run(use_case.execute(card_id=1, invoice_id=3, username="me", paid_at=None))

    assert error.value.message == "A fatura já está paga"


def test_pay_other_users_card_raises_not_found(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = _pay_use_case(card_repo, invoice_repo)

    with pytest.raises(CardNotFoundException):
        asyncio.run(use_case.execute(card_id=2, invoice_id=4, username="me", paid_at=None))


def test_pay_invoice_of_other_card_raises_not_found(
    card_repo: FakeCardRepo, invoice_repo: FakeInvoiceRepo
) -> None:
    use_case = _pay_use_case(card_repo, invoice_repo)

    with pytest.raises(InvoiceNotFoundException):
        asyncio.run(use_case.execute(card_id=1, invoice_id=4, username="me", paid_at=None))
