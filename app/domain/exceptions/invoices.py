from app.domain.exceptions.base import BaseDomainException, ExceptionType


class InvoiceNotFoundException(BaseDomainException):
    def __init__(self, message: str = "Invoice not found"):
        super().__init__(message=message, name="InvoiceNotFound", type=ExceptionType.NOT_FOUND)


class InvoiceAlreadyPaidException(BaseDomainException):
    def __init__(self, message: str = "A fatura já está paga") -> None:
        super().__init__(message=message, name="InvoiceAlreadyPaid", type=ExceptionType.BAD_REQUEST)


class InvoiceCycleConflictException(BaseDomainException):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message, name="InvoiceCycleConflict", type=ExceptionType.BAD_REQUEST
        )
