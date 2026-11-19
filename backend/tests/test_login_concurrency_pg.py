"""Tải đồng thời của đăng nhập (T17-IMP-4).

- (a) Hàng đợi kết nối bị cạn có chủ ý: engine chỉ có một kết nối, số yêu cầu đồng thời lớn hơn pool
  nhiều lần, cho cả ba loại tài khoản. Chỉ được có 401 và 429, không có 5xx. Ca này chỉ đạt khi yêu
  cầu đang chờ băm không giữ kết nối: nếu giữ, mỗi kết nối bị chiếm trong suốt thời gian băm và các
  yêu cầu sau vượt pool_timeout.
- (b) Giới hạn số lần băm đồng thời có tác dụng: số lần băm chạy cùng lúc không vượt giới hạn, và
  giới hạn thật sự cho phép chồng lấn (không phải tuần tự hóa mọi yêu cầu).
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.api import deps
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import create_app
from app.services import auth as auth_service
from tests.conftest import PASSWORD_A, PG_URL, TEST_ORIGIN
from tests.helpers import login, register

pytestmark = pytest.mark.postgres

WRONG_PASSWORD = "sai-mat-khau-t17-impl4"
MAX_ATTEMPTS = 5
KINDS = ("unknown", "active", "inactive")

TINY_POOL_SIZE = 1
TINY_POOL_TIMEOUT = 2.0
BURST = 20
HASH_LIMIT = 2


def _burst(calls: list[Callable[[], Any]]) -> list[Any]:
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(call) for call in calls]
        return [future.result() for future in futures]


def _app_with_tiny_pool(
    schema: str,
    settings: Settings,
    clock: Callable[[], Any],
) -> tuple[Any, Engine]:
    """App dùng engine chỉ một kết nối, để hàng đợi kết nối cạn nếu yêu cầu chờ giữ kết nối."""
    assert PG_URL is not None
    engine = create_engine(
        PG_URL,
        pool_size=TINY_POOL_SIZE,
        max_overflow=0,
        pool_timeout=TINY_POOL_TIMEOUT,
        pool_pre_ping=True,
        connect_args={"options": f"-csearch_path={schema}"},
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
    email = f"{kind}-{uuid.uuid4().hex[:8]}@example.com"
    try:
        clients = [
            TestClient(app, base_url="https://testserver", raise_server_exceptions=False)  # type: ignore[arg-type]
            for _ in range(BURST)
        ]
        if kind in ("active", "inactive"):
            assert register(clients[0], email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
        if kind == "inactive":
            db_session.execute(text("update users set is_active = false where email = :e"), {"e": email})
            db_session.commit()

        responses = _burst(
            [lambda client=client: login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for client in clients]
        )
        counted = Counter(response.status_code for response in responses)
        assert counted == Counter({401: MAX_ATTEMPTS, 429: BURST - MAX_ATTEMPTS}), (kind, counted)
        assert not any(response.status_code >= 500 for response in responses), kind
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
