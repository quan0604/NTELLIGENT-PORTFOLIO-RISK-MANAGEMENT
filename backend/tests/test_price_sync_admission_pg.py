"""T11-2 trên PostgreSQL: điều kiện nhận yêu cầu POST /admin/price-sync.

Ba kiểm tra:
1. Tuần tự hóa lúc tạo lượt: khi yêu cầu đầu còn giữ khóa tư vấn, yêu cầu thứ hai chờ ở khóa và chưa kiểm tra lượt
   đang chạy. Sau khi yêu cầu đầu commit: một 202, một 409 sync_already_running, và đúng một lượt running.
2. Nguồn khóa nhà cung cấp: chỉ lấy từ cấu hình máy chủ. Khóa đặt trong thân yêu cầu không được dùng.
3. Ví dụ 422 not_xnys_session trong openapi.yaml khớp phản hồi thật.

Nhà cung cấp là bản mô phỏng (không gọi mạng). Khóa là giá trị giả.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import event, text

from app.api.v1.admin import provider_hooks
from app.market_data.twelvedata import HttpResponse
from app.services import price_sync as price_sync_service
from app.services.price_sync import ProviderHooks
from tests.contract import assert_matches_contract, operation
from tests.test_price_sync_contract_pg import _post
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    ADMIN_POST,
    ONE_WINDOW,
    TEST_API_KEY,
    _payload,
    run_rows,
    sync_env,
    without_key,
)

pytestmark = pytest.mark.postgres

CONFIG_KEY = TEST_API_KEY  # khóa giả đặt trong cấu hình máy chủ của test
BODY_KEY = "body-key-only-not-a-real-credential"  # khóa giả chỉ đặt trong thân yêu cầu
ONE_DAY = {"symbols": ["AAPL"], "start": "2026-10-13", "end": "2026-10-13"}
NOT_SESSION = {"symbols": ["AAPL"], "start": "2026-11-14", "end": "2026-11-15"}  # thứ Bảy, Chủ nhật
WAIT_SECONDS = 10


class CheckGate:
    """Điểm đồng bộ trên câu kiểm tra lượt đang chạy (`WHERE price_sync_runs.status`) của yêu cầu đầu.

    Câu khớp đầu tiên bị tạm dừng: đó là yêu cầu đầu, đang ở bước kiểm tra. Mọi câu khớp khác đến trong lúc tạm dừng
    được ghi lại: đó là yêu cầu thứ hai đã tới bước kiểm tra khi yêu cầu đầu vẫn chưa commit.
    """

    MARKER = "WHERE price_sync_runs.status"

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._first_seen = False
        self.paused = threading.Event()
        self.release = threading.Event()
        self.checks_while_paused: list[str] = []

    def before_cursor_execute(
        self, conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: bool
    ) -> None:
        if self.MARKER not in statement:
            return
        with self._guard:
            if not self._first_seen:
                self._first_seen = True
                pause_here = True
            else:
                pause_here = False
                if not self.release.is_set():
                    self.checks_while_paused.append(statement)
        if pause_here:
            self.paused.set()
            self.release.wait(30)


class _KeyRecorder:
    """Transport giả: ghi header Authorization và URL của mỗi lần gọi, rồi trả phản hồi cố định."""

    def __init__(self, body: bytes) -> None:
        self.body = body
        self.calls: list[tuple[str, str]] = []

    def __call__(self, url: str, *, headers: Any, timeout: float) -> HttpResponse:
        self.calls.append((str(headers.get("Authorization", "")), url))
        return HttpResponse(200, self.body, {})

    def every_call_uses(self, key: str) -> bool:
        return bool(self.calls) and all(auth == f"apikey {key}" for auth, _ in self.calls)

    def any_call_carries(self, key: str) -> bool:
        return any(key in auth or key in url for auth, url in self.calls)


def _wait_until(predicate: Callable[[], bool], timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


# Hai hàm đọc dùng kết nối mới mỗi lần: pg_stat_activity giữ ảnh chụp thống kê trong một giao dịch (stats_fetch_consistency),
# nên đọc trên session đang mở giao dịch sẽ thấy trạng thái cũ.
def _advisory_locks_held(engine: Any) -> int:
    with engine.connect() as conn:
        return int(
            conn.scalar(
                text(
                    "SELECT count(*) FROM pg_locks "
                    "WHERE locktype = 'advisory' AND granted AND objid::bigint = :key"
                ),
                {"key": price_sync_service.PRICE_SYNC_LOCK_KEY},
            )
        )


def _requests_waiting_on_advisory_lock(engine: Any) -> int:
    with engine.connect() as conn:
        return int(
            conn.scalar(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock' AND wait_event = 'advisory'"
                )
            )
        )


# ----------------------------------------------------------------- 1. tuần tự hóa lúc tạo lượt
def test_second_creation_waits_on_the_advisory_lock_before_checking_running_runs(
    sync_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    env = sync_env
    db = env["db"]
    engine = db.get_bind()
    # Lượt đầu không gọi nhà cung cấp, nên lượt running còn nguyên khi đọc kết quả.
    monkeypatch.setattr(price_sync_service, "run_in_background", lambda *args, **kwargs: None)

    gate = CheckGate()
    results: dict[str, Any] = {}
    first = threading.Thread(target=lambda: results.__setitem__("first", _post(env, ONE_WINDOW)))
    second = threading.Thread(target=lambda: results.__setitem__("second", _post(env, ONE_WINDOW)))
    event.listen(engine, "before_cursor_execute", gate.before_cursor_execute)
    try:
        first.start()
        assert gate.paused.wait(20), "yêu cầu đầu chưa tới bước kiểm tra lượt đang chạy"
        assert _advisory_locks_held(engine) >= 1, "yêu cầu đầu không giữ khóa tư vấn khi tới bước kiểm tra"

        second.start()
        waiting = _wait_until(lambda: _requests_waiting_on_advisory_lock(engine) >= 1, WAIT_SECONDS)
        assert gate.checks_while_paused == [], "yêu cầu thứ hai đã kiểm tra lượt đang chạy khi khóa còn được giữ"
        assert waiting, "yêu cầu thứ hai không chờ ở khóa tư vấn"
    finally:
        gate.release.set()
        if first.ident is not None:
            first.join(30)
        if second.ident is not None:
            second.join(30)
        event.remove(engine, "before_cursor_execute", gate.before_cursor_execute)
    assert not first.is_alive() and not second.is_alive()

    first_response = results["first"]
    second_response = results["second"]
    assert first_response.status_code == 202, first_response.text
    assert second_response.status_code == 409, second_response.text
    assert second_response.json()["error"]["code"] == "sync_already_running"
    assert_matches_contract(ADMIN_POST, 202, first_response)
    assert_matches_contract(ADMIN_POST, 409, second_response)

    db.expire_all()
    rows = run_rows(db)
    assert len(rows) == 1
    assert rows[0].status == "running"
    assert str(rows[0].id) == first_response.json()["id"]


# ----------------------------------------------------------------- 2. nguồn khóa nhà cung cấp
def test_provider_key_comes_from_server_config_and_a_body_key_is_refused(sync_env: dict[str, Any]) -> None:
    env = sync_env
    recorder = _KeyRecorder(_payload("AAPL", [("2026-10-13", "102.50")]))
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=recorder, sleeper=lambda _seconds: None
    )

    # Khóa trong thân bị từ chối (S10: additionalProperties false): 422 unknown_field ở đúng trường api_key.
    # Không gọi nhà cung cấp, không tạo lượt.
    rows_before = len(run_rows(env["db"]))
    refused_body = _post(env, {**ONE_DAY, "api_key": BODY_KEY})
    assert refused_body.status_code == 422, refused_body.text
    detail = refused_body.json()["error"]["details"]
    assert [(item["field"], item["code"]) for item in detail] == [("api_key", "unknown_field")]
    assert BODY_KEY not in refused_body.text
    assert recorder.calls == []
    assert len(run_rows(env["db"])) == rows_before

    # Yêu cầu hợp lệ (không có khóa trong thân): 202, và mọi lần gọi nhà cung cấp dùng khóa cấu hình.
    accepted = _post(env, ONE_DAY)
    assert accepted.status_code == 202
    assert_matches_contract(ADMIN_POST, 202, accepted)
    assert recorder.every_call_uses(CONFIG_KEY) is True
    assert recorder.any_call_carries(BODY_KEY) is False

    # Không có khóa trong cấu hình: 503, không gọi nhà cung cấp, không tạo lượt mới.
    rows_before = len(run_rows(env["db"]))
    calls_before = len(recorder.calls)
    without_key(env)
    refused = _post(env, ONE_DAY)
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "price_provider_not_configured"
    assert_matches_contract(ADMIN_POST, 503, refused)
    assert len(recorder.calls) == calls_before
    assert len(run_rows(env["db"])) == rows_before


# ----------------------------------------------------------------- 3. ví dụ 422 not_xnys_session
def test_contract_422_example_for_non_session_dates_matches_runtime(sync_env: dict[str, Any]) -> None:
    _, _, op = operation(ADMIN_POST)
    assert "not_xnys_session" in op["description"]
    example = op["responses"]["422"]["content"]["application/json"]["example"]["error"]

    response = _post(sync_env, NOT_SESSION)
    assert response.status_code == 422, response.text
    assert_matches_contract(ADMIN_POST, 422, response)
    error = response.json()["error"]
    assert error["code"] == example["code"]
    assert error["message"] == example["message"]
    assert error["details"] == example["details"]
    assert {item["field"] for item in example["details"]} == {"start", "end"}
