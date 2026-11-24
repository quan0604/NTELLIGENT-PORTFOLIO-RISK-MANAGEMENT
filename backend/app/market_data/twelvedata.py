"""Server-side Twelve Data daily-price adapter using the T06 import boundary."""

from __future__ import annotations

import csv
import json
import os
import socket
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import StringIO
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.market_data.calendar import SessionCalendar
from app.market_data.catalog import Asset
from app.market_data.csv_importer import ImportOutcome, ParsedPriceBatch, parse_price_csv
from app.market_data.repository import PriceHistoryRepository
from app.market_data.types import ImportIssue, PriceKey, PriceRecord, UpsertCounts

SOURCE = "twelvedata"
DEFAULT_API_BASE_URL = "https://api.twelvedata.com"
TRANSIENT_CODES = frozenset({"429", "500", "502", "503", "504"})
# Trần kích thước phản hồi của nhà cung cấp (T17-IMP-2, mục 5e): 2 MiB. Phản hồi lớn hơn bị coi là lỗi
# không thử lại; transport mặc định chỉ đọc tối đa trần + 1 byte để không nạp cả phản hồi vào bộ nhớ.
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
# Python 3.12's C JSON scanner does not always enforce sys.getrecursionlimit().
# Guard nesting explicitly so deeply nested responses fail the same way on every
# platform, before the parser can exhaust the interpreter or C stack.
MAX_JSON_NESTING_DEPTH = 1000
RESPONSE_TOO_LARGE_MESSAGE = (
    "Twelve Data trả phản hồi vượt quá giới hạn 2 MiB; không đọc tiếp và không thử lại."
)


class TwelveDataConfigurationError(RuntimeError):
    """The server has no usable Twelve Data credentials or request settings."""


class TwelveDataInputError(ValueError):
    """The requested symbol or XNYS date range cannot be synchronized."""


class TwelveDataRequestError(RuntimeError):
    """A provider or transport failure, with retry and run-history metadata."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool,
        attempts: int = 1,
        http_status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.attempts = attempts
        self.http_status = http_status

    def after_attempts(self, attempts: int) -> TwelveDataRequestError:
        return TwelveDataRequestError(
            self.code,
            self.message,
            retryable=self.retryable,
            attempts=attempts,
            http_status=self.http_status,
        )


@dataclass(frozen=True, slots=True)
class TwelveDataSettings:
    """Private server-side API configuration; the key is excluded from repr."""

    api_key: str = field(repr=False)
    base_url: str = DEFAULT_API_BASE_URL
    timeout_seconds: float = 10.0
    max_attempts: int = 3
    retry_delay_seconds: float = 0.5
    max_retry_delay_seconds: float = 2.0

    def __post_init__(self) -> None:
        if not self.api_key.strip():
            raise TwelveDataConfigurationError("TWELVE_DATA_API_KEY is not configured.")
        if self.timeout_seconds <= 0 or self.max_attempts < 1:
            raise TwelveDataConfigurationError("Twelve Data timeout and attempt settings must be positive.")
        if self.retry_delay_seconds < 0 or self.max_retry_delay_seconds < 0:
            raise TwelveDataConfigurationError("Twelve Data retry delays cannot be negative.")

    @classmethod
    def from_environment(cls) -> TwelveDataSettings:
        api_key = os.getenv("TWELVE_DATA_API_KEY", "").strip()
        if not api_key:
            raise TwelveDataConfigurationError("TWELVE_DATA_API_KEY is not configured.")
        return cls(api_key=api_key)


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status_code: int
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)


class HttpTransport(Protocol):
    def __call__(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: float,
    ) -> HttpResponse: ...


@dataclass(frozen=True, slots=True)
class SymbolFetchReport:
    symbol: str
    attempts: int
    batch: ParsedPriceBatch | None
    provider_error: TwelveDataRequestError | None = None


@dataclass(frozen=True, slots=True)
class TwelveDataSyncOutcome:
    requested_symbols: tuple[str, ...]
    requested_start: date
    requested_end: date
    symbol_reports: tuple[SymbolFetchReport, ...]
    import_outcome: ImportOutcome
    provider_failures: tuple[tuple[str, TwelveDataRequestError], ...]
    last_error: str | None

    @property
    def status(self) -> str:
        return self.import_outcome.status

    @property
    def records_rejected(self) -> int:
        return len(
            {
                (issue.symbol, issue.line_number)
                for issue in self.import_outcome.batch.errors
            }
        )

    @property
    def attempts_by_symbol(self) -> dict[str, int]:
        return {report.symbol: report.attempts for report in self.symbol_reports}

    def to_t11_fields(self) -> dict[str, Any]:
        """Return adapter-owned fields for a TV2 ``PriceSyncRun`` update.

        TV2 still owns run IDs, timestamps, database transactions, and status
        persistence. ``records_upserted`` deliberately excludes unchanged rows,
        matching the T06 ``inserted + updated`` count.
        """

        batch = self.import_outcome.batch
        return {
            "source": SOURCE,
            "status": self.status,
            "requested_start": self.requested_start.isoformat(),
            "requested_end": self.requested_end.isoformat(),
            "symbols_requested": len(self.requested_symbols),
            "records_upserted": self.import_outcome.counts.records_upserted,
            "records_rejected": self.records_rejected,
            "missing": [
                {"symbol": pair.symbol, "date": pair.session_date.isoformat()}
                for pair in batch.missing_prices
            ],
            "last_error": self.last_error,
        }


@dataclass(frozen=True, slots=True)
class _Window:
    start: date
    end: date
    sessions: tuple[date, ...]


def _response_too_large() -> TwelveDataRequestError:
    """Lỗi cố định cho phản hồi vượt trần. Thông điệp không chứa thân phản hồi."""
    return TwelveDataRequestError(
        "response_too_large",
        RESPONSE_TOO_LARGE_MESSAGE,
        retryable=False,
    )


def _read_capped(stream: Any) -> bytes:
    """Đọc tối đa trần + 1 byte để biết phản hồi có vượt trần hay không mà không nạp cả phản hồi."""
    body = stream.read(MAX_RESPONSE_BYTES + 1)
    if len(body) > MAX_RESPONSE_BYTES:
        raise _response_too_large()
    return body


def _urllib_transport(
    url: str, *, headers: Mapping[str, str], timeout: float
) -> HttpResponse:
    request = Request(url, headers=dict(headers), method="GET")
    opener = build_opener(_NoRedirectHandler())
    try:
        with opener.open(request, timeout=timeout) as response:
            return HttpResponse(
                status_code=int(response.status),
                body=_read_capped(response),
                headers=dict(response.headers.items()),
            )
    except HTTPError as error:
        return HttpResponse(
            status_code=int(error.code),
            body=_read_capped(error),
            headers=dict(error.headers.items()) if error.headers else {},
        )


class _NoRedirectHandler(HTTPRedirectHandler):
    """Reject redirects so the provider key is never forwarded to another URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


