import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO
from collections.abc import Iterable, Mapping

from app.market_data.calendar import SessionCalendar
from app.market_data.catalog import Asset
from app.market_data.repository import PriceHistoryRepository
from app.market_data.types import ImportIssue, PriceKey, PriceRecord, UpsertCounts


CSV_FIELDS = ("symbol", "session_date", "close", "source")
OHLCV_FIELDS = ("open", "high", "low", "volume")
PRICE_SOURCES = frozenset({"csv", "twelvedata", "fixture"})
MAX_CLOSE_DECIMAL_PLACES = 8
MAX_CLOSE_VALUE_EXCLUSIVE = Decimal("1E16")
MAX_VOLUME = 2**63 - 1


@dataclass(frozen=True, slots=True)
class ParsedPriceBatch:
    records: tuple[PriceRecord, ...]
    errors: tuple[ImportIssue, ...]
    missing_prices: tuple[PriceKey, ...]


@dataclass(frozen=True, slots=True)
class ImportOutcome:
    batch: ParsedPriceBatch
    counts: UpsertCounts
    status: str


def _parse_ohlcv(row, close, add_issue) -> tuple[Decimal | None, Decimal | None, Decimal | None, int | None]:
    text = {name: str(row.get(name) or "").strip() for name in OHLCV_FIELDS}
    prices: list[Decimal] = []
    given = [text[name] for name in ("open", "high", "low")]
    if any(given) and not all(given):
        add_issue("incomplete_ohlc", "open, high and low must be given together")
    elif all(given):
        try:
            prices = [Decimal(value) for value in given]
        except InvalidOperation:
            add_issue("invalid_ohlc", "open, high and low must be decimal numbers")
        else:
            if not all(p.is_finite() and 0 < p < MAX_CLOSE_VALUE_EXCLUSIVE for p in prices):
                add_issue("invalid_ohlc", "open, high and low must be positive")
                prices = []
            elif any(max(0, -p.as_tuple().exponent) > MAX_CLOSE_DECIMAL_PLACES for p in prices):
                add_issue(
                    "invalid_ohlc",
                    f"open, high and low must have at most {MAX_CLOSE_DECIMAL_PLACES} decimal places",
                )
                prices = []
            elif close is not None and (prices[1] < max(prices[0], close) or prices[2] > min(prices[0], close)):
                add_issue("inconsistent_ohlc", "high must cover open and close, low must not exceed them")
                prices = []
    volume = None
    if text["volume"]:
        # Bỏ số 0 đầu trước khi đo độ dài, để int() không bao giờ nhận chuỗi quá dài.
        digits = text["volume"].lstrip("0") or "0"
        if (
            text["volume"].isascii()
            and text["volume"].isdigit()
            and len(digits) <= len(str(MAX_VOLUME))
            and int(digits) <= MAX_VOLUME
        ):
            volume = int(digits)
        else:
            add_issue("invalid_volume", f"volume must be an integer from 0 to {MAX_VOLUME}")
    open_, high, low = prices if prices else (None, None, None)
    return open_, high, low, volume


