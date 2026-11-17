from datetime import date, timedelta

import pytest

from app.domain.business_logic.invoices import clamp_day, invoice_cycle_for, invoice_status
from app.domain.entities.invoices import InvoiceCycle
from app.domain.exceptions.accounts import AccountHasCardsException
from app.domain.exceptions.base import ExceptionType
from app.domain.exceptions.cards import CardHasInvoicesException, CardNotFoundException
from app.domain.exceptions.invoices import InvoiceNotFoundException
from app.domain.value_objects.invoices import InvoiceStatus


@pytest.mark.parametrize(
    "purchase, closing_day, due_day, expected",
    [
        # spec reference case
        (date(2026, 12, 5), 5, 10, InvoiceCycle(2026, 12, date(2026, 12, 5), date(2026, 12, 10))),
        (date(2026, 12, 6), 5, 10, InvoiceCycle(2027, 1, date(2027, 1, 5), date(2027, 1, 10))),
        # cycle 06/10-05/11 is the "November" invoice (reference = due month)
        (date(2026, 10, 6), 5, 10, InvoiceCycle(2026, 11, date(2026, 11, 5), date(2026, 11, 10))),
        # due day before closing day: due falls in the month after closing
        (date(2026, 11, 20), 25, 5, InvoiceCycle(2026, 12, date(2026, 11, 25), date(2026, 12, 5))),
        (date(2026, 12, 26), 25, 5, InvoiceCycle(2027, 2, date(2027, 1, 25), date(2027, 2, 5))),
        # closing 31 clamped in February (2027 is not leap; 2028 is)
        (date(2027, 2, 10), 31, 10, InvoiceCycle(2027, 3, date(2027, 2, 28), date(2027, 3, 10))),
        (date(2028, 2, 29), 31, 10, InvoiceCycle(2028, 3, date(2028, 2, 29), date(2028, 3, 10))),
        (date(2027, 3, 1), 31, 10, InvoiceCycle(2027, 4, date(2027, 3, 31), date(2027, 4, 10))),
        # due 31 clamped too
        (date(2027, 2, 1), 1, 31, InvoiceCycle(2027, 2, date(2027, 2, 1), date(2027, 2, 28))),
        # same closing and due day: due is the next month
        (
            date(2026, 11, 10),
            10,
            10,
            InvoiceCycle(2026, 12, date(2026, 11, 10), date(2026, 12, 10)),
        ),
    ],
)
def test_invoice_cycle_for(
    purchase: date, closing_day: int, due_day: int, expected: InvoiceCycle
) -> None:
    assert invoice_cycle_for(purchase, closing_day=closing_day, due_day=due_day) == expected


def test_clamp_day_caps_at_last_day_of_month() -> None:
    assert clamp_day(2026, 4, 31) == date(2026, 4, 30)
    assert clamp_day(2026, 4, 15) == date(2026, 4, 15)


@pytest.mark.parametrize(
    "paid_at, today, expected",
    [
        (date(2026, 12, 1), date(2027, 1, 1), InvoiceStatus.PAID),
        (None, date(2026, 12, 5), InvoiceStatus.OPEN),  # closing day itself is still open
        (None, date(2026, 12, 6), InvoiceStatus.CLOSED),
        (date(2026, 12, 3), date(2026, 12, 4), InvoiceStatus.PAID),  # paid early
    ],
)
def test_invoice_status(paid_at: date | None, today: date, expected: InvoiceStatus) -> None:
    assert invoice_status(paid_at=paid_at, closing_date=date(2026, 12, 5), today=today) == expected


def test_new_exceptions_map_to_expected_types() -> None:
    assert CardNotFoundException().type == ExceptionType.NOT_FOUND
    assert InvoiceNotFoundException().type == ExceptionType.NOT_FOUND
    assert CardHasInvoicesException().type == ExceptionType.BAD_REQUEST
    assert AccountHasCardsException().type == ExceptionType.BAD_REQUEST


@pytest.mark.parametrize("closing_day", range(1, 32))
def test_consecutive_cycles_never_share_a_reference_month(closing_day: int) -> None:
    """The (card, year, month) unique index needs one invoice per month for every day pair"""
    for due_day in range(1, 32):
        seen: dict[tuple[int, int], date] = {}
        purchase = date(2026, 1, 1)
        while purchase.year < 2029:
            cycle = invoice_cycle_for(purchase, closing_day=closing_day, due_day=due_day)
            key = (cycle.reference_year, cycle.reference_month)
            assert (
                seen.setdefault(key, cycle.closing_date) == cycle.closing_date
            ), f"closing {closing_day}, due {due_day}: two cycles fall due in {key}"
            assert cycle.due_date >= cycle.closing_date
            purchase = cycle.closing_date + timedelta(days=1)


def test_due_after_closing_day_in_short_month_stays_in_closing_month() -> None:
    # closes 30 / due 31: February closes 28/02 and is due the same day, March is due 31/03
    assert invoice_cycle_for(date(2027, 2, 15), closing_day=30, due_day=31) == InvoiceCycle(
        2027, 2, date(2027, 2, 28), date(2027, 2, 28)
    )
    assert invoice_cycle_for(date(2027, 3, 15), closing_day=30, due_day=31) == InvoiceCycle(
        2027, 3, date(2027, 3, 30), date(2027, 3, 31)
    )
