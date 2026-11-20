"""Trần kích thước phản hồi nhà cung cấp giá (T17-IMP-2, mục 2).

- Transport mặc định chỉ đọc tối đa trần + 1 byte; vượt trần thì lỗi ``response_too_large``, không thử lại.
- Transport tiêm vào cũng bị kiểm độ dài thân trong ``_request_series``.
- Lượt đồng bộ vượt trần ghi failed, 0 dòng giá, ``last_error`` không chứa thân phản hồi.
- Đúng 2 MiB vẫn thành công; phản hồi một năm (khoảng 250 dòng) vẫn thành công.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Mapping

import pytest

from app.market_data import twelvedata
from app.market_data.calendar import XNYSCalendar, load_demo_calendar
from app.market_data.catalog import load_demo_catalog
from app.market_data.twelvedata import (
    MAX_RESPONSE_BYTES,
    HttpResponse,
    TwelveDataRequestError,
    TwelveDataSettings,
    _urllib_transport,
    fetch_twelvedata_prices,
    sync_twelvedata_prices,
)
from app.market_data.types import PriceKey, PriceRecord, UpsertCounts

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "twelvedata"
SETTINGS = TwelveDataSettings(api_key="test-server-side-key", retry_delay_seconds=0.0)
MAX = MAX_RESPONSE_BYTES
MARKER = b"THAN-PHAN-HOI-KHONG-DUOC-LO"


class InMemoryPriceRepository:
    def __init__(self) -> None:
        self.rows: dict[PriceKey, PriceRecord] = {}

    def upsert_by_symbol_and_session_date(self, records: Any) -> UpsertCounts:
        inserted = 0
        for record in records:
            if record.key not in self.rows:
                inserted += 1
            self.rows[record.key] = record
        return UpsertCounts(inserted=inserted)


class FixedTransport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response
        self.calls = 0

    def __call__(self, url: str, *, headers: Mapping[str, str], timeout: float) -> HttpResponse:
        self.calls += 1
        return self.response


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.status = 200
        self.headers = {"Content-Type": "application/json"}
        self.read_sizes: list[int] = []

    def read(self, size: int = -1) -> bytes:
        self.read_sizes.append(size)
        return self.body if size < 0 else self.body[:size]

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


class _FakeOpener:
    def __init__(self, response: _FakeResponse) -> None:
        self.response = response

    def open(self, request: object, timeout: float | None = None) -> _FakeResponse:
        return self.response


def test_default_transport_reads_at_most_limit_plus_one_byte(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeResponse(MARKER + b"9" * (MAX + 20))
    monkeypatch.setattr(twelvedata, "build_opener", lambda handler: _FakeOpener(fake))

    with pytest.raises(TwelveDataRequestError) as error:
        _urllib_transport("https://example.test/time_series", headers={}, timeout=1.0)

    assert error.value.code == "response_too_large"
    assert error.value.retryable is False
    assert fake.read_sizes == [MAX + 1]
    assert MARKER.decode() not in error.value.message


def test_default_transport_accepts_exactly_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    body = b"9" * MAX
    fake = _FakeResponse(body)
    monkeypatch.setattr(twelvedata, "build_opener", lambda handler: _FakeOpener(fake))

    response = _urllib_transport("https://example.test/time_series", headers={}, timeout=1.0)
    assert response.status_code == 200
    assert len(response.body) == MAX
    assert fake.read_sizes == [MAX + 1]


def test_injected_transport_over_limit_fails_once_without_body() -> None:
    transport = FixedTransport(HttpResponse(status_code=200, body=MARKER + b"9" * MAX))
    with pytest.raises(TwelveDataRequestError) as error:
        fetch_twelvedata_prices(
            "AAPL",
            "2026-10-13",
            "2026-10-19",
            catalog=load_demo_catalog(),
            calendar=load_demo_calendar(),
            settings=SETTINGS,
            transport=transport,
        )
    assert error.value.code == "response_too_large"
    assert error.value.retryable is False
    assert transport.calls == 1  # không thử lại
    assert MARKER.decode() not in error.value.message


def test_sync_over_limit_marks_failed_and_writes_no_rows() -> None:
    repository = InMemoryPriceRepository()
    transport = FixedTransport(HttpResponse(status_code=200, body=MARKER + b"9" * MAX))
    outcome = sync_twelvedata_prices(
        ["AAPL"],
        "2026-10-13",
        "2026-10-19",
        catalog=load_demo_catalog(),
        calendar=load_demo_calendar(),
        repository=repository,
        settings=SETTINGS,
        transport=transport,
    )
    assert outcome.status == "failed"
    assert outcome.import_outcome.counts.records_upserted == 0
    assert repository.rows == {}
    assert outcome.last_error is not None
    assert MARKER.decode() not in outcome.last_error
    assert outcome.provider_failures[0][1].code == "response_too_large"
    assert transport.calls == 1


def test_valid_response_of_exactly_two_mib_succeeds() -> None:
    payload = json.loads((FIXTURE_DIR / "complete_aapl.json").read_text(encoding="utf-8"))
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    assert len(raw) < MAX
    body = raw + b" " * (MAX - len(raw))
    assert len(body) == MAX

    circuit = fetch_twelvedata_prices(
        "AAPL",
        "2026-10-13",
        "2026-10-19",
        catalog=load_demo_catalog(),
        calendar=load_demo_calendar(),
        settings=SETTINGS,
        transport=FixedTransport(HttpResponse(status_code=200, body=body)),
    )
    assert circuit.batch is not None
    assert circuit.batch.errors == ()
    assert len(circuit.batch.records) == 5


def test_one_year_response_with_about_250_rows_succeeds() -> None:
    start = date(2025, 10, 1)
    sessions: list[date] = []
    cursor = start
    while len(sessions) < 250:
        if cursor.weekday() < 5:
            sessions.append(cursor)
        cursor += timedelta(days=1)
    calendar = XNYSCalendar(
        coverage_start=start, coverage_end=sessions[-1], sessions=frozenset(sessions)
    )
    values = [
        {"datetime": session.isoformat(), "close": "100.00"} for session in sessions
    ]
    body = json.dumps(
        {"status": "ok", "meta": {"symbol": "AAPL"}, "values": values}, separators=(",", ":")
    ).encode("utf-8")

    result = fetch_twelvedata_prices(
        "AAPL",
        start.isoformat(),
        sessions[-1].isoformat(),
        catalog=load_demo_catalog(),
        calendar=calendar,
        settings=SETTINGS,
        transport=FixedTransport(HttpResponse(status_code=200, body=body)),
    )
    assert result.batch is not None
    assert result.batch.errors == ()
    assert len(result.batch.records) == 250
    assert len(body) < MAX
