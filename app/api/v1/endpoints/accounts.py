from datetime import date
from http import HTTPStatus

from fastapi import APIRouter, Depends, Request

from app.api.dependencies.accounts import (
    get_create_account_use_case,
    get_delete_account_use_case,
    get_list_accounts_use_case,
    get_one_account_use_case,
    get_update_account_use_case,
)
from app.api.dependencies.base import get_current_user, get_pagination_params
from app.api.v1.dtos.accounts import (
    AccountResponse,
    PaginatedAccounts,
    SaveAccountRequestDTO,
    UpdateAccountRequestDTO,
)
from app.domain.entities.accounts import AccountEntity, PartialUpdateAccount, SaveAccount
from app.domain.entities.base import PagedResponse
from app.domain.value_objects.accounts import AccountType
from app.domain.value_objects.pagination import PaginationParams
from app.usecases.accounts.create_account import CreateAccountUseCase
from app.usecases.accounts.delete_account import DeleteAccountUseCase
from app.usecases.accounts.edit_account import UpdateAccountUseCase
from app.usecases.accounts.list_accounts import GetOneAccountUseCase, ListAccountsUseCase

accounts_router = APIRouter(
    prefix="/accounts",
    dependencies=[Depends(get_current_user)],
)


@accounts_router.get(path="/", response_model=PaginatedAccounts, status_code=HTTPStatus.OK)
async def list_accounts(
    request: Request,
    pagination: PaginationParams = Depends(get_pagination_params),
    use_case: ListAccountsUseCase = Depends(get_list_accounts_use_case),
) -> PagedResponse[AccountEntity]:
    return await use_case.execute(username=request.state.user.sub, pagination=pagination)


@accounts_router.get(
    path="/{account_id}", response_model=AccountResponse, status_code=HTTPStatus.OK
)
async def fetch_one_account(
    request: Request,
    account_id: int,
    use_case: GetOneAccountUseCase = Depends(get_one_account_use_case),
) -> AccountEntity:
    return await use_case.execute(account_id=account_id, username=request.state.user.sub)


@accounts_router.post(path="/", response_model=AccountResponse, status_code=HTTPStatus.CREATED)
async def create_account(
    request: Request,
    payload: SaveAccountRequestDTO,
    use_case: CreateAccountUseCase = Depends(get_create_account_use_case),
) -> AccountEntity:
    new_account = SaveAccount(
        bank_id=payload.bank_id,
        account_type=AccountType(payload.account_type),
        nickname=payload.nickname,
        initial_balance=payload.initial_balance,
        initial_balance_date=payload.initial_balance_date or date.today(),
    )
    return await use_case.execute(new_account=new_account, username=request.state.user.sub)


@accounts_router.patch(
    path="/{account_id}", response_model=AccountResponse, status_code=HTTPStatus.OK
)
async def update_account(
    request: Request,
    account_id: int,
    payload: UpdateAccountRequestDTO,
    use_case: UpdateAccountUseCase = Depends(get_update_account_use_case),
) -> AccountEntity:
    edit_account = PartialUpdateAccount(
        bank_id=payload.bank_id,
        account_type=AccountType(payload.account_type) if payload.account_type else None,
        nickname=payload.nickname,
        initial_balance=payload.initial_balance,
        initial_balance_date=payload.initial_balance_date,
        clear_nickname=payload.clears_nickname,
    )
    return await use_case.execute(
        account_id=account_id, edit_account=edit_account, username=request.state.user.sub
    )


@accounts_router.delete(path="/{account_id}", status_code=HTTPStatus.NO_CONTENT)
async def delete_account(
    request: Request,
    account_id: int,
    use_case: DeleteAccountUseCase = Depends(get_delete_account_use_case),
) -> None:
    await use_case.execute(account_id=account_id, username=request.state.user.sub)
