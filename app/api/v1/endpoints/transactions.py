from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.dependencies.base import get_current_user
from app.api.dependencies.transactions import (
    get_create_transaction_use_case,
    get_delete_transaction_use_case,
    get_edit_transaction_use_case,
    get_list_transactions_use_case,
    get_one_transactions_use_case,
)
from app.api.v1.dtos.transactions import (
    PaginatedTransactions,
    SaveTransactionRequestDTO,
    TransactionResponse,
)
from app.domain.entities.transactions import SaveTransaction, TransactionEntity
from app.domain.value_objects.transactions import (
    PaymentMethod,
    TransactionsFilter,
    TransactionsOrder,
)
from app.usecases.transactions.create_transaction import CreateTransactionUseCase
from app.usecases.transactions.delete_transaction import DeleteTransactionUseCase
from app.usecases.transactions.edit_transaction import UpdateTransactionUseCase
from app.usecases.transactions.list_transactions import (
    GetOneTransactionUseCase,
    ListTransactionsUseCase,
)

transactions_router = APIRouter(
    prefix="/transactions",
    dependencies=[Depends(get_current_user)],
)


def _single_or_list(
    result: list[TransactionEntity], installments: int
) -> TransactionResponse | list[TransactionResponse]:
    """A list when the purchase has several rows (installments), the lone object otherwise"""
    responses = [TransactionResponse.model_validate(entity) for entity in result]
    if len(responses) > 1 or installments > 1:
        return responses
    return responses[0]


@transactions_router.get(
    path="/",
    response_model=PaginatedTransactions,
    status_code=HTTPStatus.OK,
)
async def get_all_transactions(
    request: Request,
    month: Annotated[int | None, Query(alias="month")] = None,
    year: Annotated[int | None, Query(alias="year")] = None,
    description: Annotated[str | None, Query(alias="description")] = None,
    category: Annotated[str | None, Query(alias="category")] = None,
    type_of_transaction: Annotated[str | None, Query(alias="typeOfTransaction")] = None,
    status_of_transaction: Annotated[str | None, Query(alias="status")] = None,
    order_by: Annotated[TransactionsOrder, Query(alias="orderBy")] = (
        TransactionsOrder.REGISTRATION_DATE
    ),
    account_id: Annotated[int | None, Query(alias="accountId")] = None,
    card_id: Annotated[int | None, Query(alias="cardId")] = None,
    payment_method: Annotated[PaymentMethod | None, Query(alias="paymentMethod")] = None,
    items_per_page: Annotated[int, Query(alias="itemsPerPage")] = 10,
    page: Annotated[int, Query(alias="page")] = 1,
    use_case: ListTransactionsUseCase = Depends(get_list_transactions_use_case),
):
    current_user = request.state.user

    filters = TransactionsFilter(
        username=current_user.sub,
        month=month,
        year=year,
        description=description,
        category=category,
        type_of_transaction=type_of_transaction,  # type: ignore
        status_of_transaction=status_of_transaction,  # type: ignore
        order_by=order_by,
        account_id=account_id,
        card_id=card_id,
        payment_method=payment_method,
    )

    return await use_case.execute(
        filters=filters,
        page=page,
        page_size=items_per_page,
    )


@transactions_router.get(
    path="/{transaction_id}",
    response_model=TransactionResponse,
    status_code=HTTPStatus.OK,
)
async def fetch_one_transaction(
    request: Request,
    transaction_id: int,
    use_case: GetOneTransactionUseCase = Depends(get_one_transactions_use_case),
):
    current_user = request.state.user

    return await use_case.execute(
        transaction_id=transaction_id,
        username=current_user.sub,
    )


@transactions_router.post(
    path="/",
    response_model=TransactionResponse | list[TransactionResponse],
    status_code=HTTPStatus.CREATED,
)
async def create_transaction(
    request: Request,
    payload: SaveTransactionRequestDTO,
    use_case: CreateTransactionUseCase = Depends(get_create_transaction_use_case),
):
    current_user = request.state.user
    new_transaction = SaveTransaction(
        description=payload.description,
        amount=payload.amount,
        type_of_transaction=payload.type_of_transaction,
        registration_date=payload.registration_date,
        due_date=payload.due_date,
        category=payload.category,
        transaction_status=payload.transaction_status,
        payment_method=PaymentMethod(payload.payment_method) if payload.payment_method else None,
        account_id=payload.account_id,
        card_id=payload.card_id,
        installments=payload.installments,
    )

    result = await use_case.execute(
        new_transaction=new_transaction,
        username=current_user.sub,
    )
    return _single_or_list(result, payload.installments)


@transactions_router.put(
    path="/{transaction_id}",
    response_model=TransactionResponse | list[TransactionResponse],
    status_code=HTTPStatus.OK,
)
async def update_transaction(
    request: Request,
    transaction_id: int,
    payload: SaveTransactionRequestDTO,
    use_case: UpdateTransactionUseCase = Depends(get_edit_transaction_use_case),
):
    current_user = request.state.user
    edit_transaction = SaveTransaction(
        description=payload.description,
        amount=payload.amount,
        type_of_transaction=payload.type_of_transaction,
        registration_date=payload.registration_date,
        due_date=payload.due_date,
        category=payload.category,
        transaction_status=payload.transaction_status,
        payment_method=PaymentMethod(payload.payment_method) if payload.payment_method else None,
        account_id=payload.account_id,
        card_id=payload.card_id,
        installments=payload.installments,
    )

    result = await use_case.execute(
        transaction_id=transaction_id,
        edit_transaction=edit_transaction,
        username=current_user.sub,
    )
    return _single_or_list(result, payload.installments)


@transactions_router.delete(
    path="/{transaction_id}",
    status_code=HTTPStatus.NO_CONTENT,
)
async def delete_transaction(
    request: Request,
    transaction_id: int,
    use_case: DeleteTransactionUseCase = Depends(get_delete_transaction_use_case),
):
    current_user = request.state.user

    return await use_case.execute(
        transaction_id=transaction_id,
        username=current_user.sub,
    )
