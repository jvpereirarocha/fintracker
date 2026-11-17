from decimal import Decimal

import pytest

from app.domain.business_logic.conversor import clean_signed_brl_format_to_decimal
from app.domain.business_logic.text import normalize_search_text
from app.domain.exceptions.accounts import AccountNotFoundException
from app.domain.exceptions.banks import BankNotFoundException
from app.domain.exceptions.base import BaseDomainException, ExceptionType


def test_normalize_search_text_strips_accents_case_and_spaces() -> None:
    assert normalize_search_text("  ITAÚ   Unibanco S.A. ") == "itau unibanco s.a."


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("R$ 1.000,00", Decimal("1000.00")),
        ("-R$ 150,00", Decimal("-150.00")),
        ("R$ 0,00", Decimal("0.00")),
    ],
)
def test_clean_signed_brl_accepts_leading_minus(raw: str, expected: Decimal) -> None:
    assert clean_signed_brl_format_to_decimal(raw) == expected


@pytest.mark.parametrize("raw", ["150", "R$ -150,00", "--R$ 1,00"])
def test_clean_signed_brl_rejects_malformed(raw: str) -> None:
    with pytest.raises(BaseDomainException) as exc_info:
        clean_signed_brl_format_to_decimal(raw)
    assert exc_info.value.type == ExceptionType.BAD_REQUEST


def test_not_found_exceptions_map_to_not_found() -> None:
    assert BankNotFoundException().type == ExceptionType.NOT_FOUND
    assert AccountNotFoundException().type == ExceptionType.NOT_FOUND
