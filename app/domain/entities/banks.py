from dataclasses import dataclass


@dataclass(frozen=True)
class BankData:
    """A bank as it comes from the bank list source, before it is stored"""

    code: int | None
    ispb: str
    name: str
    full_name: str


@dataclass(frozen=True)
class BankEntity:
    bank_id: int
    code: int | None
    ispb: str
    name: str
    full_name: str
