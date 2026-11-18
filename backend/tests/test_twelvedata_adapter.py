from __future__ import annotations

import json
import logging
import sys
import threading
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Sequence
from urllib.parse import parse_qs, urlparse

import pytest

from app.market_data.calendar import load_demo_calendar
from app.market_data.catalog import load_demo_catalog
from app.market_data.repository import PriceHistoryRepository
from app.market_data.types import PriceKey, PriceRecord, UpsertCounts
from app.market_data.twelvedata import (
    HttpResponse,
    TwelveDataConfigurationError,
    TwelveDataRequestError,
    TwelveDataSettings,
    fetch_twelvedata_prices,
    sync_twelvedata_prices,
)


FIXTURE_DIR = Path(__file__).parent / "fixtures" / "twelvedata"
API_KEY = "test-server-side-key"
SETTINGS = TwelveDataSettings(api_key=API_KEY, retry_delay_seconds=0.1)


class InMemoryPriceRepository:
    def __init__(self) -> None:
        self.rows: dict[PriceKey, PriceRecord] = {}

    def upsert_by_symbol_and_session_date(
        self, records: Sequence[PriceRecord]
    ) -> UpsertCounts:
        inserted = updated = unchanged = 0
        for record in records:
            old_record = self.rows.get(record.key)
            if old_record is None:
                self.rows[record.key] = record
                inserted += 1
            elif old_record == record:
                unchanged += 1
            else:
                self.rows[record.key] = record
                updated += 1
        return UpsertCounts(inserted=inserted, updated=updated, unchanged=unchanged)


class StubTransport:
    def __init__(self, *responses_or_errors: HttpResponse | BaseException) -> None:
        self.responses_or_errors = list(responses_or_errors)
        self.calls: list[tuple[str, dict[str, str], float]] = []

    def __call__(self, url: str, *, headers: dict[str, str], timeout: float) -> HttpResponse:
        self.calls.append((url, dict(headers), timeout))
        value = self.responses_or_errors.pop(0)
        if isinstance(value, BaseException):
            raise value
        return value


def _response_from_fixture(name: str, *, status: int = 200, headers: dict[str, str] | None = None) -> HttpResponse:
    body = (FIXTURE_DIR / name).read_bytes()
    return HttpResponse(status_code=status, body=body, headers=headers or {})


def _complete_payload() -> dict:
    return json.loads((FIXTURE_DIR / "complete_aapl.json").read_text(encoding="utf-8"))


def _corrected_payload() -> dict:
    payload = _complete_payload()
    payload["values"][1]["close"] = "102.50"
    return payload


def _json_response(payload: dict, *, status: int = 200, headers: dict[str, str] | None = None) -> HttpResponse:
    return HttpResponse(
        status_code=status,
        body=json.dumps(payload).encode("utf-8"),
        headers=headers or {},
    )


@pytest.fixture
def catalog():
    return load_demo_catalog()


@pytest.fixture
def calendar():
    return load_demo_calendar()


def test_fetch_uses_daily_unadjusted_exchange_date_and_exact_decimal(catalog, calendar) -> None:
    transport = StubTransport(_response_from_fixture("complete_aapl.json"))
    result = fetch_twelvedata_prices(
        "aapl",
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        settings=SETTINGS,
        transport=transport,
    )

    assert result.symbol == "AAPL"
    assert result.attempts == 1
    assert result.batch is not None
    assert result.batch.errors == ()
    assert result.batch.missing_prices == ()
    assert [record.session_date for record in result.batch.records] == sorted(calendar.sessions)
    assert result.batch.records[0].close == Decimal("100.12345678")
    assert result.batch.records[2].close == Decimal("102.34")
    assert all(record.source == "twelvedata" and record.is_simulated is False for record in result.batch.records)

    url, headers, timeout = transport.calls[0]
    query = parse_qs(urlparse(url).query)
    assert urlparse(url).path == "/time_series"
    assert query == {
        "symbol": ["AAPL"],
        "exchange": ["NASDAQ"],
        "interval": ["1day"],
        "start_date": ["2026-10-13"],
        "end_date": ["2026-10-19"],
        "adjust": ["none"],
        "order": ["asc"],
    }
    assert headers["Authorization"] == f"apikey {API_KEY}"
    assert API_KEY not in url
    assert timeout == SETTINGS.timeout_seconds


