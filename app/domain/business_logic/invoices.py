import calendar
from datetime import date

from app.domain.entities.invoices import InvoiceCycle
from app.domain.value_objects.invoices import InvoiceStatus


def clamp_day(year: int, month: int, day: int) -> date:
    """Day 31 in a 30-day month (or February) becomes the month's last day"""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, last_day))


def _next_month(reference: date) -> tuple[int, int]:
    if reference.month == 12:
        return reference.year + 1, 1
    return reference.year, reference.month + 1


def invoice_cycle_for(purchase_date: date, closing_day: int, due_day: int) -> InvoiceCycle:
    """
    A purchase up to the closing day (inclusive) belongs to that cycle; after it, to the next.
    The due date is the first due_day after the closing date, and names the invoice's month
    """
    closing = clamp_day(purchase_date.year, purchase_date.month, closing_day)
    if purchase_date > closing:
        closing = clamp_day(*_next_month(closing), closing_day)
    due = clamp_day(closing.year, closing.month, due_day)
    if due <= closing:
        due = clamp_day(*_next_month(closing), due_day)
    return InvoiceCycle(
        reference_year=due.year,
        reference_month=due.month,
        closing_date=closing,
        due_date=due,
    )


def invoice_status(paid_at: date | None, closing_date: date, today: date) -> InvoiceStatus:
    if paid_at is not None:
        return InvoiceStatus.PAID
    if today > closing_date:
        return InvoiceStatus.CLOSED
    return InvoiceStatus.OPEN
