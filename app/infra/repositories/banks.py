from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractBankRepository
from app.domain.business_logic.text import normalize_search_text
from app.domain.entities.banks import BankData, BankEntity
from app.infra.database.orm_bank import Bank


class AdapterBankRepo(AbstractBankRepository):
    def __init__(self, session: SQLAlchemySession) -> None:
        self.session = session

    @staticmethod
    def _to_entity(bank: Bank) -> BankEntity:
        return BankEntity(
            bank_id=bank.bank_id,
            code=bank.code,
            ispb=bank.ispb,
            name=bank.name,
            full_name=bank.full_name,
        )

    def search(self, search: str | None) -> list[BankEntity]:
        """All digits searches by code; anything else by accent/case-insensitive name"""
        query = select(Bank)
        term = (search or "").strip()
        if term.isdigit():
            query = query.where(Bank.code == int(term))
        elif term:
            query = query.where(Bank.search_name.contains(normalize_search_text(term)))
        query = query.order_by(Bank.code.asc().nulls_last(), Bank.name.asc())
        banks = self.session.execute(query).scalars().all()
        return [self._to_entity(bank) for bank in banks]

    def get_by_id(self, bank_id: int) -> BankEntity | None:
        bank = self.session.execute(
            select(Bank).where(Bank.bank_id == bank_id)
        ).scalar_one_or_none()
        return self._to_entity(bank) if bank else None

    def upsert_many(self, banks: list[BankData]) -> int:
        rows = [
            {
                "code": bank.code,
                "ispb": bank.ispb,
                "name": bank.name,
                "full_name": bank.full_name,
                "search_name": normalize_search_text(f"{bank.name} {bank.full_name}"),
            }
            for bank in banks
        ]
        statement = insert(Bank).values(rows)
        statement = statement.on_conflict_do_update(
            index_elements=["ispb"],
            set_={
                "code": statement.excluded.code,
                "name": statement.excluded.name,
                "full_name": statement.excluded.full_name,
                "search_name": statement.excluded.search_name,
                "updated_at": func.now(),
            },
        )
        self.session.execute(statement)
        self.session.commit()
        return len(rows)
