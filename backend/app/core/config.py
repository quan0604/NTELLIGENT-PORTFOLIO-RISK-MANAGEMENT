"""Cấu hình ứng dụng đọc từ biến môi trường hoặc backend/.env.

Các trường bắt buộc (SECRET_KEY, DATABASE_URL) không kiểm tra lúc import. Việc kiểm tra
diễn ra khi một chức năng cần chúng được gọi, nên GET /api/v1/health vẫn chạy khi thiếu cấu hình.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


MIN_SECRET_KEY_LENGTH = 32
DEV_SECRET_PREFIX = "dev-only"


class ConfigurationError(RuntimeError):
    """Thiếu hoặc sai cấu hình cho chức năng đang được gọi."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    secret_key: str | None = None
    database_url: str | None = None

    session_idle_minutes: int = Field(default=30, ge=1)
    session_absolute_hours: int = Field(default=168, ge=1)
    cookie_secure: bool = True
    allowed_origins: str = "http://127.0.0.1:5173"

    login_max_attempts: int = Field(default=5, ge=1)
    login_lock_minutes: int = Field(default=15, ge=1)

    @property
    def allowed_origin_set(self) -> frozenset[str]:
        return frozenset(o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip())

    def require_secret_key(self) -> str:
        if not self.secret_key:
            raise ConfigurationError(
                "Thiếu SECRET_KEY. Đặt biến này trong backend/.env hoặc biến môi trường "
                "(xem backend/.env.example)."
            )
        # Khi cookie Secure bật (bản demo), không cho dùng khóa ngắn hoặc khóa mẫu dev-only (QA-004).
        # Thông báo không in giá trị khóa.
        if self.cookie_secure and (
            len(self.secret_key) < MIN_SECRET_KEY_LENGTH or self.secret_key.startswith(DEV_SECRET_PREFIX)
        ):
            raise ConfigurationError(
                f"SECRET_KEY không đủ mạnh khi COOKIE_SECURE=true: cần ít nhất {MIN_SECRET_KEY_LENGTH} ký tự "
                "và không được bắt đầu bằng 'dev-only'. Tạo khóa mới hoặc đặt COOKIE_SECURE=false khi chạy cục bộ."
            )
        return self.secret_key

    def require_database_url(self) -> str:
        if not self.database_url:
            raise ConfigurationError(
                "Thiếu DATABASE_URL. Đặt biến này trong backend/.env hoặc biến môi trường "
                "(xem backend/.env.example)."
            )
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
