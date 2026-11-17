from fastapi import Depends
from sqlalchemy.orm import Session

from app.api.dependencies.base import get_db
from app.infra.repositories.banks import AdapterBankRepo
from app.usecases.banks.list_banks import ListBanksUseCase


async def get_list_banks_use_case(db: Session = Depends(get_db)) -> ListBanksUseCase:
    return ListBanksUseCase(bank_repo=AdapterBankRepo(session=db))
