from app.domain.exceptions.base import BaseDomainException, ExceptionType


class AccountNotFoundException(BaseDomainException):
    def __init__(self, message: str = "Account not found"):
        super().__init__(message=message, name="AccountNotFound", type=ExceptionType.NOT_FOUND)
