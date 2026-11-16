"""Cơ sở dữ liệu không tới được (QA-102). Không cần PostgreSQL: địa chỉ dùng để thử đều không có dịch vụ.

Các ca kiểm tra engine có timeout, yêu cầu trả 500 internal_error đúng hạn, nhiều yêu cầu đồng thời không
làm treo /health, và thông báo lỗi không lộ DSN hay mật khẩu.
"""

from __future__ import annotations

import logging
import socket
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db import session as db_session_module
from app.main import create_app
from tests.conftest import TEST_ORIGIN, TEST_SECRET

DB_PASSWORD = "mat-khau-db-khong-duoc-lo"
CLOSED_URL = f"postgresql+psycopg://iprm:{DB_PASSWORD}@127.0.0.1:1/iprm"
UNROUTABLE_URL = f"postgresql+psycopg://iprm:{DB_PASSWORD}@10.255.255.1:5432/iprm"
REGISTER_BODY = {"email": "khong.toi.duoc@example.com", "password": "mat-khau-thu-nghiem-10"}
PARALLEL = 30
BATCH_DEADLINE_SECONDS = 25
HEALTH_DEADLINE_SECONDS = 3
ONE_REQUEST_DEADLINE_SECONDS = 15


@pytest.fixture
def outage_client_factory() -> Iterator[Any]:
    """Ứng dụng thật với DATABASE_URL trỏ tới địa chỉ không tới được. Không ghi đè get_db."""

    def build(url: str) -> TestClient:
        app = create_app()
        settings = Settings(
            _env_file=None,
            secret_key=TEST_SECRET,
            database_url=url,
            cookie_secure=True,
            allowed_origins=TEST_ORIGIN,
        )
        app.dependency_overrides[get_settings] = lambda: settings
        return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    yield build


def _register(client: TestClient) -> Any:
    return client.post("/api/v1/auth/register", json=REGISTER_BODY, headers={"Origin": TEST_ORIGIN})


# ---------------------------------------------------------------- (a) timeout được truyền vào engine


def test_engine_is_created_with_connect_timeout_5_and_pool_timeout_10(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    real_create_engine = db_session_module.create_engine

    def spy(url: str, **kwargs: Any) -> Any:
        captured.update(kwargs)
        return real_create_engine(url, **kwargs)

    monkeypatch.setattr(db_session_module, "create_engine", spy)
    engine = db_session_module.make_engine(CLOSED_URL, search_path="t_abc")
    try:
        assert captured["pool_timeout"] == 10
        assert captured["connect_args"]["connect_timeout"] == 5
        assert captured["connect_args"]["options"] == "-csearch_path=t_abc"  # giữ connect_args cũ
        assert captured["pool_pre_ping"] is True
        assert captured["echo"] is False
    finally:
        engine.dispose()


# ---------------------------------------------------------------- (b) một yêu cầu trả 500 đúng hạn


def test_register_with_closed_port_returns_500_internal_error_without_leaking_dsn(
    outage_client_factory: Any, caplog: pytest.LogCaptureFixture
) -> None:
    client = outage_client_factory(CLOSED_URL)
    started = time.monotonic()
    with caplog.at_level(logging.DEBUG):
        response = _register(client)
    elapsed = time.monotonic() - started

    assert elapsed < ONE_REQUEST_DEADLINE_SECONDS, elapsed
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    everything = response.text + "\n".join(record.getMessage() for record in caplog.records)
    assert DB_PASSWORD not in everything
    assert "127.0.0.1:1" not in everything


def _unroutable_is_hanging() -> bool:
    """True nếu địa chỉ không định tuyến làm treo kết nối (đúng tình huống cần kiểm).

    Nếu hệ điều hành từ chối ngay (ví dụ ENETUNREACH), ca này không có ý nghĩa và bị bỏ qua có lý do.
    """
    started = time.monotonic()
    try:
        with socket.create_connection(("10.255.255.1", 5432), timeout=2):
            return False
    except OSError:
        return time.monotonic() - started >= 1.5


def test_register_with_unroutable_address_returns_500_within_15_seconds(outage_client_factory: Any) -> None:
    if not _unroutable_is_hanging():
        pytest.skip("Bỏ qua: môi trường từ chối địa chỉ không định tuyến ngay, không tái hiện được treo kết nối.")
    client = outage_client_factory(UNROUTABLE_URL)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=1) as pool:
        response = pool.submit(_register, client).result(timeout=ONE_REQUEST_DEADLINE_SECONDS + 10)
    elapsed = time.monotonic() - started
    assert elapsed < ONE_REQUEST_DEADLINE_SECONDS, elapsed
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert DB_PASSWORD not in response.text


# ---------------------------------------------------------------- (c) nhiều yêu cầu đồng thời và /health


def test_thirty_parallel_requests_to_unreachable_db_finish_and_health_stays_responsive(
    outage_client_factory: Any,
) -> None:
    if not _unroutable_is_hanging():
        pytest.skip("Bỏ qua: môi trường từ chối địa chỉ không định tuyến ngay, không tái hiện được treo kết nối.")
    clients = [outage_client_factory(UNROUTABLE_URL) for _ in range(PARALLEL)]
    health_client = outage_client_factory(UNROUTABLE_URL)

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futures = [pool.submit(_register, c) for c in clients]

        health_started = time.monotonic()
        health = health_client.get("/api/v1/health")
        health_elapsed = time.monotonic() - health_started

        responses = [f.result(timeout=BATCH_DEADLINE_SECONDS) for f in futures]
    elapsed = time.monotonic() - started

    assert elapsed < BATCH_DEADLINE_SECONDS, elapsed
    assert health.status_code == 200
    assert health_elapsed < HEALTH_DEADLINE_SECONDS, health_elapsed
    assert all(r.status_code == 500 for r in responses)
    assert all(r.json()["error"]["code"] == "internal_error" for r in responses)
    assert all(DB_PASSWORD not in r.text for r in responses)
