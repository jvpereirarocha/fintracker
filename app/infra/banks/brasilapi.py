from typing import Any

import httpx

from app.domain.entities.banks import BankData
from app.domain.exceptions.banks import BankSyncException

BRASILAPI_BANKS_URL = "https://brasilapi.com.br/api/banks/v1"
TIMEOUT_IN_SECONDS = 10.0


def parse_banks(payload: list[dict[str, Any]]) -> list[BankData]:
    """
    Turns BrasilAPI rows into BankData

    Rows without ispb or name are skipped, a missing fullName falls back to the name,
    and a repeated ispb keeps its last row (ispb is the upsert key)
    """
    banks_by_ispb: dict[str, BankData] = {}
    for row in payload:
        ispb = (row.get("ispb") or "").strip()
        name = (row.get("name") or "").strip()
        if not ispb or not name:
            continue
        full_name = (row.get("fullName") or "").strip() or name
        code = row.get("code")
        banks_by_ispb[ispb] = BankData(
            code=int(code) if code is not None else None,
            ispb=ispb,
            name=name,
            full_name=full_name,
        )
    return list(banks_by_ispb.values())


def fetch_banks(client: httpx.Client) -> list[BankData]:
    try:
        response = client.get(BRASILAPI_BANKS_URL, timeout=TIMEOUT_IN_SECONDS)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise BankSyncException(message=f"BrasilAPI request failed: {exc}") from exc

    if not isinstance(payload, list):
        raise BankSyncException(message="BrasilAPI returned an unexpected body")
    return parse_banks(payload)