def test_sync_imports_reimports_idempotently_and_updates_corrected_close(catalog, calendar) -> None:
    repository: PriceHistoryRepository = InMemoryPriceRepository()

    first = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_json_response(_complete_payload())),
    )
    second = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_json_response(_complete_payload())),
    )
    third = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_json_response(_corrected_payload())),
    )

    assert first.status == "success"
    assert first.import_outcome.counts == UpsertCounts(inserted=5, updated=0, unchanged=0)
    assert len(repository.rows) == 5
    assert second.status == "success"
    assert second.import_outcome.counts == UpsertCounts(inserted=0, updated=0, unchanged=5)
    assert len(repository.rows) == 5
    assert third.status == "success"
    assert third.import_outcome.counts == UpsertCounts(inserted=0, updated=1, unchanged=4)
    key = PriceKey("AAPL", date(2026, 10, 14))
    assert repository.rows[key].close == Decimal("102.50")
    assert len(repository.rows) == 5


def test_overprecision_sync_is_partial_preserves_old_close_then_corrected_retry_upserts_once(catalog, calendar) -> None:
    repository = InMemoryPriceRepository()
    key = PriceKey("AAPL", date(2026, 10, 14))
    repository.rows[key] = PriceRecord(
        symbol="AAPL",
        session_date=date(2026, 10, 14),
        close=Decimal("101.20"),
        source="csv",
        is_simulated=False,
    )

    rejected = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_response_from_fixture("too_many_decimals_aapl.json")),
    )

    assert rejected.status == "partial"
    assert rejected.import_outcome.counts == UpsertCounts(inserted=4, updated=0, unchanged=0)
    assert [(issue.line_number, issue.symbol, issue.session_date, issue.code) for issue in rejected.import_outcome.batch.errors] == [
        (3, "AAPL", "2026-10-14", "too_many_decimals")
    ]
    assert rejected.import_outcome.batch.missing_prices == (key,)
    assert repository.rows[key].close == Decimal("101.20")
    assert len(repository.rows) == 5

    corrected_payload = _complete_payload()
    corrected_payload["values"][1]["close"] = "102.12345678"
    corrected = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_json_response(corrected_payload)),
    )
    repeated = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_json_response(corrected_payload)),
    )

    assert corrected.status == "success"
    assert corrected.import_outcome.counts == UpsertCounts(inserted=0, updated=1, unchanged=4)
    assert repository.rows[key].close == Decimal("102.12345678")
    assert repeated.status == "success"
    assert repeated.import_outcome.counts == UpsertCounts(inserted=0, updated=0, unchanged=5)
    assert len(repository.rows) == 5


def test_overprecision_only_response_fails_and_reports_missing_price(catalog, calendar) -> None:
    result = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-14",
        "2026-10-14",
        catalog=catalog,
        calendar=calendar,
        repository=InMemoryPriceRepository(),
        settings=SETTINGS,
        transport=StubTransport(
            _json_response(
                {"values": [{"datetime": "2026-10-14", "close": "102.123456789"}]}
            )
        ),
    )

    assert result.status == "failed"
    assert result.import_outcome.counts == UpsertCounts()
    assert [(issue.symbol, issue.session_date, issue.code) for issue in result.import_outcome.batch.errors] == [
        ("AAPL", "2026-10-14", "too_many_decimals")
    ]
    assert result.import_outcome.batch.missing_prices == (PriceKey("AAPL", date(2026, 10, 14)),)


def test_numeric_24_8_boundary_rejects_oversized_prices_and_preserves_existing_keys(catalog, calendar) -> None:
    repository = InMemoryPriceRepository()
    old_values = {
        date(2026, 10, 14): Decimal("98.25"),
        date(2026, 10, 15): Decimal("99.50"),
    }
    for session_date, close in old_values.items():
        row = PriceRecord("AAPL", session_date, close, "csv", False)
        repository.rows[row.key] = row

    result = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_response_from_fixture("numeric_24_8_aapl.json")),
    )

    boundary_key = PriceKey("AAPL", date(2026, 10, 13))
    assert result.status == "partial"
    assert result.import_outcome.counts == UpsertCounts(inserted=3, updated=0, unchanged=0)
    assert repository.rows[boundary_key].close == Decimal("9999999999999999.99999999")
    assert repository.rows[PriceKey("AAPL", date(2026, 10, 14))].close == old_values[date(2026, 10, 14)]
    assert repository.rows[PriceKey("AAPL", date(2026, 10, 15))].close == old_values[date(2026, 10, 15)]
    assert [(issue.line_number, issue.symbol, issue.session_date, issue.code) for issue in result.import_outcome.batch.errors] == [
        (3, "AAPL", "2026-10-14", "out_of_range"),
        (4, "AAPL", "2026-10-15", "out_of_range"),
    ]
    assert result.import_outcome.batch.missing_prices == (
        PriceKey("AAPL", date(2026, 10, 14)),
        PriceKey("AAPL", date(2026, 10, 15)),
    )


