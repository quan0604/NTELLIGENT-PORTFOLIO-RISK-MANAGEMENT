from collections.abc import Sequence
from typing import Protocol

from app.market_data.types import PriceRecord, UpsertCounts


class PriceHistoryRepository(Protocol):
    """Storage boundary for a future TV2 adapter.

    A database implementation resolves each symbol to ``assets.id`` and uses
    the ERD's unique key ``(asset_id, session_date)`` for its upsert.
    """

    def upsert_by_symbol_and_session_date(
        self, records: Sequence[PriceRecord]
    ) -> UpsertCounts: ...
