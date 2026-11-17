from app.domain.abstractions.repositories import AbstractBankRepository
from app.domain.abstractions.usecases import AbstractUseCase
from app.domain.entities.banks import BankEntity


class ListBanksUseCase(AbstractUseCase):
    def __init__(self, bank_repo: AbstractBankRepository) -> None:
        self.bank_repo = bank_repo

    async def execute(self, search: str | None) -> list[BankEntity]:
        return self.bank_repo.search(search=search)