def test_default_transport_refuses_cross_server_redirect_without_leaking_key(catalog, calendar, caplog, capsys) -> None:
    target_requests: list[str] = []
    source_authorization: list[str | None] = []
    fake_key = "td-redirect-test-secret"

    class TargetHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            target_requests.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"values":[]}')

        def log_message(self, format: str, *args: object) -> None:
            return

    target = ThreadingHTTPServer(("127.0.0.1", 0), TargetHandler)
    target_thread = threading.Thread(target=target.serve_forever, daemon=True)
    target_thread.start()

    target_url = f"http://127.0.0.1:{target.server_port}/redirected"

    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            source_authorization.append(self.headers.get("Authorization"))
            self.send_response(302)
            self.send_header("Location", target_url)
            self.end_headers()

        def log_message(self, format, *args: object) -> None:
            return

    source = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
    source_thread = threading.Thread(target=source.serve_forever, daemon=True)
    source_thread.start()
    try:
        settings = TwelveDataSettings(
            api_key=fake_key,
            base_url=f"http://127.0.0.1:{source.server_port}",
            max_attempts=3,
            retry_delay_seconds=0,
        )
        with caplog.at_level(logging.DEBUG):
            with pytest.raises(TwelveDataRequestError) as caught:
                fetch_twelvedata_prices(
                    "AAPL",
                    "2026-10-13",
                    "2026-10-13",
                    catalog=catalog,
                    calendar=calendar,
                    settings=settings,
                )
        captured = capsys.readouterr()

        assert caught.value.code == "redirect_not_allowed"
        assert caught.value.http_status == 302
        assert caught.value.retryable is False
        assert caught.value.attempts == 1
        assert len(source_authorization) == 1
        assert source_authorization == [f"apikey {fake_key}"]
        assert target_requests == []
        assert fake_key not in str(caught.value)
        assert fake_key not in caplog.text
        assert fake_key not in captured.out + captured.err
    finally:
        source.shutdown()
        source.server_close()
        source_thread.join(timeout=2)
        target.shutdown()
        target.server_close()
        target_thread.join(timeout=2)


def test_deeply_nested_http_200_json_is_invalid_and_not_retried(catalog, calendar) -> None:
    nesting_depth = 5000
    deeply_nested = b'{"values":' + b"[" * nesting_depth + b"0" + b"]" * nesting_depth + b"}"
    transport = StubTransport(HttpResponse(status_code=200, body=deeply_nested))

    with pytest.raises(TwelveDataRequestError) as caught:
        fetch_twelvedata_prices(
            "AAPL",
            "2026-10-13",
            "2026-10-13",
            catalog=catalog,
            calendar=calendar,
            settings=SETTINGS,
            transport=transport,
        )

    assert caught.value.code == "invalid_json"
    assert caught.value.retryable is False
    assert caught.value.attempts == 1
    assert len(transport.calls) == 1


def test_oversized_json_integer_is_invalid_and_not_retried(catalog, calendar) -> None:
    digit_limit = sys.get_int_max_str_digits()
    assert digit_limit > 0
    oversized_integer = b"9" * (digit_limit + 1)
    response = HttpResponse(
        status_code=200,
        body=b'{"values":[{"datetime":"2026-10-13","close":' + oversized_integer + b"}]}",
    )
    transport = StubTransport(response)

    with pytest.raises(TwelveDataRequestError) as caught:
        fetch_twelvedata_prices(
            "AAPL",
            "2026-10-13",
            "2026-10-13",
            catalog=catalog,
            calendar=calendar,
            settings=SETTINGS,
            transport=transport,
        )

    assert caught.value.code == "invalid_json"
    assert caught.value.retryable is False
    assert caught.value.attempts == 1
    assert len(transport.calls) == 1
    assert sys.get_int_max_str_digits() == digit_limit


