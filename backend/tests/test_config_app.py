"""Thiếu cấu hình: health vẫn chạy, endpoint cần DB dừng với thông báo rõ. Không cần PostgreSQL."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture
def unconfigured_client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, secret_key=None, database_url=None)
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


def test_health_works_without_secret_key_or_database(unconfigured_client: TestClient) -> None:
    response = unconfigured_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_auth_endpoint_stops_with_clear_log_when_database_url_missing(
    unconfigured_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = unconfigured_client.get("/api/v1/auth/me", headers={"Cookie": "ipr_session=abc"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "Thiếu DATABASE_URL" in logged
    assert "abc" not in logged  # không ghi cookie vào log


# ---------------------------------------------------------------- kiểm tra khóa lúc khởi động (QA-103)

from app.core.config import ConfigurationError  # noqa: E402

WEAK_KEY = "khoa-yeu-18-ky-tu-xyz"
DEV_LONG_KEY = "dev-only-" + "b" * 40
STRONG_KEY = "k" * 32


def _start(settings: Settings) -> None:
    """Khởi động app giống uvicorn: chạy lifespan rồi dừng."""
    with TestClient(create_app(settings), base_url="https://testserver") as client:
        assert client.get("/api/v1/health").status_code == 200


def test_startup_rejects_weak_key_with_secure_cookie_without_echoing_key() -> None:
    settings = Settings(_env_file=None, secret_key=WEAK_KEY, cookie_secure=True, database_url=None)
    with pytest.raises(BaseException) as info:  # noqa: PT011 - ExceptionGroup có thể bọc lỗi
        _start(settings)
    chain = _exception_text(info.value)
    assert "SECRET_KEY" in chain
    assert WEAK_KEY not in chain


def test_startup_rejects_long_dev_only_key_with_secure_cookie() -> None:
    settings = Settings(_env_file=None, secret_key=DEV_LONG_KEY, cookie_secure=True, database_url=None)
    with pytest.raises(BaseException) as info:  # noqa: PT011
        _start(settings)
    chain = _exception_text(info.value)
    assert "dev-only" in chain
    assert DEV_LONG_KEY not in chain


def test_startup_accepts_strong_key_with_secure_cookie() -> None:
    _start(Settings(_env_file=None, secret_key=STRONG_KEY, cookie_secure=True, database_url=None))


def test_startup_accepts_dev_key_when_cookie_not_secure() -> None:
    _start(Settings(_env_file=None, secret_key="dev-only-change-me", cookie_secure=False, database_url=None))


def test_startup_without_secret_key_still_starts_and_health_works() -> None:
    _start(Settings(_env_file=None, secret_key=None, cookie_secure=True, database_url=None))


def _exception_text(exc: BaseException) -> str:
    parts: list[str] = []
    stack = [exc]
    while stack:
        current = stack.pop()
        parts.append(f"{type(current).__name__}: {current}")
        stack.extend(getattr(current, "exceptions", ()))
        if current.__cause__ is not None:
            stack.append(current.__cause__)
        if current.__context__ is not None:
            stack.append(current.__context__)
    return "\n".join(parts)
