from http import HTTPStatus

from fastapi import APIRouter, Depends, Query, Request

from app.api.dependencies.base import get_current_user, get_pagination_params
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
from app.api.v1.dtos.cards import (
    CardResponse,
    PaginatedCards,
    SaveCardRequestDTO,
    UpdateCardRequestDTO,
)
from app.api.v1.dtos.invoices import InvoiceDetailResponse, InvoiceResponse, PayInvoiceRequest
from app.domain.entities.base import PagedResponse
from app.domain.entities.cards import CardEntity, PartialUpdateCard, SaveCard
from app.domain.value_objects.pagination import PaginationParams
from app.usecases.cards.create_card import CreateCardUseCase
from app.usecases.cards.delete_card import DeleteCardUseCase
from app.usecases.cards.edit_card import UpdateCardUseCase
from app.usecases.cards.list_cards import GetOneCardUseCase, ListCardsUseCase
from app.usecases.invoices.list_invoices import GetOneInvoiceUseCase, ListInvoicesUseCase
from app.usecases.invoices.pay_invoice import PayInvoiceUseCase

cards_router = APIRouter(
    prefix="/cards",
    dependencies=[Depends(get_current_user)],
)


@cards_router.get(path="/", response_model=PaginatedCards, status_code=HTTPStatus.OK)
async def list_cards(
    request: Request,
    account_id: int | None = Query(default=None, alias="accountId"),
    pagination: PaginationParams = Depends(get_pagination_params),
    use_case: ListCardsUseCase = Depends(get_list_cards_use_case),
) -> PagedResponse[CardEntity]:
    return await use_case.execute(
        username=request.state.user.sub, pagination=pagination, account_id=account_id
    )


@cards_router.get(path="/{card_id}", response_model=CardResponse, status_code=HTTPStatus.OK)
async def fetch_one_card(
    request: Request,
    card_id: int,
    use_case: GetOneCardUseCase = Depends(get_one_card_use_case),
) -> CardEntity:
    return await use_case.execute(card_id=card_id, username=request.state.user.sub)


@cards_router.post(path="/", response_model=CardResponse, status_code=HTTPStatus.CREATED)
async def create_card(
    request: Request,
    payload: SaveCardRequestDTO,
    use_case: CreateCardUseCase = Depends(get_create_card_use_case),
) -> CardEntity:
    new_card = SaveCard(
        account_id=payload.account_id,
        name=payload.name,
        last_four_digits=payload.last_four_digits,
        closing_day=payload.closing_day,
        due_day=payload.due_day,
        credit_limit=payload.credit_limit,
    )
    return await use_case.execute(new_card=new_card, username=request.state.user.sub)


@cards_router.patch(path="/{card_id}", response_model=CardResponse, status_code=HTTPStatus.OK)
async def update_card(
    request: Request,
    card_id: int,
    payload: UpdateCardRequestDTO,
    use_case: UpdateCardUseCase = Depends(get_update_card_use_case),
) -> CardEntity:
    edit_card = PartialUpdateCard(
        account_id=payload.account_id,
        name=payload.name,
        last_four_digits=payload.last_four_digits,
        closing_day=payload.closing_day,
        due_day=payload.due_day,
        credit_limit=payload.credit_limit,
        clear_last_four_digits=payload.clears_last_four_digits,
        clear_credit_limit=payload.clears_credit_limit,
    )
    return await use_case.execute(
        card_id=card_id, edit_card=edit_card, username=request.state.user.sub
    )


@cards_router.delete(path="/{card_id}", status_code=HTTPStatus.NO_CONTENT)
async def delete_card(
    request: Request,
    card_id: int,
    use_case: DeleteCardUseCase = Depends(get_delete_card_use_case),
) -> None:
    await use_case.execute(card_id=card_id, username=request.state.user.sub)


@cards_router.get(
    path="/{card_id}/invoices",
    response_model=list[InvoiceResponse],
    status_code=HTTPStatus.OK,
)
async def list_invoices(
    request: Request,
    card_id: int,
    year: int | None = Query(default=None, ge=1, le=9999),
    use_case: ListInvoicesUseCase = Depends(get_list_invoices_use_case),
) -> list[InvoiceResponse]:
    views = await use_case.execute(card_id=card_id, username=request.state.user.sub, year=year)
    return [InvoiceResponse.from_view(view) for view in views]


@cards_router.get(
    path="/{card_id}/invoices/{invoice_id}",
    response_model=InvoiceDetailResponse,
    status_code=HTTPStatus.OK,
)
async def fetch_one_invoice(
    request: Request,
    card_id: int,
    invoice_id: int,
    use_case: GetOneInvoiceUseCase = Depends(get_one_invoice_use_case),
) -> InvoiceDetailResponse:
    view = await use_case.execute(
        card_id=card_id, invoice_id=invoice_id, username=request.state.user.sub
    )
    return InvoiceDetailResponse.from_detail(view)


@cards_router.post(
    path="/{card_id}/invoices/{invoice_id}/pay",
    response_model=InvoiceDetailResponse,
    status_code=HTTPStatus.OK,
)
async def pay_invoice(
    request: Request,
    card_id: int,
    invoice_id: int,
    payload: PayInvoiceRequest | None = None,
    use_case: PayInvoiceUseCase = Depends(get_pay_invoice_use_case),
) -> InvoiceDetailResponse:
    view = await use_case.execute(
        card_id=card_id,
        invoice_id=invoice_id,
        username=request.state.user.sub,
        paid_at=payload.paid_at if payload else None,
    )
    return InvoiceDetailResponse.from_detail(view)
