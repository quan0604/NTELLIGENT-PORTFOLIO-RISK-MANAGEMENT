"""T11-2 trên PostgreSQL: giao dịch ghi không được mở trong lúc chờ nhà cung cấp (lượt nhiều nhóm).

Tình huống: lượt A có hai nhóm khoảng mặc định khác nhau (SPY từ một năm trước, AAPL từ phiên sau 13/10).
A nhận xong nhóm đầu (SPY) và bị giữ ở nhóm thứ hai (AAPL). B đánh dấu A failed sau 31 phút và ghi AAPL 1102.50.
Khi A được thả, kết quả nhận muộn không được ghi: giá vẫn là của B, dữ liệu nhóm đầu của A không được ghi,
và A giữ failed, last_error, finished_at lúc bị đánh dấu.

Nhà cung cấp là bản mô phỏng (không gọi mạng). Khóa là giá trị giả.
"""

from __future__ import annotations

import threading
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import select

from app.api.v1.admin import provider_hooks
from app.db.models import Asset, AuditLog, PriceHistory, PriceSyncRun
from app.market_data.twelvedata import HttpResponse
from app.services.price_sync import STALE_ERROR, ProviderHooks
from tests.test_price_sync_contract_pg import _post
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    _payload,
    get_runs,
    stored_closes,
    sync_env,
)

pytestmark = pytest.mark.postgres

POST_BODY_B = {"symbols": ["AAPL"], "start": "2026-10-14", "end": "2026-10-14"}


class ScriptedProvider:
    """Trả phản hồi theo thứ tự gọi và ghi lại truy vấn. Lần gọi `hold_index` bị giữ đến khi `gate` được set.

    Khi `fail_held` là True, lần gọi bị giữ ném RuntimeError sau khi được thả (đường lỗi, không phải phản hồi HTTP).
    """

    def __init__(self, bodies: list[bytes], *, hold_index: int, fail_held: bool) -> None:
        self.bodies = list(bodies)
        self.hold_index = hold_index
        self.fail_held = fail_held
        self.entered = threading.Event()
        self.gate = threading.Event()
        self._lock = threading.Lock()
        self.queries: list[dict[str, str]] = []

    def __call__(self, url: str, *, headers: Any, timeout: float) -> HttpResponse:
        query = {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}
        with self._lock:
            index = len(self.queries)
            self.queries.append(query)
        if index == self.hold_index:
            self.entered.set()
            self.gate.wait(30)
            if self.fail_held:
                raise RuntimeError("lỗi giả lập sau khi thả")
        return HttpResponse(200, self.bodies[index], {})


def _run_started_at(db: Any, when: Any) -> PriceSyncRun:
    db.expire_all()
    return db.scalars(select(PriceSyncRun).where(PriceSyncRun.started_at == when)).one()


def _run_finished_audit(db: Any, run_id: Any) -> list[AuditLog]:
    return list(
        db.scalars(
            select(AuditLog).where(AuditLog.action == "price_sync.finished", AuditLog.entity_id == str(run_id))
        ).all()
    )


@pytest.mark.parametrize("fail_held", [False, True], ids=["ok", "runtime_error"])
def test_held_second_group_does_not_block_stale_takeover_and_late_results_are_discarded(
    sync_env: dict[str, Any], fail_held: bool
) -> None:
    env = sync_env
    db = env["db"]
    clock = env["clock"]

    # AAPL có giá đến 13/10 nên khoảng mặc định bắt đầu 14/10. SPY chưa có giá nên bắt đầu từ một năm trước.
    aapl = db.scalar(select(Asset).where(Asset.symbol == "AAPL"))
    db.add(
        PriceHistory(
            asset_id=aapl.id,
            session_date=date(2026, 10, 13),
            close=Decimal("101.20"),
            source="csv",
            is_simulated=False,
        )
    )
    db.commit()

    provider = ScriptedProvider(
        [
            _payload("SPY", [("2026-10-14", "500.00")]),  # A, nhóm 1: đã nhận xong, không được ghi
            _payload("AAPL", [("2026-10-14", "102.50")]),  # A, nhóm 2: bị giữ, đến muộn
            _payload("AAPL", [("2026-10-14", "1102.50")]),  # B
        ],
        hold_index=1,
        fail_held=fail_held,
    )
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=provider, sleeper=lambda _seconds: None
    )

    started_a = clock.now
    results: dict[str, Any] = {}
    thread_a = threading.Thread(
        target=lambda: results.__setitem__("a", _post(env, {"symbols": ["SPY", "AAPL"]}))
    )
    thread_a.start()
    try:
        assert provider.entered.wait(20), "lượt A chưa tới nhóm thứ hai"
        # Hai nhóm có khoảng mặc định khác nhau: SPY từ một năm trước, AAPL từ 14/10. Đã gọi nhóm 1 xong.
        assert [q["symbol"] for q in provider.queries] == ["SPY", "AAPL"]
        assert provider.queries[0]["start_date"] == "2025-11-13"
        assert provider.queries[1]["start_date"] == "2026-10-14"

        clock.advance(minutes=31)
        marked_at = clock.now
        results_b: dict[str, Any] = {}
        thread_b = threading.Thread(target=lambda: results_b.__setitem__("b", _post(env, POST_BODY_B)))
        thread_b.start()
        thread_b.join(20)
        assert not thread_b.is_alive(), "B bị chặn: lượt A đang giữ khóa hàng trong lúc chờ nhà cung cấp"
        assert results_b["b"].status_code == 202, results_b["b"].text

        # Khi A vẫn đang bị giữ ở nhóm thứ hai: A đã failed, B đã ghi giá của mình.
        listing = get_runs(env).json()["items"]
        a_item = next(item for item in listing if item["started_at"] == started_a.strftime("%Y-%m-%dT%H:%M:%SZ"))
        assert a_item["status"] == "failed"
        assert a_item["last_error"] == STALE_ERROR
        assert a_item["finished_at"] == marked_at.strftime("%Y-%m-%dT%H:%M:%SZ")
        assert stored_closes(db, "AAPL")["2026-10-14"] == Decimal("1102.50")
    finally:
        clock.advance(minutes=14)  # nếu A được phép ghi, finished_at của A sẽ khác thời điểm bị đánh dấu
        provider.gate.set()
        thread_a.join(30)
    assert not thread_a.is_alive()
    assert results["a"].status_code == 202, results["a"].text

    # Sau khi thả A: giá của B được giữ, dữ liệu nhóm đầu của A không được ghi, A giữ trạng thái lúc bị đánh dấu.
    assert stored_closes(db, "AAPL")["2026-10-14"] == Decimal("1102.50")
    assert stored_closes(db, "SPY") == {}, "dữ liệu nhóm đầu của A không được ghi"

    a_after = _run_started_at(db, started_a)
    assert a_after.status == "failed"
    assert a_after.last_error == STALE_ERROR
    assert a_after.finished_at == marked_at
    assert a_after.records_upserted == 0
    assert a_after.records_rejected == 0
    assert a_after.missing == []
    assert _run_finished_audit(db, a_after.id) == [], "A không được ghi bản ghi kết thúc khi đã bị đánh dấu treo"

    b_after = _run_started_at(db, marked_at)
    assert b_after.status == "success"
    assert b_after.records_upserted == 1


