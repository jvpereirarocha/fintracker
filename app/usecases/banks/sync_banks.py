from collections.abc import Callable

from app.domain.abstractions.repositories import AbstractBankRepository
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.banks import BankData
from app.domain.exceptions.banks import BankSyncException


class SyncBanksUseCase(AbstractUseCase):
    def __init__(
        self,
        bank_repo: AbstractBankRepository,
        fetcher: Callable[[], list[BankData]],
    ) -> None:
        self.bank_repo = bank_repo
        self.fetcher = fetcher

    async def execute(self) -> int:
        banks = self.fetcher()
        if not banks:
            # an empty answer is a bad response, not "there are no banks anymore"
            raise BankSyncException(message="Bank source returned no banks; nothing was changed")
        return self.bank_repo.upsert_many(banks=banks)