def _parse_date(value: date | str, *, field_name: str) -> date:
    if isinstance(value, datetime):
        raise TwelveDataInputError(f"{field_name} must be a calendar date, not a datetime.")
    if isinstance(value, date):
        return value
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise TwelveDataInputError(f"{field_name} must use YYYY-MM-DD.") from error
    if parsed.isoformat() != value:
        raise TwelveDataInputError(f"{field_name} must use YYYY-MM-DD.")
    return parsed


def _normalize_request(
    symbols: Iterable[str],
    start_date: date | str,
    end_date: date | str,
    *,
    catalog: Mapping[str, Asset],
    calendar: SessionCalendar,
) -> tuple[tuple[str, ...], _Window]:
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_symbol in symbols:
        symbol = str(raw_symbol).strip().upper()
        if not symbol:
            raise TwelveDataInputError("symbol is required.")
        if symbol in seen:
            raise TwelveDataInputError(f"Duplicate symbol: {symbol}.")
        if symbol not in catalog:
            raise TwelveDataInputError(f"Unknown symbol: {symbol}.")
        seen.add(symbol)
        normalized.append(symbol)
    if not normalized:
        raise TwelveDataInputError("At least one symbol is required.")

    start = _parse_date(start_date, field_name="start_date")
    end = _parse_date(end_date, field_name="end_date")
    if start > end:
        raise TwelveDataInputError("start_date must not be after end_date.")
    for field_name, requested in (("start_date", start), ("end_date", end)):
        calendar_issue = calendar.issue_for(requested)
        if calendar_issue:
            raise TwelveDataInputError(
                f"{field_name} {requested.isoformat()} is not a covered XNYS session ({calendar_issue})."
            )
    sessions = getattr(calendar, "sessions", None)
    if sessions is None:
        raise TwelveDataInputError("The supplied XNYS calendar must expose its covered sessions.")
    window_sessions = tuple(sorted(session for session in sessions if start <= session <= end))
    if not window_sessions:
        raise TwelveDataInputError("The requested range contains no supplied XNYS sessions.")
    return tuple(normalized), _Window(start, end, window_sessions)


