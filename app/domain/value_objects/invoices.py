from enum import StrEnum


class InvoiceStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    PAID = "paid"