def test_oversized_json_integer_fails_only_its_symbol_in_multi_symbol_sync(catalog, calendar) -> None:
    digit_limit = sys.get_int_max_str_digits()
    assert digit_limit > 0
    oversized_integer = b"9" * (digit_limit + 1)
    invalid_response = HttpResponse(
        status_code=200,
        body=b'{"values":[{"datetime":"2026-10-13","close":' + oversized_integer + b"}]}",
    )
    repository = InMemoryPriceRepository()
    valid_msft_payload = _complete_payload()
    valid_msft_payload["meta"]["symbol"] = "MSFT"
    transport = StubTransport(invalid_response, _json_response(valid_msft_payload))

    result = sync_twelvedata_prices(
        ["AAPL", "MSFT"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=transport,
    )

    assert result.status == "partial"
    assert result.import_outcome.counts == UpsertCounts(inserted=5, updated=0, unchanged=0)
    assert len(repository.rows) == 5
    assert {key.symbol for key in repository.rows} == {"MSFT"}
    assert [(symbol, error.code, error.retryable, error.attempts) for symbol, error in result.provider_failures] == [
        ("AAPL", "invalid_json", False, 1)
    ]
    assert result.import_outcome.batch.missing_prices == tuple(
        PriceKey("AAPL", session) for session in sorted(calendar.sessions)
    )
    assert len(transport.calls) == 2
    assert sys.get_int_max_str_digits() == digit_limit


def test_missing_session_is_listed_as_symbol_and_xnys_date(catalog, calendar) -> None:
    repository = InMemoryPriceRepository()
    result = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_response_from_fixture("missing_session_aapl.json")),
    )

    assert result.status == "partial"
    assert result.import_outcome.counts == UpsertCounts(inserted=4, updated=0, unchanged=0)
    assert result.import_outcome.batch.missing_prices == (PriceKey("AAPL", date(2026, 10, 15)),)
    assert result.to_t11_fields()["missing"] == [{"symbol": "AAPL", "date": "2026-10-15"}]
    assert result.to_t11_fields()["records_upserted"] == 4


def test_invalid_closes_are_rejected_and_also_count_as_missing(catalog, calendar) -> None:
    result = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=InMemoryPriceRepository(),
        settings=SETTINGS,
        transport=StubTransport(_response_from_fixture("invalid_close_aapl.json")),
    )

    assert result.status == "partial"
    assert [issue.code for issue in result.import_outcome.batch.errors] == [
        "non_finite_close",
        "non_positive_close",
        "invalid_close",
    ]
    assert result.import_outcome.batch.missing_prices == tuple(
        PriceKey("AAPL", date.fromisoformat(day))
        for day in ("2026-10-14", "2026-10-15", "2026-10-16")
    )
    assert all(issue.symbol == "AAPL" and issue.session_date for issue in result.import_outcome.batch.errors)


def test_t11_rejected_count_counts_rows_when_one_row_has_multiple_errors(catalog, calendar) -> None:
    payload = {
        "values": [{"datetime": "2026-10-17", "close": "0"}],
    }
    result = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=InMemoryPriceRepository(),
        settings=SETTINGS,
        transport=StubTransport(_json_response(payload)),
    )

    assert {(issue.code, issue.line_number) for issue in result.import_outcome.batch.errors} == {
        ("not_xnys_session", 2),
        ("non_positive_close", 2),
    }
    assert result.records_rejected == 1
    assert result.to_t11_fields()["records_rejected"] == 1


def test_duplicate_and_non_xnys_rows_are_rejected(catalog, calendar) -> None:
    payload = {
        "values": [
            {"datetime": "2026-10-13", "close": "100.00"},
            {"datetime": "2026-10-13 00:00:00", "close": "101.00"},
            {"datetime": "2026-10-17", "close": "102.00"},
        ]
    }
    result = fetch_twelvedata_prices(
        "AAPL",
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        settings=SETTINGS,
        transport=StubTransport(_json_response(payload)),
    )

    assert result.batch is not None
    assert {(issue.symbol, issue.session_date, issue.code) for issue in result.batch.errors} == {
        ("AAPL", "2026-10-13", "duplicate_price_key"),
        ("AAPL", "2026-10-17", "not_xnys_session"),
    }
    assert result.batch.missing_prices == tuple(
        PriceKey("AAPL", date.fromisoformat(day))
        for day in ("2026-10-14", "2026-10-15", "2026-10-16", "2026-10-19")
    )


def test_provider_metadata_symbol_mismatch_rejects_rows_with_exact_dates(catalog, calendar) -> None:
    payload = {
        "meta": {"symbol": "MSFT"},
        "values": [
            {"datetime": "2026-10-13", "close": "100.00"},
            {"datetime": "2026-10-14", "close": "101.00"},
        ],
    }
    result = fetch_twelvedata_prices(
        "AAPL",
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        settings=SETTINGS,
        transport=StubTransport(_json_response(payload)),
    )

    assert result.batch is not None
    assert result.batch.records == ()
    assert {(issue.symbol, issue.session_date, issue.code) for issue in result.batch.errors} == {
        ("AAPL", "2026-10-13", "symbol_mismatch"),
        ("AAPL", "2026-10-14", "symbol_mismatch"),
    }
    assert result.batch.missing_prices == tuple(
        PriceKey("AAPL", session) for session in sorted(calendar.sessions)
    )