def _json_nesting_exceeds(text: str, limit: int) -> bool:
    """Return True when arrays/objects nest deeper than ``limit``."""
    depth = 0
    in_string = False
    escaped = False
    for character in text:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > limit:
                return True
        elif character in "]}":
            depth -= 1
    return False


def _json_payload(response: HttpResponse) -> Any:
    try:
        text = response.body.decode("utf-8")
        if _json_nesting_exceeds(text, MAX_JSON_NESTING_DEPTH):
            raise ValueError("JSON nesting depth exceeds the allowed limit.")
        # Twelve Data documents close values as decimal strings. Decimal JSON
        # parsing also preserves an exact decimal if a response encodes a number.
        return json.loads(text, parse_float=Decimal)
    except (UnicodeDecodeError, ValueError, InvalidOperation, RecursionError) as error:
        raise TwelveDataRequestError(
            "invalid_json",
            "Twelve Data returned a response that is not valid JSON.",
            retryable=False,
            http_status=response.status_code,
        ) from error


def _provider_error(payload: Any) -> tuple[str, str] | None:
    if not isinstance(payload, Mapping):
        return None
    status = str(payload.get("status", "")).strip().lower()
    if status != "error" and not ("code" in payload and "message" in payload and "values" not in payload):
        return None
    code = str(payload.get("code", "provider_error"))
    message = str(payload.get("message", "Twelve Data reported a provider error."))
    return code, message


def _response_error(response: HttpResponse, payload: Any) -> TwelveDataRequestError | None:
    provider_error = _provider_error(payload)
    if 300 <= response.status_code < 400:
        return TwelveDataRequestError(
            "redirect_not_allowed",
            "Twelve Data returned an HTTP redirect; redirects are disabled.",
            retryable=False,
            http_status=response.status_code,
        )
    if response.status_code == 429:
        code, message = provider_error or ("429", "Twelve Data rate limit reached.")
        return TwelveDataRequestError(
            code,
            message,
            retryable=True,
            http_status=response.status_code,
        )
    if not 200 <= response.status_code < 300:
        code, message = provider_error or (
            str(response.status_code),
            f"Twelve Data returned HTTP {response.status_code}.",
        )
        return TwelveDataRequestError(
            code,
            message,
            retryable=str(response.status_code) in TRANSIENT_CODES,
            http_status=response.status_code,
        )
    if provider_error:
        code, message = provider_error
        return TwelveDataRequestError(
            code,
            message,
            retryable=code in TRANSIENT_CODES,
            http_status=response.status_code,
        )
    return None


def _retry_delay(
    response: HttpResponse | None, *, attempt: int, settings: TwelveDataSettings
) -> float:
    if response is not None:
        for name, value in response.headers.items():
            if name.lower() == "retry-after":
                try:
                    return min(max(float(value), 0.0), settings.max_retry_delay_seconds)
                except (TypeError, ValueError):
                    break
    backoff = settings.retry_delay_seconds * (2 ** max(attempt - 1, 0))
    return min(backoff, settings.max_retry_delay_seconds)


def _request_series(
    symbol: str,
    asset: Asset,
    window: _Window,
    *,
    settings: TwelveDataSettings,
    transport: HttpTransport,
    sleeper: Callable[[float], None],
) -> tuple[Mapping[str, Any], int]:
    params = urlencode(
        {
            "symbol": symbol,
            "exchange": asset.exchange,
            "interval": "1day",
            "start_date": window.start.isoformat(),
            "end_date": window.end.isoformat(),
            "adjust": "none",
            "order": "asc",
        }
    )
    url = f"{settings.base_url.rstrip('/')}/time_series?{params}"
    headers = {
        "Accept": "application/json",
        "Authorization": f"apikey {settings.api_key}",
    }
    for attempt in range(1, settings.max_attempts + 1):
        response: HttpResponse | None = None
        try:
            response = transport(url, headers=headers, timeout=settings.timeout_seconds)
        except (TimeoutError, socket.timeout):
            error = TwelveDataRequestError(
                "timeout", "Twelve Data request timed out.", retryable=True
            )
        except (URLError, ConnectionError, OSError) as cause:
            reason = getattr(cause, "reason", None)
            if isinstance(reason, (TimeoutError, socket.timeout)):
                code, message = "timeout", "Twelve Data request timed out."
            else:
                code, message = "network_error", "Twelve Data could not be reached."
            error = TwelveDataRequestError(code, message, retryable=True)
        else:
            # Transport tiêm vào không bị ràng buộc bởi _read_capped, nên kiểm lại độ dài thân ở đây.
            if len(response.body) > MAX_RESPONSE_BYTES:
                raise _response_too_large()
            try:
                payload = _json_payload(response) if response.body else None
            except TwelveDataRequestError:
                if 200 <= response.status_code < 300:
                    raise
                payload = None
            error = _response_error(response, payload)
            if error is None:
                if not isinstance(payload, Mapping) or not isinstance(payload.get("values"), list):
                    raise TwelveDataRequestError(
                        "invalid_response",
                        "Twelve Data response must contain a values array.",
                        retryable=False,
                        http_status=response.status_code,
                    )
                return payload, attempt

        if settings.api_key in error.message:
            error = TwelveDataRequestError(
                error.code,
                error.message.replace(settings.api_key, "[redacted]"),
                retryable=error.retryable,
                http_status=error.http_status,
            )
        if not error.retryable or attempt >= settings.max_attempts:
            raise error.after_attempts(attempt)
        sleeper(_retry_delay(response, attempt=attempt, settings=settings))

    raise AssertionError("retry loop must return or raise")


