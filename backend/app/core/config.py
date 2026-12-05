"""Cấu hình ứng dụng đọc từ biến môi trường hoặc backend/.env.

Các trường bắt buộc (SECRET_KEY, DATABASE_URL) không kiểm tra lúc import. Việc kiểm tra
diễn ra khi một chức năng cần chúng được gọi, nên GET /api/v1/health vẫn chạy khi thiếu cấu hình.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


MIN_SECRET_KEY_LENGTH = 32
DEV_SECRET_PREFIX = "dev-only"


class ConfigurationError(RuntimeError):
    """Thiếu hoặc sai cấu hình cho chức năng đang được gọi."""


def check_secret_key_strength(secret_key: str, *, cookie_secure: bool) -> None:
    """Dùng chung cho lúc khởi động và require_secret_key (QA-004, QA-103).

    Khi cookie Secure bật, từ chối khóa ngắn hơn MIN_SECRET_KEY_LENGTH hoặc có tiền tố dev-only.
    Thông báo không in giá trị khóa.
    """
    if not cookie_secure:
        return
    if len(secret_key) < MIN_SECRET_KEY_LENGTH or secret_key.startswith(DEV_SECRET_PREFIX):
        raise ConfigurationError(
            f"SECRET_KEY không đủ mạnh khi COOKIE_SECURE=true: cần ít nhất {MIN_SECRET_KEY_LENGTH} ký tự "
            "và không được bắt đầu bằng 'dev-only'. Tạo khóa mới hoặc đặt COOKIE_SECURE=false khi chạy cục bộ."
        )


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

    # Số lần băm mật khẩu (Argon2id) chạy đồng thời trong MỘT tiến trình uvicorn. Mỗi lần băm giữ
    # khoảng 64 MiB, nên đỉnh bộ nhớ của container xấp xỉ WEB_CONCURRENCY × giá trị này × 64 MiB.
    # Yêu cầu đăng nhập đang chờ giữ chỗ này trước khi mở kết nối cơ sở dữ liệu (xem api/deps.py).
    login_hash_concurrency: int = Field(default=1, ge=1)

    # Khóa Twelve Data (T11-2). Chỉ đọc từ môi trường phía server, không bao giờ nhận từ thân yêu cầu.
    # Trống thì POST /admin/price-sync trả 503 price_provider_not_configured; khởi động không yêu cầu khóa này.
    twelve_data_api_key: SecretStr = SecretStr("")

    # SMTP cho thông báo email (V2B3 · E5). Trống thì không gửi email; thông báo trong app vẫn ghi. Demo dùng Mailpit
    # (deploy/compose.mail.yaml) qua smtp://mailpit:1025. Không có tên người dùng hay mật khẩu trong URL; SMTP có xác thực chưa được hỗ trợ.
    smtp_url: str = Field(default="", validation_alias="IPRM_SMTP_URL")
    smtp_from: str = Field(default="iprm-demo@localhost", validation_alias="IPRM_SMTP_FROM")

    # Báo cáo định kỳ (V2B4 · E6). Tệp báo cáo nằm trong volume riêng, KHÔNG được Nginx phục vụ trực tiếp;
    # tải về đi qua API có kiểm quyền sở hữu.
    report_dir: str = Field(default="/data/reports", validation_alias=AliasChoices("IPRM_REPORT_DIR", "report_dir"))

    # Trợ lý AI (V2B4 · E9). Mặc định là nhà cung cấp giả lập; khóa Anthropic chỉ đọc phía server.
    ai_provider: str = Field(default="stub", validation_alias=AliasChoices("IPRM_AI_PROVIDER", "ai_provider"))
    ai_model: str = Field(default="claude-opus-5-5", validation_alias=AliasChoices("IPRM_AI_MODEL", "ai_model"))
    ai_daily_limit: int = Field(default=20, ge=1, validation_alias=AliasChoices("IPRM_AI_DAILY_LIMIT", "ai_daily_limit"))
    anthropic_api_key: SecretStr = SecretStr("")

    @property
    def allowed_origin_set(self) -> frozenset[str]:
        return frozenset(o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip())

    def require_secret_key(self) -> str:
        if not self.secret_key:
            raise ConfigurationError(
                "Thiếu SECRET_KEY. Đặt biến này trong backend/.env hoặc biến môi trường "
                "(xem backend/.env.example)."
            )
        check_secret_key_strength(self.secret_key, cookie_secure=self.cookie_secure)
        return self.secret_key

    def require_database_url(self) -> str:
        if not self.database_url:
            raise ConfigurationError(
                "Thiếu DATABASE_URL. Đặt biến này trong backend/.env hoặc biến môi trường "
                "(xem backend/.env.example)."
            )
        return self.database_url


def check_startup_configuration(settings: Settings) -> None:
    """Kiểm tra cấu hình lúc khởi động (QA-103, QA-204). Thông báo không in giá trị nào.

    - Có DATABASE_URL mà thiếu SECRET_KEY: từ chối, vì mọi đăng nhập sẽ lỗi muộn.
    - Có SECRET_KEY: áp quy tắc độ mạnh khi cookie Secure bật.
    - Thiếu cả hai: không lỗi, chỉ chạy /health (D20).
    """
    if settings.database_url and not settings.secret_key:
        raise ConfigurationError(
            "Thiếu SECRET_KEY trong khi đã đặt DATABASE_URL. Đặt SECRET_KEY trong backend/.env "
            "hoặc biến môi trường rồi khởi động lại (xem backend/.env.example)."
        )
    if settings.secret_key:
        check_secret_key_strength(settings.secret_key, cookie_secure=settings.cookie_secure)


@lru_cache
def get_settings() -> Settings:
    return Settings()
