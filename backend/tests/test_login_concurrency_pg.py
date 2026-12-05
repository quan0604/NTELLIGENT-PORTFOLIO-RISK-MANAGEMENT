"""Tải đồng thời của đăng nhập (T17-IMP-4, V2S1A-IMP-2).

Bất biến "không giữ kết nối cơ sở dữ liệu khi băm hoặc khi chờ chỗ băm" do hai ca không phụ thuộc
tốc độ máy canh:

- (T1a) Tại đúng lúc băm, luồng xử lý yêu cầu giữ 0 kết nối. Phủ email chưa đăng ký, tài khoản vô
  hiệu, tài khoản hoạt động sai mật khẩu, đang bị khóa và đăng nhập đúng (hash không cần băm lại).
- (T1b) Khi mọi chỗ băm bị chặn và mọi yêu cầu đã tới login_slot, pool không có kết nối nào đang
  được mượn.

Hai ca tải:

- (a) Hàng đợi kết nối nhỏ: engine chỉ có một kết nối, số yêu cầu đồng thời lớn hơn pool nhiều lần,
  cho ba loại tài khoản, dùng đúng pool_timeout của sản phẩm. Chỉ được có 401 và 429, không có 5xx.
  Ca này không dùng để phát hiện việc giữ kết nối khi băm, vì đỏ hay xanh phụ thuộc tốc độ máy;
  T1a và T1b làm việc đó. Khi ca fail, thông báo kèm thời gian chờ và giữ kết nối lâu nhất.
- (b) Giới hạn số lần băm đồng thời có tác dụng: số lần băm chạy cùng lúc không vượt giới hạn, và
  giới hạn thật sự cho phép chồng lấn (không phải tuần tự hóa mọi yêu cầu).
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import wait as wait_futures
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.api import deps
from app.api.v1 import auth as auth_routes
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.db.session import DB_POOL_TIMEOUT_SECONDS, get_db
from app.main import create_app
from app.services import auth as auth_service
from tests.conftest import PASSWORD_A, PG_URL, TEST_ORIGIN
from tests.helpers import login, register

pytestmark = pytest.mark.postgres

WRONG_PASSWORD = "sai-mat-khau-t17-impl4"
MAX_ATTEMPTS = 5
KINDS = ("unknown", "active", "inactive")

TINY_POOL_SIZE = 1
# Đúng giá trị sản phẩm. Mức 1 giây trước đây đỏ khi chỉ một lần giữ kết nối kéo dài hơn 1 giây.
TINY_POOL_TIMEOUT = float(DB_POOL_TIMEOUT_SECONDS)
BURST = 20
HASH_LIMIT = 2
# Trần cho mọi lần chờ tín hiệu, để một ca hỏng kết thúc bằng lỗi thay vì treo.
WAIT_TIMEOUT = 20.0
# T1b: giao dịch bị bỏ dở bởi một yêu cầu treo được PostgreSQL ngắt, để việc xóa schema sau ca không bị khóa.
IDLE_TRANSACTION_TIMEOUT_MS = 30_000

# T1a: tên ca -> (mã trả về, hàm băm phải được gọi đúng một lần).
HASH_CASES = {
    "unknown": (401, "burn_password_check"),
    "inactive": (401, "burn_password_check"),
    "wrong_password": (401, "verify_password"),
    "locked": (429, "verify_password"),
    "correct_password": (200, "verify_password"),
}


class PoolProbe:
    """Theo dõi việc mượn và trả kết nối của một engine: luồng nào đang giữ, chờ và giữ bao lâu."""

    def __init__(self, engine: Engine) -> None:
        self._lock = threading.Lock()
        self._held: dict[int, tuple[int, float]] = {}  # bản ghi kết nối -> (luồng mượn, lúc mượn)
        self._max_wait = 0.0
        self._max_hold = 0.0
        self.checkouts = 0
        pool_connect = engine.pool.connect

        def timed_connect() -> Any:
            started = time.monotonic()
            try:
                return pool_connect()
            finally:
                # Ghi cả lần chờ hết pool_timeout.
                waited = time.monotonic() - started
                with self._lock:
                    self._max_wait = max(self._max_wait, waited)

        engine.pool.connect = timed_connect  # type: ignore[method-assign]
        event.listen(engine, "checkout", self._on_checkout)
        event.listen(engine, "checkin", self._on_checkin)

    def _on_checkout(self, _connection: Any, record: Any, _proxy: Any) -> None:
        with self._lock:
            self.checkouts += 1
            self._held[id(record)] = (threading.get_ident(), time.monotonic())

    def _on_checkin(self, _connection: Any, record: Any) -> None:
        with self._lock:
            held = self._held.pop(id(record), None)
            if held is not None:
                self._max_hold = max(self._max_hold, time.monotonic() - held[1])

    def held_by_current_thread(self) -> int:
        ident = threading.get_ident()
        with self._lock:
            return sum(1 for owner, _since in self._held.values() if owner == ident)

    def summary(self) -> str:
        now = time.monotonic()
        with self._lock:
            longest = max([self._max_hold, *(now - since for _owner, since in self._held.values())])
            return (
                f"chờ kết nối lâu nhất {self._max_wait:.3f} s, giữ kết nối lâu nhất {longest:.3f} s, "
                f"{self.checkouts} lần mượn"
            )


def _burst(calls: list[Callable[[], Any]]) -> list[Any]:
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(call) for call in calls]
        return [future.result() for future in futures]


def _start_daemon(call: Callable[[], Any]) -> Future[Any]:
    """Chạy call trên luồng daemon. Khác ThreadPoolExecutor, một lời gọi không bao giờ trả về không
    chặn ca kiểm thử lúc thoát, cũng không chặn tiến trình pytest lúc kết thúc."""
    future: Future[Any] = Future()

    def run() -> None:
        try:
            future.set_result(call())
        except BaseException as exc:  # chuyển mọi lỗi về luồng kiểm thử
            future.set_exception(exc)

    threading.Thread(target=run, daemon=True).start()
    return future


def _app_with_tiny_pool(
    schema: str,
    settings: Settings,
    clock: Callable[[], Any],
    *,
    pool_size: int = TINY_POOL_SIZE,
    idle_transaction_timeout_ms: int | None = None,
) -> tuple[Any, Engine]:
    """App dùng engine riêng có pool cố định (mặc định một kết nối, không overflow)."""
    assert PG_URL is not None
    options = f"-csearch_path={schema}"
    if idle_transaction_timeout_ms is not None:
        options += f" -cidle_in_transaction_session_timeout={idle_transaction_timeout_ms}"
    engine = create_engine(
        PG_URL,
        pool_size=pool_size,
        max_overflow=0,
        pool_timeout=TINY_POOL_TIMEOUT,
        pool_pre_ping=True,
        connect_args={"options": options},
    )
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db() -> Iterator[Session]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_now] = clock
    return app, engine


def _client(app: Any) -> TestClient:
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


def _prepare_account(kind: str, client: TestClient, email: str, db_session: Session) -> None:
    """unknown: không tạo tài khoản. active: tài khoản hoạt động. inactive: tài khoản bị vô hiệu."""
    if kind == "unknown":
        return
    assert register(client, email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    if kind == "inactive":
        db_session.execute(text("update users set is_active = false where email = :e"), {"e": email})
        db_session.commit()


@pytest.mark.parametrize("case", HASH_CASES)
def test_password_hash_runs_without_a_held_connection(
    case: str,
    monkeypatch: pytest.MonkeyPatch,
    pg_schema: tuple[Engine, str],
    settings_factory: Callable[..., Settings],
    clock: Any,
    db_session: Session,
) -> None:
    _engine, schema = pg_schema
    settings = settings_factory(login_hash_concurrency=HASH_LIMIT)
    app, engine = _app_with_tiny_pool(schema, settings, clock)
    probe = PoolProbe(engine)
    email = f"bam-{uuid.uuid4().hex[:8]}@example.com"
    expected_status, expected_hash = HASH_CASES[case]
    try:
        client = _client(app)
        kind = case if case in ("unknown", "inactive") else "active"
        _prepare_account(kind, client, email, db_session)
        if case == "locked":
            for _ in range(MAX_ATTEMPTS):
                assert login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN).status_code == 401

        seen: list[tuple[str, int, int]] = []  # (hàm băm, kết nối luồng này giữ, kết nối đang mượn)

        def observed(name: str, func: Callable[..., Any]) -> Callable[..., Any]:
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                seen.append((name, probe.held_by_current_thread(), engine.pool.checkedout()))
                return func(*args, **kwargs)

            return wrapper

        # hash_password có mặt để chắc đăng nhập đúng không đi qua đường băm lại.
        for name in ("verify_password", "burn_password_check", "hash_password"):
            monkeypatch.setattr(auth_service, name, observed(name, getattr(auth_service, name)))

        checkouts_before = probe.checkouts
        password = PASSWORD_A if case in ("locked", "correct_password") else WRONG_PASSWORD
        response = login(client, email, password, origin=TEST_ORIGIN)

        assert response.status_code == expected_status, response.text
        assert probe.checkouts > checkouts_before, "bộ theo dõi không thấy lần mượn kết nối nào"
        assert seen, f"{case}: không có lần băm nào, ca không kiểm được gì"
        assert [name for name, _thread, _pool in seen] == [expected_hash], seen
        # Chỉ có một yêu cầu đang chạy, nên cả pool cũng phải rảnh lúc băm.
        assert all(thread == 0 and pool == 0 for _name, thread, pool in seen), (case, seen)
    finally:
        engine.dispose()


@pytest.mark.parametrize("kind", KINDS)
def test_requests_waiting_for_a_hash_slot_hold_no_connection(
    kind: str,
    monkeypatch: pytest.MonkeyPatch,
    pg_schema: tuple[Engine, str],
    settings_factory: Callable[..., Settings],
    clock: Any,
    db_session: Session,
) -> None:
    _engine, schema = pg_schema
    settings = settings_factory(login_hash_concurrency=HASH_LIMIT)
    # Pool đủ chỗ cho mọi yêu cầu: nếu yêu cầu đang chờ có giữ kết nối thì thấy ngay ở số đang mượn.
    app, engine = _app_with_tiny_pool(
        schema, settings, clock, pool_size=BURST, idle_transaction_timeout_ms=IDLE_TRANSACTION_TIMEOUT_MS
    )
    probe = PoolProbe(engine)
    email = f"cho-bam-{uuid.uuid4().hex[:8]}@example.com"
    # Chỗ băm riêng cho ca này: nếu một yêu cầu treo khi đang giữ chỗ, các ca sau không bị cạn chỗ.
    monkeypatch.setattr(deps, "_hash_slots", {})

    gate = threading.Condition()
    state = {"arrived": 0, "hashing": 0}
    release = threading.Event()

    def count(key: str) -> None:
        with gate:
            state[key] += 1
            gate.notify_all()

    real_slot = auth_routes.login_slot

    @contextmanager
    def counted_slot(slot_settings: Settings) -> Iterator[None]:
        count("arrived")
        with real_slot(slot_settings):
            yield

    def blocked(func: Callable[..., Any]) -> Callable[..., Any]:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            count("hashing")
            if not release.wait(WAIT_TIMEOUT):
                raise TimeoutError("không được thả khỏi chốt chặn băm")
            return func(*args, **kwargs)

        return wrapper

    try:
        clients = [_client(app) for _ in range(BURST)]
        _prepare_account(kind, clients[0], email, db_session)
        monkeypatch.setattr(auth_routes, "login_slot", counted_slot)
        for name in ("verify_password", "burn_password_check"):
            monkeypatch.setattr(auth_service, name, blocked(getattr(auth_service, name)))

        futures = [
            _start_daemon(lambda client=client: login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN))
            for client in clients
        ]
        try:
            with gate:
                ready = gate.wait_for(
                    lambda: state["arrived"] == BURST and state["hashing"] >= HASH_LIMIT,
                    timeout=WAIT_TIMEOUT,
                )
                snapshot = dict(state)
            held = engine.pool.checkedout()
        finally:
            release.set()
        done, pending = wait_futures(futures, timeout=WAIT_TIMEOUT)

        counted = Counter(future.result().status_code for future in done)
        report = f"{kind}: {snapshot}, đang mượn {held}, {counted}, {probe.summary()}"
        assert not pending, f"{len(pending)} yêu cầu không trả về sau {WAIT_TIMEOUT:.0f} s; {report}"
        assert ready, f"chưa đủ yêu cầu tới login_slot hoặc chỗ băm chưa đầy; {report}"
        assert snapshot["hashing"] == HASH_LIMIT, report
        assert held == 0, f"yêu cầu đang băm hoặc đang chờ chỗ băm còn giữ kết nối; {report}"
        assert counted == Counter({401: MAX_ATTEMPTS, 429: BURST - MAX_ATTEMPTS}), report
    finally:
        engine.dispose()


@pytest.mark.parametrize("kind", KINDS)
def test_connection_pool_smaller_than_burst_returns_only_401_and_429(
    kind: str,
    pg_schema: tuple[Engine, str],
    settings_factory: Callable[..., Settings],
    clock: Any,
    db_session: Session,
) -> None:
    _engine, schema = pg_schema
    settings = settings_factory(login_hash_concurrency=HASH_LIMIT)
    app, tiny_engine = _app_with_tiny_pool(schema, settings, clock)
    probe = PoolProbe(tiny_engine)
    email = f"{kind}-{uuid.uuid4().hex[:8]}@example.com"
    try:
        clients = [_client(app) for _ in range(BURST)]
        _prepare_account(kind, clients[0], email, db_session)

        responses = _burst(
            [lambda client=client: login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for client in clients]
        )
        counted = Counter(response.status_code for response in responses)
        server_errors = sum(1 for response in responses if response.status_code >= 500)
        report = f"{kind}: {counted}, phản hồi 5xx: {server_errors}, {probe.summary()}"
        assert counted == Counter({401: MAX_ATTEMPTS, 429: BURST - MAX_ATTEMPTS}), report
        assert server_errors == 0, report
    finally:
        tiny_engine.dispose()


def test_hash_slots_limit_concurrent_password_hashes(
    monkeypatch: pytest.MonkeyPatch,
    new_client: Callable[..., TestClient],
) -> None:
    # Dùng engine bình thường của test: ở đây đo số lần băm chồng nhau, không đo hàng đợi kết nối.
    app_settings = {"login_hash_concurrency": HASH_LIMIT}

    state = {"running": 0, "peak": 0}
    state_lock = threading.Lock()
    real_verify = auth_service.verify_password
    real_burn = auth_service.burn_password_check

    def tracked(func: Callable[..., Any]) -> Callable[..., Any]:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            with state_lock:
                state["running"] += 1
                state["peak"] = max(state["peak"], state["running"])
            try:
                # Giữ chỗ đủ lâu để các yêu cầu khác chồng lên; không thay đổi kết quả.
                time.sleep(0.02)
                return func(*args, **kwargs)
            finally:
                with state_lock:
                    state["running"] -= 1

        return wrapper

    monkeypatch.setattr(auth_service, "verify_password", tracked(real_verify))
    monkeypatch.setattr(auth_service, "burn_password_check", tracked(real_burn))

    email = f"gioi-han-bam-{uuid.uuid4().hex[:8]}@example.com"
    clients = [new_client(**app_settings) for _ in range(BURST)]
    responses = _burst(
        [lambda client=client: login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for client in clients]
    )
    counted = Counter(response.status_code for response in responses)
    assert counted == Counter({401: MAX_ATTEMPTS, 429: BURST - MAX_ATTEMPTS}), counted
    assert state["peak"] <= HASH_LIMIT, state
    # Có chồng lấn thật, nên bộ đếm không phải chỉ chạy tuần tự.
    assert state["peak"] >= 2, state


def test_hash_slots_are_per_limit_value() -> None:
    """Hai giới hạn khác nhau dùng hai semaphore khác nhau; cùng giới hạn thì dùng chung."""
    one = deps.hash_slots_for(1)
    one_again = deps.hash_slots_for(1)
    three = deps.hash_slots_for(3)
    assert one is one_again
    assert one is not three