def _date_from_provider(value: Any) -> str:
    """Extract the provider's exchange-local daily date without UTC conversion."""

    if not isinstance(value, str):
        return "" if value is None else str(value)
    text = value.strip()
    if len(text) < 10:
        return text
    candidate = text[:10]
    try:
        parsed = date.fromisoformat(candidate)
    except ValueError:
        return text
    suffix = text[10:]
    if suffix:
        normalized_suffix = suffix
        if normalized_suffix.startswith(" "):
            normalized_suffix = "T" + normalized_suffix[1:]
        if normalized_suffix.endswith("Z"):
            normalized_suffix = normalized_suffix[:-1] + "+00:00"
        try:
            datetime.fromisoformat(candidate + normalized_suffix)
        except ValueError:
            return text
    return parsed.isoformat()


def _close_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, int):
        return str(Decimal(value))
    if isinstance(value, str):
        try:
            # Parse the source text directly as Decimal; never route prices
            # through binary floating point.
            return str(Decimal(value.strip()))
        except InvalidOperation:
            return value
    # JSON decoding above uses Decimal for fractional numeric values. Anything
    # else is malformed provider data and will be rejected by the T06 parser.
    return str(value)


def _parse_provider_rows(
    symbol: str,
    payload: Mapping[str, Any],
    window: _Window,
    *,
    catalog: Mapping[str, Asset],
    calendar: SessionCalendar,
) -> ParsedPriceBatch:
    csv_buffer = StringIO()
    writer = csv.writer(csv_buffer, lineterminator="\n")
    writer.writerow(("symbol", "session_date", "close", "source"))
    pre_issues: list[ImportIssue] = []
    metadata = payload.get("meta")
    metadata_symbol = metadata.get("symbol") if isinstance(metadata, Mapping) else None
    metadata_mismatch = (
        metadata_symbol is not None
        and str(metadata_symbol).strip().upper() != symbol
    )
    if metadata_mismatch and not payload["values"]:
        pre_issues.append(
            ImportIssue(
                line_number=1,
                symbol=symbol,
                session_date=None,
                code="symbol_mismatch",
                message=f"{symbol}/<missing-session-date>: provider metadata returned a different symbol",
            )
        )

    for index, raw_row in enumerate(payload["values"], start=2):
        if not isinstance(raw_row, Mapping):
            pre_issues.append(
                ImportIssue(
                    line_number=index,
                    symbol=symbol,
                    session_date=None,
                    code="invalid_provider_row",
                    message=f"{symbol}/<missing-session-date>: provider row must be an object",
                )
            )
            continue
        returned_symbol = raw_row.get("symbol")
        session_text = _date_from_provider(raw_row.get("datetime"))
        row_symbol_mismatch = (
            returned_symbol is not None
            and str(returned_symbol).strip().upper() != symbol
        )
        if metadata_mismatch or row_symbol_mismatch:
            pre_issues.append(
                ImportIssue(
                    line_number=index,
                    symbol=symbol,
                    session_date=session_text or None,
                    code="symbol_mismatch",
                    message=f"{symbol}/{session_text or '<missing-session-date>'}: provider returned a different symbol",
                )
            )
            continue
        try:
            parsed_date = date.fromisoformat(session_text)
        except ValueError:
            parsed_date = None
        if parsed_date is not None and not window.start <= parsed_date <= window.end:
            pre_issues.append(
                ImportIssue(
                    line_number=index,
                    symbol=symbol,
                    session_date=session_text,
                    code="outside_requested_range",
                    message=f"{symbol}/{session_text}: provider returned a date outside the requested range",
                )
            )
            continue
        writer.writerow((symbol, session_text, _close_text(raw_row.get("close")), SOURCE))

    expected = tuple(PriceKey(symbol, session) for session in window.sessions)
    parsed = parse_price_csv(
        csv_buffer.getvalue(),
        catalog=catalog,
        calendar=calendar,
        is_simulated=False,
        expected_pairs=expected,
    )
    errors = tuple(sorted((*parsed.errors, *pre_issues), key=lambda issue: issue.line_number))
    return ParsedPriceBatch(parsed.records, errors, parsed.missing_prices)


