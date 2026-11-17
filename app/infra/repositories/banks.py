from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractBankRepository
from app.domain.business_logic.text import normalize_search_text
from app.domain.entities.banks import BankData
from app.infra.database.orm_bank import Bank


class AdapterBankRepo(AbstractBankRepository):
    def __init__(self, session: SQLAlchemySession) -> None:
        self.session = session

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
