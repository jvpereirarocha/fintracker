from http import HTTPStatus

from fastapi import APIRouter, Depends, Query

from app.api.dependencies.banks import get_list_banks_use_case
from app.api.dependencies.base import get_current_user
from app.api.v1.dtos.banks import BankResponse
from app.domain.entities.banks import BankEntity
from app.usecases.banks.list_banks import ListBanksUseCase

banks_router = APIRouter(
    prefix="/banks",
    dependencies=[Depends(get_current_user)],
)


@banks_router.get(
    path="/",
    response_model=list[BankResponse],
    status_code=HTTPStatus.OK,
)
async def list_banks(
    search: str | None = Query(
        default=None, description="Bank code, or part of its name (accents/case ignored)"
    ),
    use_case: ListBanksUseCase = Depends(get_list_banks_use_case),
) -> list[BankEntity]:
    return await use_case.execute(search=search)
