from app.domain.exceptions.base import BaseDomainException, ExceptionType


class AccountNotFoundException(BaseDomainException):
    def __init__(self, message: str = "Account not found"):
        super().__init__(message=message, name="AccountNotFound", type=ExceptionType.NOT_FOUND)


class AccountHasCardsException(BaseDomainException):
    def __init__(
        self, message: str = "A conta possui cartões vinculados e não pode ser excluída"
    ) -> None:
        super().__init__(message=message, name="AccountHasCards", type=ExceptionType.BAD_REQUEST)


class AccountHasTransactionsException(BaseDomainException):
    def __init__(
        self, message: str = "A conta possui transações vinculadas e não pode ser excluída"
    ) -> None:
        super().__init__(
            message=message, name="AccountHasTransactions", type=ExceptionType.BAD_REQUEST
        )
