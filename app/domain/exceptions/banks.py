from app.domain.exceptions.base import BaseDomainException, ExceptionType


class BankNotFoundException(BaseDomainException):
    def __init__(self, message: str = "Bank not found"):
        super().__init__(message=message, name="BankNotFound", type=ExceptionType.NOT_FOUND)


class BankSyncException(BaseDomainException):
    def __init__(self, message: str = "Could not sync the bank list"):
        super().__init__(
            message=message, name="BankSyncFailed", type=ExceptionType.INTERNAL_SERVER_ERROR
        )
