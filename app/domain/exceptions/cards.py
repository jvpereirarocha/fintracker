from app.domain.exceptions.base import BaseDomainException, ExceptionType


class CardNotFoundException(BaseDomainException):
    def __init__(self, message: str = "Card not found"):
        super().__init__(message=message, name="CardNotFound", type=ExceptionType.NOT_FOUND)


class CardHasInvoicesException(BaseDomainException):
    def __init__(self, message: str = "O cartão possui faturas e não pode ser excluído"):
        super().__init__(message=message, name="CardHasInvoices", type=ExceptionType.BAD_REQUEST)
