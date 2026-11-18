"""T11-2 trên PostgreSQL, bộ kiểm lại sau bàn giao (TV1 retest): đồng bộ giá với phản hồi mô phỏng.

Bốn điều:
1. finished_at lớn hơn started_at ở mọi kết quả: thành công, partial, failed và lỗi bất ngờ (đồng hồ được tiến 5 phút
   trong lúc chờ nhà cung cấp).
2. Nhập lại cùng khoảng và cùng phản hồi (complete_aapl.json, numeric_24_8_aapl.json của TV3) không tạo dòng giá trùng:
   số dòng price_history không đổi, lượt thứ hai records_upserted = 0, price_sync_runs có hai dòng.
3. Số nguyên quá dài trong JSON (ca QA-TDX-01) trả lượt failed có last_error, không 500, không ghi giá.
4. api_key và các trường lạ khác trong thân (apikey, TWELVE_DATA_API_KEY, Authorization) bị 422 unknown_field ở đúng
   trường, không gọi nhà cung cấp, không tạo lượt.

Ba điều đầu chạy trên mã đã gộp với adapter TV3. Lượt treo không ghi đè giá và finished_at không lùi được kiểm trong
tests/test_price_sync_race_pg.py (test_stale_run_cannot_write_prices_or_overwrite_its_failure), không lặp lại ở đây.
Nhà cung cấp là phản hồi mô phỏng (không gọi mạng). Khóa là giá trị giả.
"""

from __future__ import annotations

import sys
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import func, select

from app.api.v1.admin import provider_hooks
from app.db.models import PriceHistory
from app.market_data.twelvedata import HttpResponse
from app.services.price_sync import ProviderHooks
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    COMPLETE_AAPL,
    ONE_WINDOW,
    PROVIDER_ERROR,
    TOO_MANY_DECIMALS_AAPL,
    _fixture,
    get_runs,
    post_sync,
    run_rows,
    stored_closes,
    sync_env,
    use_provider,
)

pytestmark = pytest.mark.postgres

FIVE_MINUTES = timedelta(minutes=5)
ONE_DAY = {"symbols": ["AAPL"], "start": "2026-10-13", "end": "2026-10-13"}
BODY_KEY = "body-key-only-not-a-real-credential"
META = {"symbol": "AAPL", "interval": "1day", "exchange_timezone": "America/New_York", "exchange": "NASDAQ"}


def _use_transport(env: dict[str, Any], transport: Any) -> None:
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=transport, sleeper=lambda _seconds: None
    )


def _price_history_count(db: Any) -> int:
    db.expire_all()
    return int(db.scalar(select(func.count()).select_from(PriceHistory)))


def _last_run(db: Any) -> Any:
    db.expire_all()
    return run_rows(db)[-1]


# ----------------------------------------------------------------- 1. finished_at sau started_at
@pytest.mark.parametrize(
    ("outcome", "expected_status"),
    [("success", "success"), ("partial", "partial"), ("failed", "failed"), ("unexpected", "failed")],
)
def test_finished_at_is_after_started_at_for_every_outcome(
    sync_env: dict[str, Any], outcome: str, expected_status: str
) -> None:
    env = sync_env
    clock = env["clock"]
    bodies = {"success": COMPLETE_AAPL, "partial": TOO_MANY_DECIMALS_AAPL, "failed": PROVIDER_ERROR}

    def transport(url: str, *, headers: Any, timeout: float) -> HttpResponse:
        clock.advance(minutes=5)  # nhà cung cấp mất 5 phút; đồng hồ giả tiến theo
        if outcome == "unexpected":
            raise RuntimeError("lỗi giả lập từ nhà cung cấp")
        return HttpResponse(200, bodies[outcome], {})

    _use_transport(env, transport)
    assert post_sync(env, ONE_WINDOW).status_code == 202

    row = _last_run(env["db"])
    assert row.status == expected_status
    assert row.finished_at is not None
    assert row.finished_at > row.started_at
    assert row.finished_at - row.started_at == FIVE_MINUTES


# ----------------------------------------------------------------- 2. nhập lại không tạo dòng trùng
@pytest.mark.parametrize(
    ("fixture_name", "expected_status"),
    [("complete_aapl.json", "success"), ("numeric_24_8_aapl.json", "partial")],
)
def test_repeat_import_adds_no_price_rows_and_second_run_upserts_nothing(
    sync_env: dict[str, Any], fixture_name: str, expected_status: str
) -> None:
    env = sync_env
    db = env["db"]
    use_provider(env, {"AAPL": _fixture(fixture_name)})

    assert post_sync(env, ONE_WINDOW).status_code == 202
    first = _last_run(db)
    rows_after_first = _price_history_count(db)
    closes_after_first = stored_closes(db, "AAPL")

    assert post_sync(env, ONE_WINDOW).status_code == 202
    runs = run_rows(db)
    second = runs[-1]

    assert len(runs) == 2
    assert first.status == expected_status
    assert second.status == expected_status
    assert second.records_upserted == 0
    assert _price_history_count(db) == rows_after_first
    assert stored_closes(db, "AAPL") == closes_after_first
    assert get_runs(env).status_code == 200


# ----------------------------------------------------------------- 3. số nguyên quá dài (QA-TDX-01)
def test_oversized_json_integer_gives_a_failed_run_with_last_error_and_no_500(sync_env: dict[str, Any]) -> None:
    env = sync_env
    db = env["db"]
    digit_limit = sys.get_int_max_str_digits()
    oversized = b"9" * (digit_limit + 1)
    body = (
        b'{"meta": {"symbol": "AAPL", "interval": "1day", "exchange_timezone": "America/New_York", "exchange": "NASDAQ"},'
        b' "values": [{"datetime": "2026-10-13", "close": ' + oversized + b"}]}"
    )
    use_provider(env, {"AAPL": body})

    response = post_sync(env, ONE_WINDOW)
    assert response.status_code == 202, response.text

    run = get_runs(env).json()["items"][0]
    assert run["status"] == "failed"
    assert run["records_upserted"] == 0
    assert isinstance(run["last_error"], str) and run["last_error"].strip()
    assert "Traceback" not in run["last_error"]
    assert stored_closes(db, "AAPL") == {}
    assert sys.get_int_max_str_digits() == digit_limit


# ----------------------------------------------------------------- 4. api_key và trường lạ trong thân
@pytest.mark.parametrize("field", ["api_key", "apikey", "TWELVE_DATA_API_KEY", "Authorization"])
def test_secret_and_unknown_body_fields_are_422_unknown_field(sync_env: dict[str, Any], field: str) -> None:
    env = sync_env
    db = env["db"]
    calls: list[str] = []

    def recorder(url: str, *, headers: Any, timeout: float) -> HttpResponse:
        calls.append(url)
        return HttpResponse(200, COMPLETE_AAPL, {})

    _use_transport(env, recorder)
    rows_before = len(run_rows(db))

    response = post_sync(env, {**ONE_DAY, field: BODY_KEY})

    assert response.status_code == 422, response.text
    details = response.json()["error"]["details"]
    assert [(item["field"], item["code"]) for item in details] == [(field, "unknown_field")]
    assert BODY_KEY not in response.text
    assert calls == []
    assert len(run_rows(db)) == rows_before
