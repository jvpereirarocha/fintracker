from app.domain.abstractions.repositories import (
    AbstractAccountRepository,
    AbstractBankRepository,
    AbstractUserRepository,
)
from app.domain.entities.accounts import AccountEntity
from app.domain.exceptions.accounts import AccountNotFoundException
from app.domain.exceptions.banks import BankNotFoundException
from app.domain.exceptions.users import UserNotFoundException


def get_user_id_or_raise(user_repo: AbstractUserRepository, username: str) -> int:
    user_id = user_repo.get_user_id_by_username(username=username)
    if not user_id:
        raise UserNotFoundException(f"User {username} not found")
    return user_id


def get_account_or_raise(
    account_repo: AbstractAccountRepository, account_id: int, user_id: int
) -> AccountEntity:
    """Another user's account is reported as missing, never as forbidden"""
    account = account_repo.fetch_one(account_id=account_id, user_id=user_id)
    if not account:
        raise AccountNotFoundException(f"Account with id {account_id} not found")
    return account


def ensure_bank_exists(bank_repo: AbstractBankRepository, bank_id: int) -> None:
    if not bank_repo.get_by_id(bank_id=bank_id):
        raise BankNotFoundException(f"Bank with id {bank_id} not found")
