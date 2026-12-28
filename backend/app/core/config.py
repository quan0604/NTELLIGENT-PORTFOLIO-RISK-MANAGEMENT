"""Cấu hình ứng dụng đọc từ biến môi trường hoặc backend/.env.

Các trường bắt buộc (SECRET_KEY, DATABASE_URL) không kiểm tra lúc import. Việc kiểm tra
diễn ra khi một chức năng cần chúng được gọi, nên GET /api/v1/health vẫn chạy khi thiếu cấu hình.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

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

    google_client_id: str = Field(default="", validation_alias=AliasChoices("IPRM_GOOGLE_CLIENT_ID", "google_client_id"))
    google_client_secret: SecretStr = Field(default=SecretStr(""), validation_alias=AliasChoices("IPRM_GOOGLE_CLIENT_SECRET", "google_client_secret"))
    public_base_url: str = Field(default="https://localhost:9443", validation_alias=AliasChoices("IPRM_PUBLIC_BASE_URL", "public_base_url"))

    secret_key: str | None = None
    database_url: str | None = None

    session_idle_minutes: int = Field(default=30, ge=1)
    session_absolute_hours: int = Field(default=168, ge=1)
    cookie_secure: bool = True
    allowed_origins: str = "http://127.0.0.1:5173"

    # SEC-02: chỉ nhận X-Request-ID từ ingress khi backend nằm sau proxy tin cậy (edge). Giá trị vẫn phải
    # khớp allowlist trong core/request_id.py. Mặc định tắt cho lượt chạy trực tiếp/không qua proxy.
    trust_request_id_header: bool = Field(
        default=False,
        validation_alias=AliasChoices("IPRM_TRUST_REQUEST_ID_HEADER", "trust_request_id_header"),
    )

    login_max_attempts: int = Field(default=5, ge=1)
    login_lock_minutes: int = Field(default=15, ge=1)
    password_reset_expire_minutes: int = Field(default=15, ge=1)
    password_reset_max_requests: int = Field(default=3, ge=1)

    # Số lần băm mật khẩu (Argon2id) chạy đồng thời trong MỘT tiến trình uvicorn. Mỗi lần băm giữ
    # khoảng 64 MiB, nên đỉnh bộ nhớ của container xấp xỉ WEB_CONCURRENCY × giá trị này × 64 MiB.
    # Yêu cầu đăng nhập đang chờ giữ chỗ này trước khi mở kết nối cơ sở dữ liệu (xem api/deps.py).
    login_hash_concurrency: int = Field(default=1, ge=1)

    # Khóa Twelve Data (T11-2). Chỉ đọc từ môi trường phía server, không bao giờ nhận từ thân yêu cầu.
    # Trống thì POST /admin/price-sync trả 503 price_provider_not_configured; khởi động không yêu cầu khóa này.
    twelve_data_api_key: SecretStr = SecretStr("")

    # SMTP cho thông báo email (V2B3 · E5). Trống thì không gửi email; thông báo trong app vẫn ghi. Demo dùng Mailpit
    # (deploy/compose.mail.yaml) qua smtp://mailpit:1025. Không có tên người dùng hay mật khẩu trong URL.
    smtp_url: str = Field(default="", validation_alias=AliasChoices("IPRM_SMTP_URL", "smtp_url"))
    smtp_from: str = Field(default="iprm-demo@localhost", validation_alias=AliasChoices("IPRM_SMTP_FROM", "smtp_from"))
    # SMTP có xác thực (v3 Task 24). Thông tin xác thực chỉ đọc từ môi trường phía server. Chỉ dùng khi bật STARTTLS;
    # mailer từ chối gửi thông tin xác thực qua kết nối chưa mã hóa.
    smtp_user: str = Field(default="", validation_alias=AliasChoices("IPRM_SMTP_USER", "smtp_user"))
    smtp_password: SecretStr = Field(
        default=SecretStr(""), validation_alias=AliasChoices("IPRM_SMTP_PASSWORD", "smtp_password")
    )
    smtp_starttls: bool = Field(default=False, validation_alias=AliasChoices("IPRM_SMTP_STARTTLS", "smtp_starttls"))

    # Xác thực email khi đăng ký. Mặc định tắt để giữ nguyên test cũ và dev không có Mailpit;
    # bật true kèm IPRM_SMTP_URL khi chạy luồng xác thực thật trên local/production.
    email_verification_required: bool = Field(
        default=False,
        validation_alias=AliasChoices("IPRM_EMAIL_VERIFICATION_REQUIRED", "email_verification_required"),
    )
    email_verification_ttl_hours: int = Field(
        default=24,
        ge=1,
        le=168,
        validation_alias=AliasChoices("IPRM_EMAIL_VERIFICATION_TTL_HOURS", "email_verification_ttl_hours"),
    )
    email_verification_resend_cooldown_seconds: int = Field(
        default=60,
        ge=10,
        le=3600,
        validation_alias=AliasChoices(
            "IPRM_EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS",
            "email_verification_resend_cooldown_seconds",
        ),
    )

    # Đặt lại mật khẩu qua email (quên mật khẩu)
    password_reset_ttl_minutes: int = Field(
        default=30,
        ge=5,
        le=1440,
        validation_alias=AliasChoices("IPRM_PASSWORD_RESET_TTL_MINUTES", "password_reset_ttl_minutes"),
    )
    password_reset_cooldown_seconds: int = Field(
        default=60,
        ge=10,
        le=3600,
        validation_alias=AliasChoices(
            "IPRM_PASSWORD_RESET_COOLDOWN_SECONDS",
            "password_reset_cooldown_seconds",
        ),
    )

    # Xác thực bằng số điện thoại Việt Nam và chuyển phát SMS (eSMS).
    phone_auth_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("IPRM_PHONE_AUTH_ENABLED", "phone_auth_enabled"),
    )
    sms_provider: Literal["disabled", "esms", "textbee", "fake"] = Field(
        default="disabled",
        validation_alias=AliasChoices("IPRM_SMS_PROVIDER", "sms_provider"),
    )
    sms_allow_fake: bool = Field(
        default=False,
        validation_alias=AliasChoices("IPRM_SMS_ALLOW_FAKE", "sms_allow_fake"),
    )
    esms_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("IPRM_ESMS_API_KEY", "esms_api_key"),
    )
    esms_secret_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("IPRM_ESMS_SECRET_KEY", "esms_secret_key"),
    )
    esms_brandname: str = Field(
        default="",
        validation_alias=AliasChoices("IPRM_ESMS_BRANDNAME", "esms_brandname"),
    )
    esms_sms_type: str = Field(
        default="2",
        validation_alias=AliasChoices("IPRM_ESMS_SMS_TYPE", "esms_sms_type"),
    )
    esms_base_url: str = Field(
        default="https://rest.esms.vn",
        validation_alias=AliasChoices("IPRM_ESMS_BASE_URL", "esms_base_url"),
    )
    esms_timeout_seconds: float = Field(
        default=10.0,
        ge=1.0,
        le=30.0,
        validation_alias=AliasChoices("IPRM_ESMS_TIMEOUT_SECONDS", "esms_timeout_seconds"),
    )
    esms_registration_template: str = Field(
        default="IPRM: Ma xac minh dang ky cua ban la {code}. Hieu luc 5 phut.",
        validation_alias=AliasChoices("IPRM_ESMS_REGISTRATION_TEMPLATE", "esms_registration_template"),
    )
    esms_reset_template: str = Field(
        default="IPRM: Ma khoi phuc mat khau cua ban la {code}. Hieu luc 5 phut.",
        validation_alias=AliasChoices("IPRM_ESMS_RESET_TEMPLATE", "esms_reset_template"),
    )
    textbee_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("IPRM_TEXTBEE_API_KEY", "textbee_api_key"),
    )
    textbee_device_id: str = Field(
        default="",
        validation_alias=AliasChoices("IPRM_TEXTBEE_DEVICE_ID", "textbee_device_id"),
    )
    textbee_base_url: str = Field(
        default="https://api.textbee.dev",
        validation_alias=AliasChoices("IPRM_TEXTBEE_BASE_URL", "textbee_base_url"),
    )
    textbee_timeout_seconds: float = Field(
        default=10.0,
        ge=1.0,
        le=30.0,
        validation_alias=AliasChoices("IPRM_TEXTBEE_TIMEOUT_SECONDS", "textbee_timeout_seconds"),
    )
    phone_otp_ttl_seconds: int = Field(
        default=300,
        ge=60,
        le=900,
        validation_alias=AliasChoices("IPRM_PHONE_OTP_TTL_SECONDS", "phone_otp_ttl_seconds"),
    )
    phone_otp_cooldown_seconds: int = Field(
        default=60,
        ge=10,
        le=600,
        validation_alias=AliasChoices("IPRM_PHONE_OTP_COOLDOWN_SECONDS", "phone_otp_cooldown_seconds"),
    )
    phone_otp_max_attempts: int = Field(
        default=5,
        ge=1,
        le=10,
        validation_alias=AliasChoices("IPRM_PHONE_OTP_MAX_ATTEMPTS", "phone_otp_max_attempts"),
    )
    phone_send_limit_per_phone_hour: int = Field(
        default=5,
        ge=1,
        le=100,
        validation_alias=AliasChoices("IPRM_PHONE_SEND_LIMIT_PER_PHONE_HOUR", "phone_send_limit_per_phone_hour"),
    )
    phone_send_limit_per_ip_hour: int = Field(
        default=20,
        ge=1,
        le=500,
        validation_alias=AliasChoices("IPRM_PHONE_SEND_LIMIT_PER_IP_HOUR", "phone_send_limit_per_ip_hour"),
    )
    phone_send_limit_per_email_hour: int = Field(
        default=5,
        ge=1,
        le=100,
        validation_alias=AliasChoices("IPRM_PHONE_SEND_LIMIT_PER_EMAIL_HOUR", "phone_send_limit_per_email_hour"),
    )
    phone_verify_limit_per_phone_hour: int = Field(
        default=15,
        ge=1,
        le=200,
        validation_alias=AliasChoices("IPRM_PHONE_VERIFY_LIMIT_PER_PHONE_HOUR", "phone_verify_limit_per_phone_hour"),
    )
    phone_verify_limit_per_ip_hour: int = Field(
        default=60,
        ge=1,
        le=1000,
        validation_alias=AliasChoices("IPRM_PHONE_VERIFY_LIMIT_PER_IP_HOUR", "phone_verify_limit_per_ip_hour"),
    )

    # Báo cáo định kỳ (V2B4 · E6). Tệp báo cáo nằm trong volume riêng, KHÔNG được Nginx phục vụ trực tiếp;
    # tải về đi qua API có kiểm quyền sở hữu.
    report_dir: str = Field(default="/data/reports", validation_alias=AliasChoices("IPRM_REPORT_DIR", "report_dir"))

    # Trợ lý AI (V2B4 · E9). Mặc định là nhà cung cấp giả lập; khóa Anthropic chỉ đọc phía server.
    ai_provider: str = Field(default="stub", validation_alias=AliasChoices("IPRM_AI_PROVIDER", "ai_provider"))
    ai_model: str = Field(default="claude-opus-5-5", validation_alias=AliasChoices("IPRM_AI_MODEL", "ai_model"))
    ai_daily_limit: int = Field(default=20, ge=1, validation_alias=AliasChoices("IPRM_AI_DAILY_LIMIT", "ai_daily_limit"))
    anthropic_api_key: SecretStr = SecretStr("")

    # AI chat proxy (Luồng 1 · Task 1). Chỉ đọc phía server; trống thì proxy trả trạng thái chưa cấu hình.
    # Khóa API không bao giờ trả ra response hay ghi log.
    ai_chat_url: str = Field(default="", validation_alias=AliasChoices("IPRM_AI_CHAT_URL", "ai_chat_url"))
    ai_chat_api_key: SecretStr = Field(
        default=SecretStr(""), validation_alias=AliasChoices("IPRM_AI_CHAT_API_KEY", "ai_chat_api_key")
    )
    ai_chat_allowed_hosts: str = Field(
        default="*.trycloudflare.com,localhost,127.0.0.1",
        validation_alias=AliasChoices("IPRM_AI_CHAT_ALLOWED_HOSTS", "ai_chat_allowed_hosts"),
    )
    ai_chat_timeout_seconds: int = Field(
        default=60, ge=5, le=300, validation_alias=AliasChoices("IPRM_AI_CHAT_TIMEOUT_SECONDS", "ai_chat_timeout_seconds")
    )
    ai_chat_rate_limit_per_minute: int = Field(
        default=20,
        ge=1,
        le=300,
        validation_alias=AliasChoices("IPRM_AI_CHAT_RATE_LIMIT_PER_MINUTE", "ai_chat_rate_limit_per_minute"),
    )
    ai_chat_protocol_mode: Literal["v1_compat", "v2_structured"] = Field(
        default="v1_compat", validation_alias=AliasChoices("IPRM_AI_CHAT_PROTOCOL_MODE", "ai_chat_protocol_mode")
    )

    # Tiến trình feed (v3 Task 20). Chỉ dữ liệu công khai của Binance; không có khóa API.
    # live: nối WebSocket Binance cho spot và futures, mã mô phỏng vẫn chạy. simulated: toàn bộ mã là giả lập.
    feed_mode: Literal["live", "simulated"] = Field(
        default="live", validation_alias=AliasChoices("IPRM_FEED_MODE", "feed_mode")
    )
    feed_spot_ws: str = Field(
        default="wss://stream.binance.com:9443/stream?streams=",
        validation_alias=AliasChoices("IPRM_FEED_SPOT_WS", "feed_spot_ws"),
    )
    feed_futures_ws: str = Field(
        default="wss://fstream.binance.com/market/stream?streams=",
        validation_alias=AliasChoices("IPRM_FEED_FUTURES_WS", "feed_futures_ws"),
    )
    feed_spot_rest: str = Field(
        default="https://api.binance.com/api/v3/klines",
        validation_alias=AliasChoices("IPRM_FEED_SPOT_REST", "feed_spot_rest"),
    )
    feed_futures_rest: str = Field(
        default="https://fapi.binance.com/fapi/v1/klines",
        validation_alias=AliasChoices("IPRM_FEED_FUTURES_REST", "feed_futures_rest"),
    )
    feed_stale_seconds: int = Field(
        default=15, ge=1, validation_alias=AliasChoices("IPRM_FEED_STALE_SECONDS", "feed_stale_seconds")
    )

    # Cờ thử nghiệm FX Twelve Data & Lịch kinh tế USD (mặc định tắt — T0).
    # Khóa FX dùng biến riêng IPRM_TWELVE_DATA_FX_API_KEY để không xung đột TWELVE_DATA_API_KEY của cổ phiếu V2.
    eurusd_live: bool = Field(
        default=False, validation_alias=AliasChoices("IPRM_EURUSD_LIVE", "eurusd_live")
    )
    twelvedata_live_symbols: str = Field(
        default="",
        validation_alias=AliasChoices("IPRM_TWELVEDATA_LIVE_SYMBOLS", "twelvedata_live_symbols"),
    )

    def effective_twelvedata_symbols(self) -> tuple[str, ...]:
        """Trả danh sách mã IPRM bật Twelve Data realtime (chuẩn hóa, lọc hợp lệ, tối đa 8 slot Free)."""
        from app.feed.twelvedata_fx import TWELVEDATA_MAX_FREE_WS_SYMBOLS, TWELVEDATA_SYMBOL_MAP

        ordered: list[str] = []
        if self.eurusd_live:
            ordered.append("EURUSD")
        for raw in (self.twelvedata_live_symbols or "").split(","):
            sym = raw.strip().upper()
            if sym and sym in TWELVEDATA_SYMBOL_MAP and sym not in ordered:
                ordered.append(sym)
                if len(ordered) >= TWELVEDATA_MAX_FREE_WS_SYMBOLS:
                    break
        return tuple(ordered[:TWELVEDATA_MAX_FREE_WS_SYMBOLS])
    twelve_data_fx_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("IPRM_TWELVE_DATA_FX_API_KEY", "twelve_data_fx_api_key"),
    )
    twelve_data_rest_url: str = Field(
        default="https://api.twelvedata.com",
        validation_alias=AliasChoices("IPRM_TWELVE_DATA_REST_URL", "twelve_data_rest_url"),
    )
    twelve_data_ws_url: str = Field(
        default="wss://ws.twelvedata.com/v1/quotes/price",
        validation_alias=AliasChoices("IPRM_TWELVE_DATA_WS_URL", "twelve_data_ws_url"),
    )
    # Nhịp chốt nến M1 qua REST (giây). Mặc định 600s (10 phút) -> ~144 credit/ngày (18% trần 800/ngày gói Basic).
    fx_rest_reconcile_seconds: float = Field(
        default=600.0,
        ge=1.0,
        validation_alias=AliasChoices("IPRM_FX_REST_RECONCILE_SECONDS", "fx_rest_reconcile_seconds"),
    )
    usd_calendar_live: bool = Field(
        default=False, validation_alias=AliasChoices("IPRM_USD_CALENDAR_LIVE", "usd_calendar_live")
    )
    usd_calendar_provider: Literal["trading_economics", "fred"] = Field(
        default="trading_economics",
        validation_alias=AliasChoices("IPRM_USD_CALENDAR_PROVIDER", "usd_calendar_provider"),
    )
    fred_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("IPRM_FRED_API_KEY", "fred_api_key"),
    )
    fred_base_url: str = Field(
        default="https://api.stlouisfed.org/fred",
        validation_alias=AliasChoices("IPRM_FRED_BASE_URL", "fred_base_url"),
    )
    fred_poll_seconds: float = Field(
        default=1800.0,
        ge=1.0,
        validation_alias=AliasChoices("IPRM_FRED_POLL_SECONDS", "fred_poll_seconds"),
    )
    trading_economics_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("IPRM_TRADING_ECONOMICS_API_KEY", "trading_economics_api_key"),
    )
    trading_economics_base_url: str = Field(
        default="https://api.tradingeconomics.com",
        validation_alias=AliasChoices("IPRM_TRADING_ECONOMICS_BASE_URL", "trading_economics_base_url"),
    )
    trading_economics_ws_url: str = Field(
        default="wss://stream.tradingeconomics.com/",
        validation_alias=AliasChoices("IPRM_TRADING_ECONOMICS_WS_URL", "trading_economics_ws_url"),
    )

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
