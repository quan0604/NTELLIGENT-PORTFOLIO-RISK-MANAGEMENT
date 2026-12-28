"""Mô hình SQLAlchemy cho 7 bảng theo docs/tv2/erd.md, khớp chuỗi migration:
- Revision 0001: users, sessions, risk_profiles, portfolios, audit_logs.
- Revision 0002 (T08): assets, transactions.
- Revision 0003 (T06): price_sync_runs, price_history.
- Revision 0006 (T26): exchanges, trading_calendars, fee_schedules, fx_rates và cột mới của bảng trên.
Migration phải khớp với các mô hình này (test compare_metadata kiểm tra).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

_TZ = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
        CheckConstraint("failed_login_count >= 0", name="ck_users_failed_login_count_nonneg"),
        CheckConstraint("(phone_e164 IS NULL) = (phone_verified_at IS NULL)", name="ck_users_phone_verified_pair"),
        CheckConstraint(r"phone_e164 IS NULL OR phone_e164 ~ '^\+84[0-9]{9}$'", name="ck_users_phone_e164_vn"),
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
        Index("uq_users_google_sub", "google_sub", unique=True, postgresql_where=text("google_sub IS NOT NULL")),
        Index("uq_users_phone_e164", "phone_e164", unique=True, postgresql_where=text("phone_e164 IS NOT NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    google_sub: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_e164: Mapped[str | None] = mapped_column(String(16), nullable=True)
    phone_verified_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="user", server_default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    assistant_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    assistant_enabled_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    notify_email: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    notify_in_app: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class UserSession(Base):
    """Phiên đăng nhập. Chỉ lưu SHA-256 của mã phiên, không có cột CSRF (CSRF suy ra từ HMAC)."""

    __tablename__ = "sessions"
    __table_args__ = (
        Index("ix_sessions_user_id", "user_id"),
        Index("ix_sessions_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)


class EmailVerificationToken(Base):
    """Single-use email verification token; only its SHA-256 digest is stored."""

    __tablename__ = "email_verification_tokens"
    __table_args__ = (Index("ix_email_verification_tokens_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class PasswordResetToken(Base):
    """Token đặt lại mật khẩu một lần; chỉ lưu SHA-256 hex (64 ký tự)."""

    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        Index("ix_password_reset_tokens_user_id", "user_id"),
        Index("ix_password_reset_tokens_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class RiskProfile(Base):
    __tablename__ = "risk_profiles"
    __table_args__ = (
        CheckConstraint(
            "goal IN ('capital_preservation', 'income', 'balanced_growth', 'growth')",
            name="ck_risk_profiles_goal",
        ),
        CheckConstraint("horizon_years BETWEEN 1 AND 50", name="ck_risk_profiles_horizon"),
        CheckConstraint(
            "volatility_tolerance IN ('low', 'medium', 'high')", name="ck_risk_profiles_volatility"
        ),
        CheckConstraint(
            "loss_tolerance_pct BETWEEN 0 AND 100", name="ck_risk_profiles_loss_tolerance"
        ),
        CheckConstraint("liquidity_need IN ('low', 'medium', 'high')", name="ck_risk_profiles_liquidity"),
        CheckConstraint(
            "investment_style IN ('passive', 'mixed', 'active')", name="ck_risk_profiles_style"
        ),
        CheckConstraint(
            "risk_category IN ('conservative', 'balanced', 'aggressive')",
            name="ck_risk_profiles_category",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    goal: Mapped[str] = mapped_column(String(32), nullable=False)
    horizon_years: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    volatility_tolerance: Mapped[str] = mapped_column(String(8), nullable=False)
    loss_tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    liquidity_need: Mapped[str] = mapped_column(String(8), nullable=False)
    investment_style: Mapped[str] = mapped_column(String(16), nullable=False)
    risk_category: Mapped[str] = mapped_column(String(16), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)


class Portfolio(Base):
    __tablename__ = "portfolios"
    __table_args__ = (
        CheckConstraint("base_currency IN ('USD', 'VND')", name="ck_portfolios_base_currency"),
        CheckConstraint("kind IN ('real', 'paper')", name="ck_portfolios_kind"),
        CheckConstraint("last_sequence >= 0", name="ck_portfolios_last_sequence_nonneg"),
        Index("uq_portfolios_user_lower_name", "user_id", text("lower(name)"), unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    base_currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD", server_default="USD")
    last_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="real", server_default="real")
    paper_group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paper_groups.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_actor_user_id", "actor_user_id"),
        Index("ix_audit_logs_occurred_at", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    entity_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    request_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class Asset(Base):
    """Danh mục mã dùng chung (ERD assets). Không thuộc người dùng. Nạp bằng lệnh seed-assets."""

    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("symbol", "exchange", name="uq_assets_symbol_exchange"),
        CheckConstraint("symbol = upper(symbol)", name="ck_assets_symbol_upper"),
        CheckConstraint("asset_type IN ('stock', 'etf', 'gold_etf', 'index')", name="ck_assets_asset_type"),
        CheckConstraint("currency IN ('USD', 'VND')", name="ck_assets_currency"),
        CheckConstraint("lot_size > 0", name="ck_assets_lot_size_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    asset_type: Mapped[str] = mapped_column(Text, nullable=False)
    sector: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD", server_default="USD")
    exchange: Mapped[str] = mapped_column(Text, ForeignKey("exchanges.mic", ondelete="RESTRICT"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    lot_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    tick_rule_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class Transaction(Base):
    """Sổ giao dịch, chỉ thêm (ERD transactions). Số dư không lưu ở đây: engine tính lại từ sổ."""

    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "sequence", name="uq_transactions_portfolio_sequence"),
        Index(
            "uq_transactions_portfolio_idempotency",
            "portfolio_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_transactions_portfolio_trade_date_sequence", "portfolio_id", "trade_date", "sequence"),
        CheckConstraint("sequence >= 1", name="ck_transactions_sequence_positive"),
        CheckConstraint(
            "type IN ('deposit', 'withdrawal', 'buy', 'sell', 'fee', 'dividend', 'stock_dividend', 'fx_exchange')",
            name="ck_transactions_type",
        ),
        CheckConstraint("currency IN ('USD', 'VND')", name="ck_transactions_currency"),
        CheckConstraint("source IN ('manual', 'import', 'paper')", name="ck_transactions_source"),
        CheckConstraint("tax >= 0", name="ck_transactions_tax_nonneg"),
        CheckConstraint(
            "fx_to_currency IS NULL OR fx_to_currency IN ('USD', 'VND')", name="ck_transactions_fx_to_currency"
        ),
        CheckConstraint(
            "idempotency_key IS NULL OR idempotency_key ~ '^[A-Za-z0-9_-]{8,64}$'",
            name="ck_transactions_idempotency_key",
        ),
        CheckConstraint(
            "request_fingerprint IS NULL OR request_fingerprint ~ '^[0-9a-f]{64}$'",
            name="ck_transactions_request_fingerprint",
        ),
        CheckConstraint(
            "(type IN ('deposit', 'withdrawal', 'fee') AND amount > 0 AND asset_id IS NULL "
            "AND quantity IS NULL AND price IS NULL AND fee = 0 AND tax = 0 "
            "AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
            "OR (type IN ('buy', 'sell') AND asset_id IS NOT NULL AND quantity > 0 AND price > 0 "
            "AND fee >= 0 AND amount IS NULL AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
            "OR (type = 'dividend' AND amount > 0 AND quantity IS NULL AND price IS NULL AND fee = 0 AND tax = 0 "
            "AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
            "OR (type = 'stock_dividend' AND asset_id IS NOT NULL AND quantity > 0 AND price IS NULL "
            "AND amount IS NULL AND fee = 0 AND tax = 0 AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
            "OR (type = 'fx_exchange' AND amount > 0 AND asset_id IS NULL AND quantity IS NULL AND price IS NULL "
            "AND fee >= 0 AND tax = 0 AND fx_rate > 0 AND fx_to_currency IS NOT NULL AND fx_to_amount > 0 "
            "AND fx_to_currency <> currency)",
            name="ck_transactions_type_rules",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    asset_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    fee: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False, default=Decimal("0"), server_default="0")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_fingerprint: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD", server_default="USD")
    fx_rate: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    tax: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False, default=Decimal("0"), server_default="0")
    fx_to_currency: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    fx_to_amount: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("import_batches.id", ondelete="SET NULL", name="fk_transactions_import_batch_id"),
        nullable=True,
    )
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual", server_default="manual")


class PriceSyncRun(Base):
    """Một lượt nạp giá (ERD `price_sync_runs`, T06). Lưu số đếm, danh sách mã/ngày thiếu và lỗi gần nhất."""

    __tablename__ = "price_sync_runs"
    __table_args__ = (
        CheckConstraint("trigger IN ('manual_csv', 'manual_api', 'scheduled')", name="ck_price_sync_runs_trigger"),
        CheckConstraint(
            "status IN ('running', 'success', 'partial', 'failed')", name="ck_price_sync_runs_status"
        ),
        CheckConstraint(
            "symbols_requested >= 0 AND records_upserted >= 0 AND records_rejected >= 0",
            name="ck_price_sync_runs_counts_nonneg",
        ),
        CheckConstraint(
            "(requested_start IS NULL) = (requested_end IS NULL) "
            "AND (requested_start IS NULL OR requested_start <= requested_end)",
            name="ck_price_sync_runs_requested_pair",
        ),
        CheckConstraint(
            "trigger <> 'manual_csv' OR requested_start IS NULL",
            name="ck_price_sync_runs_csv_no_window",
        ),
        # Chỉ một lượt đang chạy tại một thời điểm (0004). Vi phạm là IntegrityError, API trả 409.
        Index(
            "uq_price_sync_runs_one_running",
            "status",
            unique=True,
            postgresql_where=text("status = 'running'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    # Khoảng yêu cầu (0004). Cùng có hoặc cùng null. Null khi nạp CSV hoặc khi người gọi dùng khoảng mặc định.
    requested_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    requested_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    symbols_requested: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    records_upserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    records_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    missing: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class PriceHistory(Base):
    """Giá đóng cửa theo phiên XNYS (ERD `price_history`, T06). Khóa logic là (asset_id, session_date)."""

    __tablename__ = "price_history"
    __table_args__ = (
        UniqueConstraint("asset_id", "session_date", name="uq_price_history_asset_session"),
        CheckConstraint("close > 0", name="ck_price_history_close_positive"),
        CheckConstraint("source IN ('csv', 'twelvedata', 'fixture')", name="ck_price_history_source"),
        CheckConstraint("source <> 'fixture' OR is_simulated", name="ck_price_history_fixture_simulated"),
        CheckConstraint("currency IN ('USD', 'VND')", name="ck_price_history_currency"),
        CheckConstraint(
            "(open IS NULL OR open > 0) AND (high IS NULL OR high > 0) AND (low IS NULL OR low > 0)",
            name="ck_price_history_ohlc_positive",
        ),
        CheckConstraint("high IS NULL OR low IS NULL OR high >= low", name="ck_price_history_high_low"),
        CheckConstraint("volume IS NULL OR volume >= 0", name="ck_price_history_volume_nonneg"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    sync_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("price_sync_runs.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD", server_default="USD")
    open: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    high: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    low: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class PriceRuleSet(Base):
    """Quy tắc giá có hiệu lực (V2-T31, migration 0010). Theo sàn, loại tài sản và loại phiên, không hard-code.

    Mỗi dòng là một quy tắc từ `effective_from` (gồm) đến `effective_to` (không gồm; NULL là chưa hết hạn). Các vùng
    bước giá nằm ở `price_tick_bands`. `source_ref` ghi điều khoản nguồn.
    """

    __tablename__ = "price_rule_sets"
    __table_args__ = (
        UniqueConstraint("exchange_mic", "asset_type", "session_kind", "effective_from",
                         name="uq_price_rule_sets_scope_from"),
        CheckConstraint("asset_type IN ('stock', 'etf')", name="ck_price_rule_sets_asset_type"),
        CheckConstraint("session_kind IN ('regular')", name="ck_price_rule_sets_session_kind"),
        CheckConstraint("lot_size > 0", name="ck_price_rule_sets_lot_size_positive"),
        CheckConstraint("band_pct > 0 AND band_pct < 1", name="ck_price_rule_sets_band_pct_range"),
        CheckConstraint("effective_to IS NULL OR effective_to > effective_from",
                        name="ck_price_rule_sets_effective_order"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    exchange_mic: Mapped[str] = mapped_column(Text, ForeignKey("exchanges.mic", ondelete="RESTRICT"), nullable=False)
    asset_type: Mapped[str] = mapped_column(Text, nullable=False)
    session_kind: Mapped[str] = mapped_column(Text, nullable=False, default="regular", server_default="regular")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    lot_size: Mapped[int] = mapped_column(Integer, nullable=False)
    band_pct: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    source_ref: Mapped[str] = mapped_column(Text, nullable=False)


class PriceTickBand(Base):
    """Vùng bước giá của một quy tắc: từ `min_price` (gồm) dùng bước `tick` (V2-T31, migration 0010)."""

    __tablename__ = "price_tick_bands"
    __table_args__ = (
        UniqueConstraint("rule_set_id", "min_price", name="uq_price_tick_bands_rule_min"),
        CheckConstraint("min_price >= 0", name="ck_price_tick_bands_min_nonnegative"),
        CheckConstraint("tick > 0", name="ck_price_tick_bands_tick_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    rule_set_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("price_rule_sets.id", ondelete="CASCADE"), nullable=False
    )
    min_price: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    tick: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)


class Exchange(Base):
    """Sàn niêm yết (T26, migration 0006). Khóa là MIC theo ISO 10383: XSTC = HOSE, HSTC = HNX/UPCoM."""

    __tablename__ = "exchanges"
    __table_args__ = (
        CheckConstraint("is_legacy_placeholder OR mic = upper(mic)", name="ck_exchanges_mic_upper"),
        CheckConstraint("currency IN ('USD', 'VND')", name="ck_exchanges_currency"),
        CheckConstraint("default_lot_size > 0", name="ck_exchanges_lot_size_positive"),
    )

    mic: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    country: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    timezone: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    calendar_id: Mapped[str] = mapped_column(Text, nullable=False)
    close_time: Mapped[time] = mapped_column(Time, nullable=False)
    default_lot_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    is_legacy_placeholder: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")


class TradingCalendar(Base):
    """Ngày phiên theo lịch (T26). Khóa là (calendar_id, session_date)."""

    __tablename__ = "trading_calendars"

    calendar_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_date: Mapped[date] = mapped_column(Date, primary_key=True)
    is_half_day: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")


class FeeSchedule(Base):
    """Biểu phí theo sàn và công ty chứng khoán, có hiệu lực theo ngày (T26)."""

    __tablename__ = "fee_schedules"
    __table_args__ = (
        UniqueConstraint("exchange_mic", "broker_code", "effective_from", name="uq_fee_schedules_effective"),
        CheckConstraint("buy_fee_rate >= 0 AND sell_fee_rate >= 0", name="ck_fee_schedules_rates_nonneg"),
        CheckConstraint("min_fee >= 0 AND sell_tax_rate >= 0", name="ck_fee_schedules_amounts_nonneg"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    exchange_mic: Mapped[str] = mapped_column(Text, ForeignKey("exchanges.mic", ondelete="RESTRICT"), nullable=False)
    broker_code: Mapped[str] = mapped_column(Text, nullable=False)
    buy_fee_rate: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    sell_fee_rate: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    min_fee: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False, default=Decimal("0"), server_default="0")
    sell_tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(12, 8), nullable=False, default=Decimal("0"), server_default="0"
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


class FxRate(Base):
    """Tỷ giá cuối ngày, chỉ lưu một chiều gốc (T26). `rate` là số quote cho 1 base."""

    __tablename__ = "fx_rates"
    __table_args__ = (
        CheckConstraint("base <> quote", name="ck_fx_rates_distinct"),
        CheckConstraint("base IN ('USD', 'VND') AND quote IN ('USD', 'VND')", name="ck_fx_rates_currency"),
        CheckConstraint("rate > 0", name="ck_fx_rates_rate_positive"),
        CheckConstraint("source <> 'fixture' OR is_simulated", name="ck_fx_rates_fixture_simulated"),
    )

    base: Mapped[str] = mapped_column(CHAR(3), primary_key=True)
    quote: Mapped[str] = mapped_column(CHAR(3), primary_key=True)
    rate_date: Mapped[date] = mapped_column(Date, primary_key=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="fixture", server_default="fixture")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


class LoginAttempt(Base):
    """Bộ đếm đăng nhập sai cho email chưa đăng ký và tài khoản bị vô hiệu hóa.

    Khóa chính là HMAC-SHA256(SECRET_KEY, email chuẩn hóa) nên không lưu email dạng rõ.
    Tài khoản có thật đang hoạt động vẫn dùng users.failed_login_count và users.locked_until.
    """

    __tablename__ = "login_attempts"
    __table_args__ = (
        CheckConstraint("failed_count >= 0", name="ck_login_attempts_failed_count_nonneg"),
        Index("ix_login_attempts_updated_at", "updated_at"),
    )

    key_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class ImportTemplate(Base):
    """Mẫu nhập sao kê (V2B2 · E3, migration 0007). owner_user_id NULL là mẫu hệ thống."""

    __tablename__ = "import_templates"
    __table_args__ = (
        CheckConstraint("file_kind IN ('csv', 'xlsx')", name="ck_import_templates_file_kind"),
        CheckConstraint("decimal_sep IN ('.', ',')", name="ck_import_templates_decimal_sep"),
        CheckConstraint("code = upper(code)", name="ck_import_templates_code_upper"),
        Index("uq_import_templates_system_code", "code", unique=True, postgresql_where=text("owner_user_id IS NULL")),
        Index(
            "uq_import_templates_owner_code",
            "owner_user_id",
            "code",
            unique=True,
            postgresql_where=text("owner_user_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    file_kind: Mapped[str] = mapped_column(Text, nullable=False)
    column_map: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    date_format: Mapped[str] = mapped_column(Text, nullable=False)
    decimal_sep: Mapped[str] = mapped_column(CHAR(1), nullable=False, default=".", server_default=".")
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class ImportBatch(Base):
    """Một lần tải lên sao kê của một danh mục (V2B2 · E3). Không lưu tệp gốc, chỉ lưu tên đã làm sạch."""

    __tablename__ = "import_batches"
    __table_args__ = (
        CheckConstraint("status IN ('preview', 'committed', 'failed')", name="ck_import_batches_status"),
        CheckConstraint("rows_total >= 0 AND rows_ok >= 0 AND rows_error >= 0", name="ck_import_batches_rows_nonneg"),
        CheckConstraint("rows_ok + rows_error <= rows_total", name="ck_import_batches_rows_sum"),
        CheckConstraint("file_sha256 ~ '^[0-9a-f]{64}$'", name="ck_import_batches_sha256"),
        CheckConstraint("file_name IS NULL OR char_length(file_name) <= 120", name="ck_import_batches_file_name_len"),
        CheckConstraint("(status = 'committed') = (committed_at IS NOT NULL)", name="ck_import_batches_committed_at"),
        Index("ix_import_batches_portfolio_created", "portfolio_id", "created_at"),
        Index("ix_import_batches_portfolio_sha256", "portfolio_id", "file_sha256"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=False
    )
    template_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("import_templates.id", ondelete="RESTRICT"), nullable=False
    )
    file_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    rows_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    rows_ok: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    rows_error: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list, server_default="[]")
    staged_rows: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    committed_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)


class Watchlist(Base):
    """Danh sách theo dõi của một người dùng (V2B2 · E7). Tối đa 10 danh sách, 100 mã mỗi danh sách (dịch vụ kiểm)."""

    __tablename__ = "watchlists"
    __table_args__ = (
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_watchlists_name_nonblank"),
        Index("uq_watchlists_user_lower_name", "user_id", text("lower(name)"), unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class WatchlistItem(Base):
    """Mã trong danh sách theo dõi (V2B2 · E7). Khóa là (watchlist_id, asset_id)."""

    __tablename__ = "watchlist_items"
    __table_args__ = (Index("ix_watchlist_items_asset_id", "asset_id"),)

    watchlist_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("watchlists.id", ondelete="CASCADE"), primary_key=True)
    asset_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class Benchmark(Base):
    """Chỉ số so sánh (V2B2 · E4). Mỗi chỉ số trỏ tới một tài sản loại index trong `assets`."""

    __tablename__ = "benchmarks"
    __table_args__ = (
        UniqueConstraint("code", name="uq_benchmarks_code"),
        UniqueConstraint("asset_id", name="uq_benchmarks_asset_id"),
        CheckConstraint("code IN ('VNINDEX', 'VN30', 'SPX')", name="ck_benchmarks_code"),
        CheckConstraint("currency IN ('USD', 'VND')", name="ck_benchmarks_currency"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    asset_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)


class AlertRule(Base):
    """Quy tắc cảnh báo của một người dùng (V2B3 · E5). Đánh giá do T31 thực hiện, chưa có trong bản này."""

    __tablename__ = "alert_rules"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('weight_above', 'drawdown_below', 'price_change', 'missing_price', 'sync_failed', "
            "'price_above_sma', 'price_below_sma', 'rsi_above', 'rsi_below')",
            name="ck_alert_rules_kind",
        ),
        CheckConstraint("cardinality(channels) >= 1", name="ck_alert_rules_channels_nonempty"),
        CheckConstraint("channels <@ ARRAY['in_app', 'email']::text[]", name="ck_alert_rules_channels_allowed"),
        CheckConstraint("cooldown_hours BETWEEN 1 AND 720", name="ck_alert_rules_cooldown_range"),
        CheckConstraint("window_days IS NULL OR window_days > 0", name="ck_alert_rules_window_positive"),
        CheckConstraint("threshold >= 0", name="ck_alert_rules_threshold_nonneg"),
        Index("ix_alert_rules_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    portfolio_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=True
    )
    asset_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    threshold: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    window_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channels: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    cooldown_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24, server_default="24")
    armed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    last_fired_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class AlertEvent(Base):
    """Sự kiện cảnh báo đã kích hoạt. `dedupe_key` duy nhất chống ghi lặp cùng một ca (V2B3 · E5)."""

    __tablename__ = "alert_events"
    __table_args__ = (
        UniqueConstraint("dedupe_key", name="uq_alert_events_dedupe_key"),
        CheckConstraint("status IN ('fired', 'sent', 'suppressed')", name="ck_alert_events_status"),
        CheckConstraint(
            "delivery IS NULL OR delivery IN ('in_app', 'email', 'email_failed')",
            name="ck_alert_events_delivery",
        ),
        Index("ix_alert_events_rule_session", "rule_id", "session_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("alert_rules.id", ondelete="CASCADE"), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    observed_value: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    delivery: Mapped[str | None] = mapped_column(Text, nullable=True)
    dedupe_key: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class Notification(Base):
    """Thông báo trong app (V2B3 · E5). `read_at` rỗng nghĩa là chưa đọc."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("kind IN ('alert')", name="ck_notifications_kind"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(Text, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class PaperGroup(Base):
    """Nhóm giao dịch giấy (V2B3 · E8). Thành viên tham gia bằng `join_code`."""

    __tablename__ = "paper_groups"
    __table_args__ = (
        UniqueConstraint("join_code", name="uq_paper_groups_join_code"),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_paper_groups_name_nonblank"),
        CheckConstraint("join_code ~ '^[A-Z0-9]{8}$'", name="ck_paper_groups_join_code_format"),
        CheckConstraint("start_cash > 0", name="ck_paper_groups_start_cash_positive"),
        CheckConstraint("currency IN ('USD', 'VND')", name="ck_paper_groups_currency"),
        CheckConstraint("end_date >= start_date", name="ck_paper_groups_dates"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    join_code: Mapped[str] = mapped_column(Text, nullable=False)
    start_cash: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class PaperGroupMember(Base):
    """Thành viên nhóm và danh mục giấy của người đó. Mỗi danh mục thuộc đúng một nhóm (V2B3 · E8)."""

    __tablename__ = "paper_group_members"
    __table_args__ = (UniqueConstraint("portfolio_id", name="uq_paper_group_members_portfolio"),)

    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("paper_groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class PaperOrder(Base):
    """Lệnh giao dịch giấy (V2B3 · E8). Khớp lệnh do T31 thực hiện; bảng chỉ giữ trạng thái và kết quả."""

    __tablename__ = "paper_orders"
    __table_args__ = (
        UniqueConstraint("transaction_id", name="uq_paper_orders_transaction_id"),
        CheckConstraint("side IN ('buy', 'sell')", name="ck_paper_orders_side"),
        CheckConstraint("status IN ('pending', 'filled', 'rejected')", name="ck_paper_orders_status"),
        CheckConstraint("quantity > 0", name="ck_paper_orders_quantity_positive"),
        Index("ix_paper_orders_portfolio_status", "portfolio_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)
    side: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    fill_session: Mapped[date | None] = mapped_column(Date, nullable=True)
    fill_price: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_time: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class JobRun(Base):
    """Nhật ký lượt chạy worker (V2B3 · T32). Bảng sản phẩm thuộc 0008; schema QA của T23 dùng `ensure_job_runs()`."""

    __tablename__ = "job_runs"
    __table_args__ = (CheckConstraint("status IN ('running', 'success', 'failed')", name="ck_job_runs_status"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job: Mapped[str] = mapped_column(Text, nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    started_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    finished_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")


class ReportJob(Base):
    """Báo cáo định kỳ (V2B4 · E6). Bảng thuộc 0009. `file_sha256` có khi `status = done`."""

    __tablename__ = "report_jobs"
    __table_args__ = (
        CheckConstraint("period_kind IN ('month', 'quarter', 'year', 'custom')", name="ck_report_jobs_period_kind"),
        CheckConstraint("format IN ('pdf', 'xlsx')", name="ck_report_jobs_format"),
        CheckConstraint("status IN ('queued', 'running', 'done', 'failed')", name="ck_report_jobs_status"),
        CheckConstraint("period_end >= period_start", name="ck_report_jobs_period_order"),
        CheckConstraint(
            "status <> 'done' OR (file_path IS NOT NULL AND file_sha256 IS NOT NULL)",
            name="ck_report_jobs_done_has_file",
        ),
        Index("ix_report_jobs_portfolio_created", "portfolio_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=False
    )
    period_kind: Mapped[str] = mapped_column(Text, nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    format: Mapped[str] = mapped_column(Text, nullable=False)
    include_ai_summary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_sha256: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    iprm_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    finished_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)


class NewsItem(Base):
    """Tin tức đã làm sạch (V2B4 · E9). Tin mô phỏng có `is_simulated = true`."""

    __tablename__ = "news_items"
    __table_args__ = (
        CheckConstraint(
            "summary_status IS NULL OR summary_status IN ('ok', 'rejected')", name="ck_news_items_summary_status"
        ),
        CheckConstraint(
            "summary_status IS NULL OR summary_text IS NOT NULL OR summary_status = 'rejected'",
            name="ck_news_items_summary_text",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body_excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    symbols: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list, server_default="{}")
    language: Mapped[str] = mapped_column(Text, nullable=False, default="vi", server_default="vi")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    content_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_batch_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)


class EconomicEvent(Base):
    """Sự kiện lịch kinh tế (v3). `actual` chỉ được trả ra API sau `release_at`."""

    __tablename__ = "economic_events"
    __table_args__ = (
        CheckConstraint("importance BETWEEN 1 AND 3", name="ck_economic_events_importance"),
        CheckConstraint(
            "status IS NULL OR status IN ('scheduled', 'awaiting_release', 'released', 'cancelled')",
            name="ck_economic_events_status",
        ),
        Index("ix_economic_events_release_at", "release_at"),
        Index(
            "uq_economic_events_code_release",
            "code",
            "release_at",
            unique=True,
            postgresql_where=text("is_simulated IS TRUE"),
        ),
        Index(
            "uq_economic_events_provider_event_id",
            "provider",
            "provider_event_id",
            unique=True,
            postgresql_where=text("provider IS NOT NULL AND provider_event_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    country: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    importance: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    release_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    previous: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    forecast: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    actual: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    provider: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_event_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    period: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str | None] = mapped_column(Text, nullable=True)
    revised_actual: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_updated_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    release_time_estimated: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class AiSummary(Base):
    """Kết quả tóm tắt AI đã qua G1/G2 (V2B4 · E9). Khóa cache: (portfolio, kind, facts_sha256, prompt_version)."""

    __tablename__ = "ai_summaries"
    __table_args__ = (
        CheckConstraint("kind IN ('portfolio', 'news')", name="ck_ai_summaries_kind"),
        CheckConstraint("guard_status IN ('ok', 'filtered', 'failed')", name="ck_ai_summaries_guard_status"),
        CheckConstraint(
            "feedback_rating IS NULL OR feedback_rating IN ('up', 'down')", name="ck_ai_summaries_feedback_rating"
        ),
        UniqueConstraint(
            "portfolio_id", "kind", "facts_sha256", "prompt_version", name="uq_ai_summaries_cache_key"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    facts_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    output: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    guard_status: Mapped[str] = mapped_column(Text, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    feedback_rating: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class AiUsage(Base):
    """Hạn mức AI theo người và ngày (V2B4 · E9)."""

    __tablename__ = "ai_usage"
    __table_args__ = (CheckConstraint("calls >= 0", name="ck_ai_usage_calls_nonneg"),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class Instrument(Base):
    """Danh mục mã của bàn biểu đồ (v3 Task 15). Tách khỏi assets; asset_id là liên kết tùy chọn."""

    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("symbol", name="uq_instruments_symbol"),
        CheckConstraint("symbol = upper(symbol)", name="ck_instruments_symbol_upper"),
        CheckConstraint(
            "kind IN ('forex', 'crypto', 'commodity', 'index', 'stock', 'etf')", name="ck_instruments_kind"
        ),
        CheckConstraint(
            "source IN ('binance_spot', 'binance_futures', 'oanda', 'twelvedata', 'simulated')",
            name="ck_instruments_source",
        ),
        CheckConstraint("price_decimals BETWEEN 0 AND 8", name="ck_instruments_price_decimals"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    quote_currency: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    source_symbol: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_decimals: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    asset_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class LiveQuote(Base):
    """Giá mới nhất của mỗi mã, do tiến trình feed ghi (v3 Task 20). Một dòng mỗi mã."""

    __tablename__ = "live_quotes"
    __table_args__ = (
        CheckConstraint("price > 0", name="ck_live_quotes_price_positive"),
        CheckConstraint("state IN ('live', 'stale', 'down', 'simulated')", name="ck_live_quotes_state"),
        CheckConstraint(
            "source IN ('binance_spot', 'binance_futures', 'oanda', 'twelvedata', 'simulated')",
            name="ck_live_quotes_source",
        ),
    )

    instrument_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    ts: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="simulated", server_default="simulated")


class EconomicCalendarSync(Base):
    __tablename__ = "economic_calendar_sync"

    provider: Mapped[str] = mapped_column(Text, primary_key=True)
    last_success_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)


class FeedStatus(Base):
    """Trạng thái tiến trình feed, đúng một dòng id = 1 (v3 Task 20)."""

    __tablename__ = "feed_status"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_feed_status_singleton"),
        CheckConstraint("mode IN ('live', 'simulated')", name="ck_feed_status_mode"),
        CheckConstraint("state IN ('live', 'stale', 'down', 'simulated')", name="ck_feed_status_state"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))


class PriceAlert(Base):
    """Cảnh báo giá theo cắt qua mức (v3 Task 23). Nguồn là nguồn của quote lúc tạo; đánh giá chỉ xét đúng nguồn đó."""

    __tablename__ = "price_alerts"
    __table_args__ = (
        CheckConstraint(
            "source IN ('binance_spot', 'binance_futures', 'simulated')", name="ck_price_alerts_source"
        ),
        CheckConstraint("target_price > 0", name="ck_price_alerts_target_positive"),
        CheckConstraint("direction IN ('cross_up', 'cross_down')", name="ck_price_alerts_direction"),
        CheckConstraint("status IN ('active', 'triggered', 'cancelled')", name="ck_price_alerts_status"),
        CheckConstraint(
            "email_status IS NULL OR email_status IN ('pending', 'sent', 'failed', 'skipped')",
            name="ck_price_alerts_email_status",
        ),
        CheckConstraint("email_attempts >= 0", name="ck_price_alerts_email_attempts_nonneg"),
        CheckConstraint(
            "status <> 'triggered' OR (triggered_at IS NOT NULL AND triggered_price IS NOT NULL)",
            name="ck_price_alerts_triggered_fields",
        ),
        Index(
            "ix_price_alerts_active_instrument_source",
            "instrument_id",
            "source",
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_price_alerts_active_user", "user_id", postgresql_where=text("status = 'active'")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    instrument_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    target_price: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", server_default=text("'active'"))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    triggered_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    triggered_price: Mapped[Decimal | None] = mapped_column(Numeric(24, 8), nullable=True)
    email_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class InstrumentFlag(Base):
    """Cờ yêu thích theo người dùng và mã (v3 Task 15). Mỗi người chỉ thấy cờ của chính mình."""

    __tablename__ = "instrument_flags"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    instrument_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class ChartDrawing(Base):
    """A user's complete drawing document for one instrument (v3 Task 27)."""

    __tablename__ = "chart_drawings"
    __table_args__ = (CheckConstraint("version >= 1", name="ck_chart_drawings_version_positive"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    instrument_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    document: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class InstrumentCandle(Base):
    """Nến 1m, 1h, 1d đã lưu (v3 Task 15). source là nguồn thực tế; hai nguồn có thể cùng một ô giờ."""

    __tablename__ = "candles"
    __table_args__ = (
        CheckConstraint('"interval" IN (\'1m\', \'1h\', \'1d\')', name="ck_candles_interval"),
        CheckConstraint(
            "source IN ('simulated', 'binance_spot', 'binance_futures', 'oanda', 'twelvedata')",
            name="ck_candles_source",
        ),
        CheckConstraint("low > 0", name="ck_candles_low_positive"),
        CheckConstraint(
            "low <= LEAST(open, close) AND GREATEST(open, close) <= high", name="ck_candles_ohlc_consistent"
        ),
        CheckConstraint("volume >= 0", name="ck_candles_volume_nonneg"),
    )

    instrument_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("instruments.id", ondelete="CASCADE"), primary_key=True
    )
    interval: Mapped[str] = mapped_column(Text, primary_key=True)
    open_time: Mapped[datetime] = mapped_column(_TZ, primary_key=True)
    source: Mapped[str] = mapped_column(Text, primary_key=True)
    open: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    volume: Mapped[Decimal] = mapped_column(Numeric(28, 8), nullable=False)
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False)


class UserScript(Base):
    """Script chỉ báo/chiến lược do người dùng lưu (v3 Task 44). Server chỉ lưu, không thực thi."""

    __tablename__ = "user_scripts"
    __table_args__ = (
        CheckConstraint("char_length(btrim(name)) >= 1 AND char_length(name) <= 80", name="ck_user_scripts_name_len"),
        CheckConstraint("octet_length(code) <= 32768", name="ck_user_scripts_code_bytes"),
        CheckConstraint("kind IN ('indicator', 'strategy')", name="ck_user_scripts_kind"),
        Index("ix_user_scripts_user_updated", "user_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class PhoneChallenge(Base):
    """Yêu cầu xác minh mã OTP qua SMS (và email khi đăng ký qua điện thoại)."""

    __tablename__ = "phone_challenges"
    __table_args__ = (
        CheckConstraint("purpose IN ('registration', 'password_reset')", name="ck_phone_challenges_purpose"),
        CheckConstraint(r"phone_e164 ~ '^\+84[0-9]{9}$'", name="ck_phone_challenges_phone_vn"),
        CheckConstraint("attempt_count >= 0", name="ck_phone_challenges_attempt_count_nonneg"),
        CheckConstraint("max_attempts >= 1", name="ck_phone_challenges_max_attempts_pos"),
        CheckConstraint(
            "sms_status IN ('pending', 'accepted', 'rejected', 'unknown')",
            name="ck_phone_challenges_sms_status",
        ),
        CheckConstraint(
            "email_status IS NULL OR email_status IN ('pending', 'accepted', 'rejected')",
            name="ck_phone_challenges_email_status",
        ),
        CheckConstraint(
            "(purpose = 'registration' AND email IS NOT NULL AND email_code_hmac IS NOT NULL "
            "AND email_status IS NOT NULL AND user_id IS NULL) OR "
            "(purpose = 'password_reset' AND user_id IS NOT NULL AND email IS NULL "
            "AND email_code_hmac IS NULL AND email_status IS NULL)",
            name="ck_phone_challenges_purpose_fields",
        ),
        Index(
            "uq_phone_challenges_active_phone_purpose",
            "phone_e164",
            "purpose",
            unique=True,
            postgresql_where=text("consumed_at IS NULL AND invalidated_at IS NULL"),
        ),
        Index("ix_phone_challenges_user_id", "user_id", postgresql_where=text("user_id IS NOT NULL")),
        Index("ix_phone_challenges_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    sms_code_hmac: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    email_code_hmac: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5, server_default="5")
    expires_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    invalidated_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    sms_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    email_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class PhoneRateBucket(Base):
    """Bộ đếm giới hạn gửi/thử mã OTP theo cửa sổ thời gian trong PostgreSQL."""

    __tablename__ = "phone_rate_buckets"
    __table_args__ = (
        UniqueConstraint("scope", "identifier_hash", "window_start", name="uq_phone_rate_buckets_scope_id_window"),
        CheckConstraint(
            "scope IN ('send_phone', 'send_ip', 'send_email', 'verify_phone', 'verify_ip', 'send_phone_cooldown')",
            name="ck_phone_rate_buckets_scope",
        ),
        CheckConstraint("count >= 0", name="ck_phone_rate_buckets_count_nonneg"),
        CheckConstraint("window_end > window_start", name="ck_phone_rate_buckets_window_order"),
        Index("ix_phone_rate_buckets_window_end", "window_end"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    identifier_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    window_start: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    window_end: Mapped[datetime] = mapped_column(_TZ, nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_event_at: Mapped[datetime] = mapped_column(_TZ, nullable=False)


class AiChatSession(Base):
    """Phiên trò chuyện AI được lưu bền vững theo từng người dùng trong PostgreSQL."""

    __tablename__ = "ai_chat_sessions"
    __table_args__ = (
        CheckConstraint("channel IN ('drawer', 'script')", name="ck_ai_chat_sessions_channel"),
        Index("ix_ai_chat_sessions_user_channel_updated", "user_id", "channel", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False, default="drawer", server_default="drawer")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))


class AiChatMessage(Base):
    """Tin nhắn thuộc một phiên trò chuyện AI đã lưu (chỉ lưu nội dung assistant đã làm sạch)."""

    __tablename__ = "ai_chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_ai_chat_messages_role"),
        Index("ix_ai_chat_messages_session_id_id", "session_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(_TZ, nullable=False, server_default=text("now()"))

