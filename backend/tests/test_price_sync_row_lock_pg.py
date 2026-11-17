"""T11-2 trên PostgreSQL: khóa hàng FOR UPDATE của lượt đồng bộ (đột biến g2).

Hai kết nối thật. Lượt A đã qua kiểm tra `status = 'running'` và đang giữ khóa hàng của dòng lượt, thì bị giữ ngay trước
lần ghi giá. Lượt B cố đánh dấu A là failed do treo (đúng câu lệnh của bước khởi tạo lượt mới).

Kỳ vọng với mã thật: B phải chờ khóa hàng của A. Khi A commit (success, có giá), B đọc lại điều kiện `status = 'running'`,
không khớp dòng nào, và không ghi gì. Không có trạng thái nào bị ghi đè.

Với đột biến g2 (bỏ `.with_for_update()`): A chỉ đọc, không khóa. B đánh dấu failed ngay và commit. A vẫn ghi giá, rồi
ghi đè trạng thái thành success. Test phải đỏ ở đây.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from app.db.models import PriceSyncRun
from app.market_data.sql_repository import SqlPriceHistoryRepository
from app.market_data.twelvedata import HttpResponse
from app.services.price_sync import STALE_ERROR
from tests.test_price_sync_contract_pg import _post
from tests.test_price_sync_pg import _payload, sync_env, use_provider  # noqa: F401 - fixture dùng lại
from tests.test_price_sync_race_pg import ONE_DAY, _aapl_close, _run_started_at, _use_transport

pytestmark = pytest.mark.postgres


class PausedWrite:
    """Giữ lần ghi giá đầu tiên (của lượt A, lượt duy nhất ghi giá trong test) sau khi A đã qua kiểm tra trạng thái và khóa.

    Không so sánh luồng: TestClient chạy tác vụ nền ở luồng riêng của nó, không phải luồng gọi `post`.
    `hook` là hàm thay thế phương thức của repository (nhận self và records).
    """

    def __init__(self, real: Callable[..., Any]) -> None:
        self.real = real
        self.entered = threading.Event()
        self.gate = threading.Event()
        self._paused = False

    def hook(self, repo: Any, records: Any) -> Any:
        if not self._paused:
            self._paused = True
            self.entered.set()
            self.gate.wait(30)
        return self.real(repo, records)


def test_stale_mark_waits_for_the_row_lock_and_cannot_revert_a_finished_run(
    sync_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    env = sync_env
    clock = env["clock"]
    start = clock.now
    _use_transport(env, lambda url, *, headers, timeout: HttpResponse(200, _payload("AAPL", [("2026-10-13", "102.50")]), {}))

    pause = PausedWrite(SqlPriceHistoryRepository.upsert_by_symbol_and_session_date)
    def patched_upsert(repo: Any, records: Any) -> Any:  # hàm thường, để lớp gắn self đúng cách
        return pause.hook(repo, records)

    monkeypatch.setattr(SqlPriceHistoryRepository, "upsert_by_symbol_and_session_date", patched_upsert)

    results: dict[str, Any] = {}
    thread_a = threading.Thread(target=lambda: results.__setitem__("a", _post(env, ONE_DAY)), name="lượt-A")
    thread_a.start()

    sessions = sessionmaker(bind=env["db"].get_bind(), expire_on_commit=False)
    b_result: dict[str, Any] = {}
    thread_b: threading.Thread | None = None
    b_blocked = False
    try:
        assert pause.entered.wait(20), "lượt A chưa tới bước ghi giá"
        a_id = _run_started_at(env, start).id
        clock.advance(minutes=31)
        stale_at = clock.now

        def mark_stale() -> None:
            # Đúng câu lệnh đánh dấu treo của bước khởi tạo lượt mới (price_sync.start_run).
            session = sessions()
            try:
                result = session.execute(
                    update(PriceSyncRun)
                    .where(PriceSyncRun.id == a_id, PriceSyncRun.status == "running")
                    .values(status="failed", finished_at=stale_at, last_error=STALE_ERROR)
                    .execution_options(synchronize_session=False)
                )
                session.commit()
                b_result["rowcount"] = result.rowcount
            except Exception as exc:  # pragma: no cover - chỉ để báo lỗi rõ ràng
                b_result["error"] = type(exc).__name__
                session.rollback()
            finally:
                session.close()

        thread_b = threading.Thread(target=mark_stale, name="lượt-B")
        thread_b.start()
        thread_b.join(1.0)
        b_blocked = thread_b.is_alive()
    finally:
        pause.gate.set()  # luôn thả A, kể cả khi khẳng định ở trên thất bại
        thread_a.join(30)
        if thread_b is not None:
            thread_b.join(30)

    assert not thread_a.is_alive(), "lượt A không kết thúc sau khi được thả"
    assert thread_b is not None and not thread_b.is_alive(), "lượt B không kết thúc"
    assert results["a"].status_code == 202
    assert "error" not in b_result, b_result

    # Khẳng định chính: B phải chờ khóa hàng của A. Nếu B chạy xong ngay, A đã đọc "running" mà không khóa,
    # nên B có thể đánh dấu failed trong lúc A vẫn ghi giá.
    assert b_blocked, "B phải chờ khóa hàng của lượt A; B đã đánh dấu failed trong lúc A đang giữ trạng thái đã kiểm tra"

    # Hệ quả với mã thật: A đã commit (success, có giá); B đọc lại điều kiện và không khớp dòng nào.
    assert b_result["rowcount"] == 0
    a_after = _run_started_at(env, start)
    assert a_after.status == "success"
    assert a_after.last_error is None
    assert _aapl_close(env, "2026-10-13") == Decimal("102.50")
