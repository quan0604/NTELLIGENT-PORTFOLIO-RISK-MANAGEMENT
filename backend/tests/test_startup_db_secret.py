"""Khởi động khi có DATABASE_URL mà thiếu SECRET_KEY (QA-204, H3). Không cần PostgreSQL.

Quy tắc: có DATABASE_URL nhưng SECRET_KEY thiếu hoặc rỗng thì từ chối khởi động, thông báo tiếng Việt,
không in giá trị nào. Thiếu cả hai thì vẫn chạy chế độ chỉ có /health (test_config_app.py).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import ConfigurationError, Settings
from app.main import create_app

DB_PASSWORD = "mat-khau-db-startup-khong-duoc-lo"
DB_URL = f"postgresql+psycopg://iprm:{DB_PASSWORD}@127.0.0.1:1/iprm"
STRONG_KEY = "k" * 32


def _start(settings: Settings) -> None:
    with TestClient(create_app(settings), base_url="https://testserver") as client:
        assert client.get("/api/v1/health").status_code == 200


def _chain_text(exc: BaseException) -> str:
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


@pytest.mark.parametrize("secret", [None, ""])
def test_startup_rejects_database_url_without_secret_key(secret: str | None) -> None:
    settings = Settings(_env_file=None, secret_key=secret, database_url=DB_URL, cookie_secure=True)
    with pytest.raises(BaseException) as info:  # noqa: PT011 - ExceptionGroup có thể bọc lỗi
        _start(settings)
    chain = _chain_text(info.value)
    assert "ConfigurationError" in chain
    assert "SECRET_KEY" in chain
    assert DB_PASSWORD not in chain
    assert DB_URL not in chain


def test_startup_rejects_missing_secret_even_when_cookie_not_secure() -> None:
    settings = Settings(_env_file=None, secret_key=None, database_url=DB_URL, cookie_secure=False)
    with pytest.raises(BaseException) as info:  # noqa: PT011
        _start(settings)
    assert "SECRET_KEY" in _chain_text(info.value)


def test_startup_accepts_strong_key_with_database_url() -> None:
    _start(Settings(_env_file=None, secret_key=STRONG_KEY, database_url=DB_URL, cookie_secure=True))


def test_startup_without_both_still_starts_and_health_works() -> None:
    _start(Settings(_env_file=None, secret_key=None, database_url=None, cookie_secure=True))


def test_configuration_error_type_is_runtime_error() -> None:
    assert issubclass(ConfigurationError, RuntimeError)
