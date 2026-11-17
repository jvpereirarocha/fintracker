from app.domain.exceptions.base import BaseDomainException, ExceptionType


class InvoiceNotFoundException(BaseDomainException):
    def __init__(self, message: str = "Invoice not found"):
        super().__init__(message=message, name="InvoiceNotFound", type=ExceptionType.NOT_FOUND)
