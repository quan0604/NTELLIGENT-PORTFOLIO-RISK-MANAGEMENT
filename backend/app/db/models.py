"""Mô hình SQLAlchemy cho 7 bảng theo docs/tv2/erd.md, khớp chuỗi migration:
- Revision 0001: users, sessions, risk_profiles, portfolios, audit_logs.
- Revision 0002 (T08): assets, transactions.
- Revision 0003 (T06): price_sync_runs, price_history.
Migration phải khớp với các mô hình này (test compare_metadata kiểm tra).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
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
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

_TZ = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
        CheckConstraint("failed_login_count >= 0", name="ck_users_failed_login_count_nonneg"),
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="user", server_default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(_TZ, nullable=True)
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
        CheckConstraint("base_currency = 'USD'", name="ck_portfolios_base_currency"),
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
        UniqueConstraint("symbol", name="uq_assets_symbol"),
        CheckConstraint("symbol = upper(symbol)", name="ck_assets_symbol_upper"),
        CheckConstraint("asset_type IN ('stock', 'etf', 'gold_etf')", name="ck_assets_asset_type"),
        CheckConstraint("currency = 'USD'", name="ck_assets_currency"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    asset_type: Mapped[str] = mapped_column(Text, nullable=False)
    sector: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="USD", server_default="USD")
    exchange: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")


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
            "type IN ('deposit', 'withdrawal', 'buy', 'sell', 'fee', 'dividend')",
            name="ck_transactions_type",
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
            "AND quantity IS NULL AND price IS NULL AND fee = 0) "
            "OR (type IN ('buy', 'sell') AND asset_id IS NOT NULL AND quantity > 0 AND price > 0 "
            "AND fee >= 0 AND amount IS NULL) "
            "OR (type = 'dividend' AND amount > 0 AND quantity IS NULL AND price IS NULL AND fee = 0)",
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
