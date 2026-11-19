"""T11-2, kiểm thử đột biến sống (S04) trên PostgreSQL thật. Mỗi nhóm test nhắm một đột biến cụ thể:

- (a) đồng thời: bỏ pg_advisory_xact_lock, hoặc bỏ chỉ mục unique từng phần uq_price_sync_runs_one_running.
- (c) khóa API không được lọt vào bất kỳ đầu ra nào (phản hồi, nhật ký, audit_logs, price_sync_runs, last_error).
- (d) khóa API từ thân yêu cầu bị từ chối (422 unknown_field) và không bao giờ được dùng.
- (i) lỗi bất ngờ trong tác vụ nền: status failed, finished_at lấy từ đồng hồ và lớn hơn started_at, last_error chỉ là tên lớp.

Nhà cung cấp là transport mô phỏng, không gọi mạng. Khóa là giá trị giả đặt trong cấu hình của test.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, timedelta
from typing import Any

import pytest
from sqlalchemy import select

from app.api.v1.admin import provider_hooks
from app.db.models import AuditLog, PriceSyncRun
from app.services.price_sync import ProviderHooks
from tests.helpers import csrf_headers
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    COMPLETE_AAPL,
    ONE_WINDOW,
    POST_PATH,
    PROVIDER_ERROR,
    RUNS_PATH,
    TEST_API_KEY,
    TOO_MANY_DECIMALS_AAPL,
    SimulatedTwelveData,
    get_runs,
    run_rows,
    sync_env,
    use_provider,
    without_key,
)

pytestmark = pytest.mark.postgres

CONCURRENT_POSTS = 20
SECRET_LIKE_BODY_VALUE = "valor-khach-gui-khong-duoc-dung"


def _post(env: dict[str, Any], body: Any) -> Any:
    return env["client"].post(POST_PATH, json=body, headers=csrf_headers(env["csrf"]))


def _details(response: Any) -> list[tuple[str, str]]:
    return [(item["field"], item["code"]) for item in response.json()["error"]["details"]]


def _row_text(obj: Any) -> str:
    return json.dumps({c.name: str(getattr(obj, c.name)) for c in obj.__table__.columns}, ensure_ascii=False)


# ----------------------------------------------------------------- (a) đồng thời
class _GatedProvider:
    """Giữ tác vụ nền của lượt đầu tiên cho đến khi test mở cổng, để các yêu cầu khác đến khi lượt còn running."""

    def __init__(self, inner: SimulatedTwelveData) -> None:
        self.inner = inner
        self.gate = threading.Event()

    def __call__(self, url: str, *, headers: Any, timeout: float) -> Any:
        self.gate.wait(60)
        return self.inner(url, headers=headers, timeout=timeout)


def test_twenty_parallel_posts_give_one_202_nineteen_409_and_one_running_row(sync_env: dict[str, Any]) -> None:
    env = sync_env
    gated = _GatedProvider(SimulatedTwelveData({"AAPL": COMPLETE_AAPL}))
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(transport=gated, sleeper=lambda _s: None)

    barrier = threading.Barrier(CONCURRENT_POSTS)
    lock = threading.Lock()
    outcomes: list[tuple[int, str | None]] = []
    crashes: list[str] = []

    def fire() -> None:
        try:
            barrier.wait(30)
            response = _post(env, ONE_WINDOW)
            code = None if response.status_code == 202 else response.json()["error"]["code"]
            with lock:
                outcomes.append((response.status_code, code))
        except Exception as exc:  # ghi lại để test báo, không để luồng chết im lặng
            with lock:
                crashes.append(type(exc).__name__)

    threads = [threading.Thread(target=fire) for _ in range(CONCURRENT_POSTS)]
    for thread in threads:
        thread.start()

    # Lượt 202 giữ phản hồi cho đến khi cổng mở; 19 yêu cầu còn lại phải trả về trước.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        with lock:
            if len(outcomes) + len(crashes) >= CONCURRENT_POSTS - 1:
                break
        time.sleep(0.05)
    gated.gate.set()
    for thread in threads:
        thread.join(60)

    assert not any(thread.is_alive() for thread in threads), "có yêu cầu treo"
    assert crashes == [], f"luồng lỗi: {crashes}"
    statuses = sorted(status for status, _ in outcomes)
    assert 500 not in statuses, outcomes
    assert statuses.count(202) == 1, outcomes
    assert statuses.count(409) == CONCURRENT_POSTS - 1, outcomes
    assert {code for status, code in outcomes if status == 409} == {"sync_already_running"}

    env["db"].expire_all()
    rows = run_rows(env["db"])
    assert len(rows) == 1
    assert rows[0].status != "running"


# ----------------------------------------------------------------- (c) khóa API không lọt ra ngoài
def _seed_stuck(env: dict[str, Any]) -> None:
    env["db"].add(
        PriceSyncRun(
            id=uuid.uuid4(),
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=env["clock"]() - timedelta(hours=1),
            finished_at=None,
            requested_start=None,
            requested_end=None,
            symbols_requested=1,
            records_upserted=0,
            records_rejected=0,
            missing=[],
            last_error=None,
            triggered_by=None,
        )
    )
    env["db"].commit()


def _seed_conflict(env: dict[str, Any]) -> None:
    env["db"].add(
        PriceSyncRun(
            id=uuid.uuid4(),
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=env["clock"](),
            finished_at=None,
            requested_start=None,
            requested_end=None,
            symbols_requested=1,
            records_upserted=0,
            records_rejected=0,
            missing=[],
            last_error=None,
            triggered_by=None,
        )
    )
    env["db"].commit()


def _exploding_provider(env: dict[str, Any]) -> None:
    """Lỗi bất ngờ có thông điệp chứa khóa: nếu thông điệp được ghi ra thì khóa lọt vào last_error."""

    def boom(url: str, *, headers: Any, timeout: float) -> Any:
        env["clock"].advance(seconds=5)
        raise RuntimeError(f"nổ trong nhà cung cấp, khóa {TEST_API_KEY}")

    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(transport=boom, sleeper=lambda _s: None)


SCENARIOS: dict[str, Callable[[dict[str, Any]], None]] = {
    "thanh_cong": lambda env: use_provider(env, {"AAPL": COMPLETE_AAPL}),
    "mot_ma_loi": lambda env: use_provider(env, {"AAPL": COMPLETE_AAPL, "SPY": PROVIDER_ERROR}),
    "moi_ma_loi": lambda env: use_provider(env, {"AAPL": PROVIDER_ERROR}),
    "gia_sai": lambda env: use_provider(env, {"AAPL": TOO_MANY_DECIMALS_AAPL}),
    "loi_bat_ngo": _exploding_provider,
    "treo": lambda env: (_seed_stuck(env), use_provider(env, {"AAPL": COMPLETE_AAPL})),
    "thieu_khoa": lambda env: without_key(env),
    "dang_chay": lambda env: (_seed_conflict(env), use_provider(env, {"AAPL": COMPLETE_AAPL})),
}


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_api_key_is_absent_from_every_output_of_every_outcome(
    sync_env: dict[str, Any], caplog: Any, scenario: str
) -> None:
    caplog.set_level(logging.DEBUG)
    env = sync_env
    SCENARIOS[scenario](env)
    body = {"symbols": ["AAPL", "SPY"], "start": "2026-10-13", "end": "2026-10-19"} if scenario == "mot_ma_loi" else ONE_WINDOW
    response = _post(env, body)
    texts = [response.text, get_runs(env).text, caplog.text]
    env["db"].expire_all()
    texts.extend(_row_text(row) for row in env["db"].scalars(select(PriceSyncRun)).all())
    texts.extend(_row_text(log) for log in env["db"].scalars(select(AuditLog)).all())
    for text_value in texts:
        assert TEST_API_KEY not in text_value, scenario


# ----------------------------------------------------------------- (d) khóa từ thân yêu cầu
@pytest.mark.parametrize("field", ["api_key", "apikey", "TWELVE_DATA_API_KEY", "Authorization"])
def test_api_key_field_in_body_is_refused_and_never_used(sync_env: dict[str, Any], field: str) -> None:
    env = sync_env
    provider = use_provider(env, {"AAPL": COMPLETE_AAPL})
    response = _post(env, {**ONE_WINDOW, field: SECRET_LIKE_BODY_VALUE})
    assert response.status_code == 422, response.text
    assert _details(response) == [(field, "unknown_field")]
    assert SECRET_LIKE_BODY_VALUE not in response.text
    assert provider.queries == [], "nhà cung cấp không được gọi khi thân có trường lạ"
    env["db"].expire_all()
    assert run_rows(env["db"]) == []


# ----------------------------------------------------------------- (i) finished_at khi lỗi nền
def test_unexpected_background_error_marks_failed_with_clock_finished_at_and_class_name_only(
    sync_env: dict[str, Any],
) -> None:
    env = sync_env

    def boom(url: str, *, headers: Any, timeout: float) -> Any:
        env["clock"].advance(seconds=5)
        raise RuntimeError("chi tiết nội bộ không được ghi vào last_error")

    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(transport=boom, sleeper=lambda _s: None)
    response = _post(env, ONE_WINDOW)
    assert response.status_code == 202, response.text

    env["db"].expire_all()
    (row,) = run_rows(env["db"])
    assert row.status == "failed"
    assert row.finished_at is not None
    started = row.started_at if row.started_at.tzinfo else row.started_at.replace(tzinfo=UTC)
    finished = row.finished_at if row.finished_at.tzinfo else row.finished_at.replace(tzinfo=UTC)
    assert finished > started
    assert row.last_error == "Lỗi khi nạp giá: RuntimeError"
    assert "chi tiết nội bộ" not in row.last_error


def test_failed_background_run_is_visible_in_history_with_finished_at(sync_env: dict[str, Any]) -> None:
    env = sync_env
    _exploding_provider(env)
    assert _post(env, ONE_WINDOW).status_code == 202
    item = get_runs(env).json()["items"][0]
    assert item["status"] == "failed"
    assert item["finished_at"] is not None
    assert item["last_error"] == "Lỗi khi nạp giá: RuntimeError"
