from fastapi import Depends
from sqlalchemy.orm import Session

from app.api.dependencies.base import get_db
from app.infra.repositories.accounts import AdapterAccountRepo
from app.infra.repositories.cards import AdapterCardRepo
from app.infra.repositories.invoices import AdapterInvoiceRepo
from app.infra.repositories.users import AdapterUserRepo
from app.usecases.cards.create_card import CreateCardUseCase
from app.usecases.cards.delete_card import DeleteCardUseCase
from app.usecases.cards.edit_card import UpdateCardUseCase
from app.usecases.cards.list_cards import GetOneCardUseCase, ListCardsUseCase
from app.usecases.invoices.list_invoices import GetOneInvoiceUseCase, ListInvoicesUseCase
from app.usecases.invoices.pay_invoice import PayInvoiceUseCase


async def get_list_cards_use_case(db: Session = Depends(get_db)) -> ListCardsUseCase:
    return ListCardsUseCase(
        user_repo=AdapterUserRepo(session=db), card_repo=AdapterCardRepo(session=db)
    )


async def get_one_card_use_case(db: Session = Depends(get_db)) -> GetOneCardUseCase:
    return GetOneCardUseCase(
        user_repo=AdapterUserRepo(session=db), card_repo=AdapterCardRepo(session=db)
    )


async def get_create_card_use_case(db: Session = Depends(get_db)) -> CreateCardUseCase:
    return CreateCardUseCase(
        user_repo=AdapterUserRepo(session=db),
        account_repo=AdapterAccountRepo(session=db),
        card_repo=AdapterCardRepo(session=db),
    )


async def get_update_card_use_case(db: Session = Depends(get_db)) -> UpdateCardUseCase:
    return UpdateCardUseCase(
        user_repo=AdapterUserRepo(session=db),
        account_repo=AdapterAccountRepo(session=db),
        card_repo=AdapterCardRepo(session=db),
    )


async def get_delete_card_use_case(db: Session = Depends(get_db)) -> DeleteCardUseCase:
    return DeleteCardUseCase(
        user_repo=AdapterUserRepo(session=db), card_repo=AdapterCardRepo(session=db)
    )


async def get_list_invoices_use_case(db: Session = Depends(get_db)) -> ListInvoicesUseCase:
    return ListInvoicesUseCase(
        user_repo=AdapterUserRepo(session=db),
        card_repo=AdapterCardRepo(session=db),
        invoice_repo=AdapterInvoiceRepo(session=db),
    )


async def get_one_invoice_use_case(db: Session = Depends(get_db)) -> GetOneInvoiceUseCase:
    return GetOneInvoiceUseCase(
        user_repo=AdapterUserRepo(session=db),
        card_repo=AdapterCardRepo(session=db),
        invoice_repo=AdapterInvoiceRepo(session=db),
    )


async def get_pay_invoice_use_case(db: Session = Depends(get_db)) -> PayInvoiceUseCase:
    return PayInvoiceUseCase(
        user_repo=AdapterUserRepo(session=db),
        card_repo=AdapterCardRepo(session=db),
        invoice_repo=AdapterInvoiceRepo(session=db),
    )
