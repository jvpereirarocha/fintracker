from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal

from app.domain.business_logic.conversor import (
    clean_brl_format_to_decimal,
    clean_signed_brl_format_to_decimal,
    validate_date_format,
)
from app.domain.exceptions.transactions import InvalidFormatCurrencyException

# money columns are Numeric(14, 2): 12 digits before the decimal point
MONEY_LIMIT = Decimal("1000000000000")


def _parse(value: object, convert: Callable[[str], Decimal]) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, str):
        # ValueError becomes a 422 naming the field, instead of crashing the request
        raise ValueError("must be a BRL text such as 'R$ 1.000,00'")
    amount = convert(value)
    if abs(amount) >= MONEY_LIMIT:
        raise InvalidFormatCurrencyException(
            message="Valor muito alto. O máximo é R$ 999.999.999.999,99"
        )
    return amount


def parse_signed_money(value: object) -> Decimal | None:
    """BRL text that may start with a minus: '-R$ 150,00'"""
    return _parse(value, lambda text: clean_signed_brl_format_to_decimal(amount=text))


def parse_money(value: object) -> Decimal | None:
    return _parse(value, lambda text: clean_brl_format_to_decimal(amount=text))


def parse_br_date(value: object) -> date | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("must be a date text such as '01/11/2026'")
    parsed: datetime | None = validate_date_format(date_reference=value)
    return parsed.date() if parsed else None