def fetch_twelvedata_prices(
    symbol: str,
    start_date: date | str,
    end_date: date | str,
    *,
    catalog: Mapping[str, Asset],
    calendar: SessionCalendar,
    settings: TwelveDataSettings | None = None,
    transport: HttpTransport | None = None,
    sleeper: Callable[[float], None] = time.sleep,
) -> SymbolFetchReport:
    """Fetch and validate one symbol's daily closes without persisting them."""

    normalized_symbols, window = _normalize_request(
        (symbol,), start_date, end_date, catalog=catalog, calendar=calendar
    )
    normalized_symbol = normalized_symbols[0]
    active_settings = settings or TwelveDataSettings.from_environment()
    active_transport = transport or _urllib_transport
    payload, attempts = _request_series(
        normalized_symbol,
        catalog[normalized_symbol],
        window,
        settings=active_settings,
        transport=active_transport,
        sleeper=sleeper,
    )
    batch = _parse_provider_rows(
        normalized_symbol,
        payload,
        window,
        catalog=catalog,
        calendar=calendar,
    )
    return SymbolFetchReport(normalized_symbol, attempts, batch)


def sync_twelvedata_prices(
    symbols: Iterable[str],
    start_date: date | str,
    end_date: date | str,
    *,
    catalog: Mapping[str, Asset],
    calendar: SessionCalendar,
    repository: PriceHistoryRepository,
    settings: TwelveDataSettings | None = None,
    transport: HttpTransport | None = None,
    sleeper: Callable[[float], None] = time.sleep,
) -> TwelveDataSyncOutcome:
    """Fetch, validate, and upsert using the T06 `(symbol, session_date)` boundary."""

    normalized_symbols, window = _normalize_request(
        symbols, start_date, end_date, catalog=catalog, calendar=calendar
    )
    active_settings = settings or TwelveDataSettings.from_environment()
    active_transport = transport or _urllib_transport
    reports: list[SymbolFetchReport] = []
    batches: list[ParsedPriceBatch] = []
    provider_failures: list[tuple[str, TwelveDataRequestError]] = []

    for symbol in normalized_symbols:
        try:
            payload, attempts = _request_series(
                symbol,
                catalog[symbol],
                window,
                settings=active_settings,
                transport=active_transport,
                sleeper=sleeper,
            )
        except TwelveDataRequestError as error:
            expected = tuple(PriceKey(symbol, session) for session in window.sessions)
            failed_batch = ParsedPriceBatch((), (), expected)
            reports.append(SymbolFetchReport(symbol, error.attempts, None, error))
            batches.append(failed_batch)
            provider_failures.append((symbol, error))
            continue

        batch = _parse_provider_rows(
            symbol,
            payload,
            window,
            catalog=catalog,
            calendar=calendar,
        )
        reports.append(SymbolFetchReport(symbol, attempts, batch))
        batches.append(batch)

    records = tuple(record for batch in batches for record in batch.records)
    errors = tuple(error for batch in batches for error in batch.errors)
    missing_prices = tuple(
        sorted({pair for batch in batches for pair in batch.missing_prices})
    )
    aggregate_batch = ParsedPriceBatch(records, errors, missing_prices)
    counts = repository.upsert_by_symbol_and_session_date(records)
    has_issues = bool(errors or missing_prices or provider_failures)
    status = "success" if not has_issues else ("partial" if records else "failed")
    import_outcome = ImportOutcome(batch=aggregate_batch, counts=counts, status=status)

    messages = [f"{symbol}: {error.message}" for symbol, error in provider_failures]
    messages.extend(issue.message for issue in errors)
    if not messages and missing_prices:
        messages.append(f"Missing {len(missing_prices)} expected symbol/session price(s).")
    return TwelveDataSyncOutcome(
        requested_symbols=normalized_symbols,
        requested_start=window.start,
        requested_end=window.end,
        symbol_reports=tuple(reports),
        import_outcome=import_outcome,
        provider_failures=tuple(provider_failures),
        last_error="; ".join(messages) if messages else None,
    )