def test_timeout_retries_then_returns_success(catalog, calendar) -> None:
    sleeps: list[float] = []
    transport = StubTransport(TimeoutError(), _response_from_fixture("complete_aapl.json"))
    result = fetch_twelvedata_prices(
        "AAPL",
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        settings=SETTINGS,
        transport=transport,
        sleeper=sleeps.append,
    )

    assert result.attempts == 2
    assert result.batch is not None and len(result.batch.records) == 5
    assert len(transport.calls) == 2
    assert sleeps == [0.1]


def test_http_429_retries_and_honors_retry_after(catalog, calendar) -> None:
    rate_limit = _response_from_fixture(
        "rate_limit_429.json", status=429, headers={"Retry-After": "0"}
    )
    sleeps: list[float] = []
    result = fetch_twelvedata_prices(
        "AAPL",
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        settings=SETTINGS,
        transport=StubTransport(rate_limit, _response_from_fixture("complete_aapl.json")),
        sleeper=sleeps.append,
    )

    assert result.attempts == 2
    assert result.batch is not None and len(result.batch.records) == 5
    assert sleeps == [0.0]


def test_provider_json_error_leaves_store_unchanged_and_a_later_run_can_retry(catalog, calendar) -> None:
    repository = InMemoryPriceRepository()
    failed = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_response_from_fixture("provider_error.json")),
    )

    assert failed.status == "failed"
    assert repository.rows == {}
    assert failed.import_outcome.counts == UpsertCounts()
    assert failed.import_outcome.batch.missing_prices == tuple(
        PriceKey("AAPL", session) for session in sorted(calendar.sessions)
    )
    assert failed.provider_failures[0][0] == "AAPL"
    assert failed.provider_failures[0][1].code == "400"
    assert "Invalid interval" in (failed.last_error or "")
    assert API_KEY not in (failed.last_error or "")

    retried = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(_response_from_fixture("complete_aapl.json")),
    )
    assert retried.status == "success"
    assert retried.import_outcome.counts == UpsertCounts(inserted=5, updated=0, unchanged=0)
    assert len(repository.rows) == 5


def test_multi_symbol_run_keeps_valid_symbol_and_reports_failed_symbol_pairs(catalog, calendar) -> None:
    repository = InMemoryPriceRepository()
    result = sync_twelvedata_prices(
        ["AAPL", "MSFT"],
        "2026-10-13",
        "2026-10-19",
        catalog=catalog,
        calendar=calendar,
        repository=repository,
        settings=SETTINGS,
        transport=StubTransport(
            _response_from_fixture("complete_aapl.json"),
            _response_from_fixture("provider_error.json"),
        ),
    )

    assert result.status == "partial"
    assert result.import_outcome.counts == UpsertCounts(inserted=5, updated=0, unchanged=0)
    assert len(repository.rows) == 5
    assert [symbol for symbol, _ in result.provider_failures] == ["MSFT"]
    assert result.import_outcome.batch.missing_prices == tuple(
        PriceKey("MSFT", session) for session in sorted(calendar.sessions)
    )
    assert "MSFT" in (result.last_error or "")


def test_api_key_is_loaded_only_from_server_environment(monkeypatch) -> None:
    monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
    with pytest.raises(TwelveDataConfigurationError, match="TWELVE_DATA_API_KEY"):
        TwelveDataSettings.from_environment()

    monkeypatch.setenv("TWELVE_DATA_API_KEY", API_KEY)
    settings = TwelveDataSettings.from_environment()
    assert settings.api_key == API_KEY
    assert API_KEY not in repr(settings)


def test_provider_error_message_cannot_echo_server_key(catalog, calendar) -> None:
    provider_error = {
        "code": 400,
        "message": f"Rejected credential: {API_KEY}",
        "status": "error",
    }
    with pytest.raises(TwelveDataRequestError) as caught:
        fetch_twelvedata_prices(
            "AAPL",
            "2026-10-13",
            "2026-10-19",
            catalog=catalog,
            calendar=calendar,
            settings=SETTINGS,
            transport=StubTransport(_json_response(provider_error)),
        )

    assert caught.value.code == "400"
    assert API_KEY not in str(caught.value)