def test_second_post_gets_409_fast_while_provider_is_slow_then_takes_over_after_30_minutes(
    sync_env: dict[str, Any],
) -> None:
    """Nhà cung cấp trả chậm ở lượt A. Lượt B đến khi A còn dưới 30 phút nhận 409 ngay, không bị chặn.
    Khi A đã quá 30 phút, lượt C tiếp quản: đánh dấu A failed rồi chạy và ghi giá của mình.
    """
    env = sync_env
    db = env["db"]
    clock = env["clock"]
    provider = ScriptedProvider(
        [
            _payload("AAPL", [("2026-10-14", "102.50")]),  # A: đến muộn, bị giữ
            _payload("AAPL", [("2026-10-14", "1102.50")]),  # C: tiếp quản
        ],
        hold_index=0,
        fail_held=False,
    )
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=provider, sleeper=lambda _seconds: None
    )

    started_a = clock.now
    results: dict[str, Any] = {}
    thread_a = threading.Thread(target=lambda: results.__setitem__("a", _post(env, POST_BODY_B)))
    thread_a.start()
    try:
        assert provider.entered.wait(20), "lượt A chưa tới nhà cung cấp"

        # B lúc A còn 5 phút: 409 ngay, không gọi nhà cung cấp, không bị chặn bởi A.
        clock.advance(minutes=5)
        results_b: dict[str, Any] = {}
        thread_b = threading.Thread(target=lambda: results_b.__setitem__("b", _post(env, POST_BODY_B)))
        thread_b.start()
        thread_b.join(20)
        assert not thread_b.is_alive(), "B bị chặn bởi lượt A đang chờ nhà cung cấp"
        assert results_b["b"].status_code == 409, results_b["b"].text
        assert results_b["b"].json()["error"]["code"] == "sync_already_running"
        assert len(provider.queries) == 1, "B không được gọi nhà cung cấp"
        a_running = _run_started_at(db, started_a)
        assert a_running.status == "running"

        # C lúc A đã quá 30 phút: tiếp quản, đánh dấu A failed, rồi chạy và ghi giá của C.
        clock.advance(minutes=26)
        takeover_at = clock.now
        results_c: dict[str, Any] = {}
        thread_c = threading.Thread(target=lambda: results_c.__setitem__("c", _post(env, POST_BODY_B)))
        thread_c.start()
        thread_c.join(30)
        assert not thread_c.is_alive(), "C bị chặn"
        assert results_c["c"].status_code == 202, results_c["c"].text
        assert stored_closes(db, "AAPL")["2026-10-14"] == Decimal("1102.50")
        a_taken = _run_started_at(db, started_a)
        assert a_taken.status == "failed"
        assert a_taken.last_error == STALE_ERROR
        assert a_taken.finished_at == takeover_at
    finally:
        clock.advance(minutes=1)
        provider.gate.set()
        thread_a.join(30)
    assert not thread_a.is_alive()

    # A được thả muộn: kết quả không được ghi, A giữ trạng thái lúc bị tiếp quản.
    assert stored_closes(db, "AAPL")["2026-10-14"] == Decimal("1102.50")
    a_final = _run_started_at(db, started_a)
    assert a_final.status == "failed"
    assert a_final.finished_at == takeover_at
    c_final = _run_started_at(db, takeover_at)
    assert c_final.status == "success"