def parse_price_csv(
    csv_text: str,
    *,
    catalog: Mapping[str, Asset],
    calendar: SessionCalendar,
    is_simulated: bool,
    expected_pairs: Iterable[PriceKey] = (),
) -> ParsedPriceBatch:
    """Parse and validate the T06 CSV shape without using a database."""
    expected = {
        PriceKey(symbol=pair.symbol.strip().upper(), session_date=pair.session_date)
        for pair in expected_pairs
    }
    reader = csv.DictReader(StringIO(csv_text))
    if reader.fieldnames is None:
        issue = ImportIssue(
            line_number=1,
            symbol=None,
            session_date=None,
            code="missing_header",
            message="CSV is empty; required columns are symbol, session_date, close, source",
        )
        return ParsedPriceBatch((), (issue,), tuple(sorted(expected)))

    normalized_headers = [
        (field or "").strip().lstrip("\ufeff") for field in reader.fieldnames
    ]
    allowed_headers = {frozenset(CSV_FIELDS), frozenset(CSV_FIELDS + OHLCV_FIELDS)}
    if len(set(normalized_headers)) != len(normalized_headers) or frozenset(normalized_headers) not in allowed_headers:
        issue = ImportIssue(
            line_number=1,
            symbol=None,
            session_date=None,
            code="invalid_header",
            message=(
                f"CSV header must contain exactly: {', '.join(CSV_FIELDS)}; "
                f"optionally also: {', '.join(OHLCV_FIELDS)}"
            ),
        )
        return ParsedPriceBatch((), (issue,), tuple(sorted(expected)))
    reader.fieldnames = normalized_headers

    records: list[PriceRecord] = []
    errors: list[ImportIssue] = []
    seen: set[PriceKey] = set()

    for row in reader:
        line_number = reader.line_num
        if not any(str(value or "").strip() for value in row.values()):
            continue

        symbol_text = str(row.get("symbol") or "").strip()
        symbol = symbol_text.upper() or None
        session_text = str(row.get("session_date") or "").strip()
        context = f"{symbol or '<missing-symbol>'}/{session_text or '<missing-session-date>'}"
        row_issues: list[ImportIssue] = []

        def add_issue(code: str, detail: str) -> None:
            row_issues.append(
                ImportIssue(
                    line_number=line_number,
                    symbol=symbol,
                    session_date=session_text or None,
                    code=code,
                    message=f"{context}: {detail}",
                )
            )

        if None in row and any(str(value or "").strip() for value in row[None] or []):
            add_issue(
                "extra_columns",
                f"row has {len(row[None])} value(s) beyond the {len(normalized_headers)} header columns",
            )

        if not symbol:
            add_issue("missing_symbol", "symbol is required")
        elif symbol not in catalog:
            add_issue("unknown_symbol", "symbol is not in the active demo catalog")

        parsed_date: date | None = None
        if not session_text:
            add_issue("missing_session_date", "session_date is required")
        else:
            try:
                parsed_date = date.fromisoformat(session_text)
            except ValueError:
                add_issue("invalid_session_date", "session_date must use YYYY-MM-DD")
            else:
                if parsed_date.isoformat() != session_text:
                    add_issue("invalid_session_date", "session_date must use YYYY-MM-DD")
                    parsed_date = None
                else:
                    calendar_issue = calendar.issue_for(parsed_date)
                    if calendar_issue:
                        add_issue(calendar_issue, "date is outside calendar coverage or not an XNYS session")

        close_text = str(row.get("close") or "").strip()
        close: Decimal | None = None
        if not close_text:
            add_issue("missing_close", "close is required")
        else:
            try:
                close = Decimal(close_text)
            except InvalidOperation:
                add_issue("invalid_close", "close must be a decimal number")
            else:
                if not close.is_finite():
                    add_issue("non_finite_close", "close must be finite")
                    close = None
                elif close <= 0:
                    add_issue("non_positive_close", "close must be greater than zero")
                    close = None
                elif close >= MAX_CLOSE_VALUE_EXCLUSIVE:
                    add_issue("out_of_range", "close must be less than 10000000000000000")
                    close = None
                elif max(0, -close.as_tuple().exponent) > MAX_CLOSE_DECIMAL_PLACES:
                    add_issue(
                        "too_many_decimals",
                        f"close must have at most {MAX_CLOSE_DECIMAL_PLACES} decimal places",
                    )
                    close = None

        open_, high, low, volume = _parse_ohlcv(row, close, add_issue)

        source = str(row.get("source") or "").strip().lower()
        if source not in PRICE_SOURCES:
            add_issue("unsupported_source", "source must be csv, twelvedata, or fixture")
        elif source == "fixture" and not is_simulated:
            add_issue("fixture_must_be_simulated", "fixture price rows require is_simulated=true")

        if row_issues:
            errors.extend(row_issues)
            continue

        assert symbol is not None and parsed_date is not None and close is not None
        key = PriceKey(symbol=symbol, session_date=parsed_date)
        if key in seen:
            add_issue("duplicate_price_key", "symbol/session_date occurs more than once in this CSV")
            errors.extend(row_issues)
            continue

        seen.add(key)
        records.append(
            PriceRecord(
                symbol=symbol,
                session_date=parsed_date,
                close=close,
                source=source,
                is_simulated=is_simulated,
                open=open_,
                high=high,
                low=low,
                volume=volume,
            )
        )

    missing = tuple(sorted(expected.difference(record.key for record in records)))
    return ParsedPriceBatch(tuple(records), tuple(errors), missing)


def import_price_csv(
    csv_text: str,
    *,
    catalog: Mapping[str, Asset],
    calendar: SessionCalendar,
    repository: PriceHistoryRepository,
    is_simulated: bool,
    expected_pairs: Iterable[PriceKey] = (),
) -> ImportOutcome:
    """Validate a CSV and upsert valid rows through the repository boundary."""
    batch = parse_price_csv(
        csv_text,
        catalog=catalog,
        calendar=calendar,
        is_simulated=is_simulated,
        expected_pairs=expected_pairs,
    )
    counts = repository.upsert_by_symbol_and_session_date(batch.records)
    has_gaps = bool(batch.errors or batch.missing_prices)
    has_rows = bool(batch.records)
    status = "success" if not has_gaps else ("partial" if has_rows else "failed")
    return ImportOutcome(batch=batch, counts=counts, status=status)
