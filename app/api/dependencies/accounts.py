from fastapi import Depends
from sqlalchemy.orm import Session

from app.api.dependencies.base import get_db
from app.infra.repositories.accounts import AdapterAccountRepo
from app.infra.repositories.banks import AdapterBankRepo
from app.infra.repositories.cards import AdapterCardRepo
from app.infra.repositories.users import AdapterUserRepo
from app.usecases.accounts.create_account import CreateAccountUseCase
from app.usecases.accounts.delete_account import DeleteAccountUseCase
from app.usecases.accounts.edit_account import UpdateAccountUseCase
from app.usecases.accounts.list_accounts import GetOneAccountUseCase, ListAccountsUseCase


async def get_list_accounts_use_case(db: Session = Depends(get_db)) -> ListAccountsUseCase:
    return ListAccountsUseCase(
        user_repo=AdapterUserRepo(session=db), account_repo=AdapterAccountRepo(session=db)
    )


async def get_one_account_use_case(db: Session = Depends(get_db)) -> GetOneAccountUseCase:
    return GetOneAccountUseCase(
        user_repo=AdapterUserRepo(session=db), account_repo=AdapterAccountRepo(session=db)
    )


async def get_create_account_use_case(db: Session = Depends(get_db)) -> CreateAccountUseCase:
    return CreateAccountUseCase(
        user_repo=AdapterUserRepo(session=db),
        account_repo=AdapterAccountRepo(session=db),
        bank_repo=AdapterBankRepo(session=db),
    )


async def get_update_account_use_case(db: Session = Depends(get_db)) -> UpdateAccountUseCase:
    return UpdateAccountUseCase(
        user_repo=AdapterUserRepo(session=db),
        account_repo=AdapterAccountRepo(session=db),
        bank_repo=AdapterBankRepo(session=db),
    )


async def get_delete_account_use_case(db: Session = Depends(get_db)) -> DeleteAccountUseCase:
    return DeleteAccountUseCase(
        user_repo=AdapterUserRepo(session=db),
        account_repo=AdapterAccountRepo(session=db),
        card_repo=AdapterCardRepo(session=db),
    )
