"""T11-2 trên PostgreSQL, phần cạnh tranh và thời gian: lượt treo không ghi đè, finished_at theo đồng hồ,
202 trả về trước khi nhà cung cấp xong (uvicorn thật), POST tuần tự, và chi tiết 422 theo lịch XNYS.

Nhà cung cấp là bản mô phỏng (không gọi mạng). Khóa là giá trị giả.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
import uvicorn
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.api.v1.admin import price_sync_session_factory, provider_hooks
from app.core.clock import get_now
from app.db.models import Asset, AuditLog, PriceHistory, PriceSyncRun
from app.market_data.twelvedata import HttpResponse
from app.services.price_sync import STALE_ERROR, ProviderHooks
from tests.conftest import PASSWORD_A, FakeClock
from tests.test_price_sync_contract_pg import _post
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    ADMIN_EMAIL,
    COMPLETE_AAPL,
    ONE_WINDOW,
    TEST_API_KEY,
    _payload,
    get_runs,
    run_rows,
    sync_env,
    use_provider,
)

pytestmark = pytest.mark.postgres

ONE_DAY = {"symbols": ["AAPL"], "start": "2026-10-13", "end": "2026-10-13"}


class HeldFirstCall:
    """Trả phản hồi theo thứ tự gọi. Lần gọi đầu bị giữ đến khi test cho phép, và báo đã vào."""

    def __init__(self, bodies: list[bytes]) -> None:
        self.bodies = list(bodies)
        self.entered = threading.Event()
        self.gate = threading.Event()
        self._lock = threading.Lock()
        self.calls = 0

    def __call__(self, url: str, *, headers: Any, timeout: float) -> HttpResponse:
        with self._lock:
            index = self.calls
            self.calls += 1
        if index == 0:
            self.entered.set()
            self.gate.wait(30)
        return HttpResponse(200, self.bodies[index], {})


def _aapl_close(env: dict[str, Any], day: str) -> Decimal | None:
    env["db"].expire_all()
    row = env["db"].execute(
        select(PriceHistory.close)
        .join(Asset, Asset.id == PriceHistory.asset_id)
        .where(Asset.symbol == "AAPL", PriceHistory.session_date == date.fromisoformat(day))
    ).first()
    return None if row is None else Decimal(row.close)


def _use_transport(env: dict[str, Any], transport: Callable[..., HttpResponse]) -> None:
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=transport, sleeper=lambda _seconds: None
    )


def _run_started_at(env: dict[str, Any], when: datetime) -> PriceSyncRun:
    env["db"].expire_all()
    return env["db"].scalars(select(PriceSyncRun).where(PriceSyncRun.started_at == when)).one()


# ----------------------------------------------------------------- lượt treo không ghi đè
def test_stale_run_cannot_write_prices_or_overwrite_its_failure(sync_env: dict[str, Any]) -> None:
    """A bị giữ ở nhà cung cấp; B đánh dấu A failed sau 31 phút và ghi 1102.50; A được thả với 102.50.

    Kỳ vọng: giá vẫn 1102.50; A giữ failed, last_error và finished_at lúc bị đánh dấu treo.
    """
    env = sync_env
    clock: FakeClock = env["clock"]
    start = clock.now
    held = HeldFirstCall(
        [
            _payload("AAPL", [("2026-10-13", "102.50")]),  # A
            _payload("AAPL", [("2026-10-13", "1102.50")]),  # B
        ]
    )
    _use_transport(env, held)

    results: dict[str, Any] = {}
    thread_a = threading.Thread(target=lambda: results.__setitem__("a", _post(env, ONE_DAY)))
    thread_a.start()
    try:
        assert held.entered.wait(20), "lượt A chưa tới nhà cung cấp"
        clock.advance(minutes=31)
        b = _post(env, ONE_DAY)
        assert b.status_code == 202
        marked_at = clock.now

        assert _aapl_close(env, "2026-10-13") == Decimal("1102.50")
        a_marked = _run_started_at(env, start)
        assert a_marked.status == "failed"
        assert a_marked.last_error == STALE_ERROR
        assert a_marked.finished_at == marked_at
    finally:
        clock.advance(minutes=14)  # nếu A được phép ghi, finished_at của A sẽ là 09:45
        held.gate.set()
        thread_a.join(30)
    assert not thread_a.is_alive()
    assert results["a"].status_code == 202

    assert _aapl_close(env, "2026-10-13") == Decimal("1102.50")
    a_after = _run_started_at(env, start)
    assert a_after.status == "failed"
    assert a_after.last_error == STALE_ERROR
    assert a_after.finished_at == marked_at
    assert a_after.records_upserted == 0
    assert a_after.records_rejected == 0

    a_finished_audit = env["db"].scalars(
        select(AuditLog).where(AuditLog.action == "price_sync.finished", AuditLog.entity_id == str(a_after.id))
    ).all()
    assert a_finished_audit == [], "A không được ghi bản ghi kết thúc khi đã bị đánh dấu treo"


def test_finished_at_follows_an_overridden_get_now(sync_env: dict[str, Any]) -> None:
    """finished_at lấy từ get_now, nên ghi đè get_now (đồng hồ giả) làm finished_at đổi theo đồng hồ đó."""
    env = sync_env
    start = env["clock"].now
    holder = {"now": start}
    env["app"].dependency_overrides[get_now] = lambda: holder["now"]
    body = _payload("AAPL", [("2026-10-13", "102.50")])

    def provider(url: str, *, headers: Any, timeout: float) -> HttpResponse:
        holder["now"] = start + timedelta(hours=3)  # đồng hồ giả tiến 3 giờ trong lúc chờ nhà cung cấp
        return HttpResponse(200, body, {})

    _use_transport(env, provider)
    assert _post(env, ONE_DAY).status_code == 202
    row = _run_started_at(env, start)
    assert row.status == "success"
    assert row.finished_at == start + timedelta(hours=3)


# ----------------------------------------------------------------- finished_at theo đồng hồ
def test_finished_at_comes_from_the_clock_on_success(sync_env: dict[str, Any]) -> None:
    env = sync_env
    clock: FakeClock = env["clock"]
    start = clock.now
    body = _payload("AAPL", [("2026-10-13", "102.50")])

    def slow_success(url: str, *, headers: Any, timeout: float) -> HttpResponse:
        clock.advance(minutes=5)  # nhà cung cấp mất 5 phút
        return HttpResponse(200, body, {})

    _use_transport(env, slow_success)
    assert _post(env, ONE_DAY).status_code == 202

    row = _run_started_at(env, start)
    assert row.status == "success"
    assert row.started_at == start
    assert row.finished_at == start + timedelta(minutes=5)
    assert row.finished_at != row.started_at


def test_finished_at_comes_from_the_clock_on_failure(sync_env: dict[str, Any]) -> None:
    env = sync_env
    clock: FakeClock = env["clock"]
    start = clock.now

    def boom(url: str, *, headers: Any, timeout: float) -> HttpResponse:
        clock.advance(minutes=7)
        raise RuntimeError("lỗi giả lập từ nhà cung cấp")

    _use_transport(env, boom)
    assert _post(env, ONE_DAY).status_code == 202

    row = _run_started_at(env, start)
    assert row.status == "failed"
    assert row.last_error == "Lỗi khi nạp giá: RuntimeError"
    assert row.started_at == start
    assert row.finished_at == start + timedelta(minutes=7)
    assert row.finished_at != row.started_at


# ----------------------------------------------------------------- 202 trước khi nhà cung cấp xong (HTTP thật)
def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def live_server(make_app: Callable[..., Any], sync_env: dict[str, Any]) -> Any:
    """App thật chạy bằng uvicorn trong luồng riêng, cùng schema test. Cookie không Secure vì chạy HTTP cục bộ."""
    port = _free_port()
    origin = f"http://127.0.0.1:{port}"
    app = make_app(cookie_secure=False, allowed_origins=origin, twelve_data_api_key=TEST_API_KEY)
    app.dependency_overrides[price_sync_session_factory] = lambda: sessionmaker(
        bind=sync_env["db"].get_bind(), expire_on_commit=False
    )
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "uvicorn chưa khởi động"
    try:
        yield {"origin": origin, "app": app}
    finally:
        server.should_exit = True
        thread.join(15)


class _Http:
    """Gọi HTTP thật bằng thư viện chuẩn, giữ cookie phiên như trình duyệt."""

    def __init__(self, origin: str) -> None:
        self.origin = origin
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def request(self, method: str, path: str, body: Any = None, headers: dict[str, str] | None = None) -> tuple[int, Any]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        all_headers = {"Origin": self.origin, **({"Content-Type": "application/json"} if data else {}), **(headers or {})}
        req = urllib.request.Request(self.origin + path, data=data, method=method, headers=all_headers)
        try:
            with self.opener.open(req, timeout=20) as resp:
                return resp.status, json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"null")


def test_post_returns_202_while_the_provider_is_still_answering(
    live_server: dict[str, Any], sync_env: dict[str, Any]
) -> None:
    held = HeldFirstCall([_payload("AAPL", [("2026-10-13", "102.50")])])
    live_server["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=held, sleeper=lambda _seconds: None
    )
    http = _Http(live_server["origin"])
    status, login = http.request("POST", "/api/v1/auth/login", {"email": ADMIN_EMAIL, "password": PASSWORD_A})
    assert status == 200, status
    csrf = {"X-CSRF-Token": login["csrf_token"]}
    try:
        status, body = http.request("POST", "/api/v1/admin/price-sync", ONE_DAY, csrf)
        assert held.entered.wait(20), "tác vụ nền chưa gọi nhà cung cấp"
        # Nhà cung cấp vẫn đang giữ phản hồi: client đã nhận 202 với bản ghi running.
        assert status == 202
        assert body["status"] == "running"
        assert body["finished_at"] is None
        assert not held.gate.is_set()

        _, listed = http.request("GET", "/api/v1/admin/price-sync-runs")
        assert listed["items"][0]["id"] == body["id"]
        assert listed["items"][0]["status"] == "running"
    finally:
        held.gate.set()

    final = None
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        _, listed = http.request("GET", "/api/v1/admin/price-sync-runs")
        current = next(item for item in listed["items"] if item["id"] == body["id"])
        if current["status"] != "running":
            final = current
            break
        time.sleep(0.1)
    assert final is not None, "lượt chưa kết thúc sau khi thả phản hồi"
    assert final["status"] == "success"
    assert final["finished_at"] is not None


# ----------------------------------------------------------------- POST tuần tự giống nhau
def test_two_sequential_identical_posts_create_two_runs_and_the_second_writes_no_new_prices(
    sync_env: dict[str, Any],
) -> None:
    env = sync_env
    use_provider(env, {"AAPL": COMPLETE_AAPL})
    assert _post(env, ONE_WINDOW).status_code == 202
    env["clock"].advance(minutes=1)  # hai lượt khác started_at, để thứ tự xác định
    assert _post(env, ONE_WINDOW).status_code == 202

    rows = run_rows(env["db"])
    assert len(rows) == 2
    first, second = rows
    assert first.status == "success"
    assert second.status == "success"
    assert second.records_upserted == 0, "upsert cùng dữ liệu không ghi giá mới"
    assert second.records_rejected == 0


# ----------------------------------------------------------------- chi tiết 422 theo lịch XNYS
def test_not_xnys_session_detail_names_start_and_end(sync_env: dict[str, Any]) -> None:
    """2026-11-14 là thứ Bảy và 2026-11-15 là Chủ nhật: không phải phiên XNYS. Chi tiết 422 nêu đúng mã cho từng trường."""
    response = _post(sync_env, {"symbols": ["AAPL"], "start": "2026-11-14", "end": "2026-11-15"})
    assert response.status_code == 422
    details = {(item["field"], item["code"]) for item in response.json()["error"]["details"]}
    assert ("start", "not_xnys_session") in details
    assert ("end", "not_xnys_session") in details


def test_completed_run_is_never_marked_stale(sync_env: dict[str, Any]) -> None:
    """Lượt đã success không bị đánh dấu failed bởi lần kiểm tra treo sau này (cập nhật có WHERE status='running')."""
    env = sync_env
    use_provider(env, {"AAPL": COMPLETE_AAPL})
    assert _post(env, ONE_WINDOW).status_code == 202
    env["clock"].advance(hours=5)
    assert _post(env, ONE_WINDOW).status_code == 202
    rows = run_rows(env["db"])
    assert [row.status for row in rows] == ["success", "success"]
    assert all(row.last_error is None for row in rows)
    assert get_runs(env).json()["items"][0]["status"] == "success"

