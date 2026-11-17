"""Fills the bank table from BrasilAPI: `make sync-banks`"""

import asyncio
import sys

import httpx

from app.domain.exceptions.banks import BankSyncException
from app.infra.banks.brasilapi import fetch_banks
from app.infra.database.session import LocalSessionMaker
from app.infra.repositories.banks import AdapterBankRepo
from app.usecases.banks.sync_banks import SyncBanksUseCase


def main() -> int:
    with httpx.Client() as client, LocalSessionMaker() as session:
        use_case = SyncBanksUseCase(
            bank_repo=AdapterBankRepo(session=session),
            fetcher=lambda: fetch_banks(client=client),
        )
        try:
            total = asyncio.run(use_case.execute())
        except BankSyncException as exc:
            print(f"Bank sync failed: {exc.message}", file=sys.stderr)
            return 1
    print(f"Synced {total} banks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
