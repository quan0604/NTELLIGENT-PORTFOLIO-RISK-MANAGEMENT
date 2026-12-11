from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True, order=True)
class PriceKey:
    symbol: str
    session_date: date


@dataclass(frozen=True, slots=True)
class PriceRecord:
    symbol: str
    session_date: date
    close: Decimal
    source: str
    is_simulated: bool
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    volume: int | None = None

    @property
    def key(self) -> PriceKey:
        return PriceKey(symbol=self.symbol, session_date=self.session_date)


@dataclass(frozen=True, slots=True)
class ImportIssue:
    line_number: int
    symbol: str | None
    session_date: str | None
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class UpsertCounts:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0

    @property
    def records_upserted(self) -> int:
        return self.inserted + self.updated
