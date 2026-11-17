from datetime import datetime

from sqlalchemy import Index, String, func
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.infra.database.base import mapped_registry as base_mapped_registry


@base_mapped_registry.mapped_as_dataclass
class Bank:
    """Brazilian bank list, synced from BrasilAPI by `make sync-banks`"""

    __tablename__ = "bank"

    bank_id: Mapped[int] = mapped_column(init=False, primary_key=True, autoincrement=True)
    code: Mapped[int | None] = mapped_column(nullable=True)
    ispb: Mapped[str] = mapped_column(String(8), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # normalize_search_text(name + full_name): lets "itau" match "ITAÚ UNIBANCO S.A."
    search_name: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(init=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        init=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("bank_ispb_idx", "ispb", unique=True),
        Index("bank_search_name_idx", "search_name"),
    )
