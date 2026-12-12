"""Danh mục mã, cờ yêu thích và nến lưu sẵn cho bàn biểu đồ (v3 Task 15).

Revision ID: 0014_instruments
Revises: 0013_alert_indicator_kinds

- instruments: danh mục mã của bàn biểu đồ, tách khỏi assets. asset_id là liên kết tùy chọn (RESTRICT).
- instrument_flags: cờ yêu thích, khóa (user_id, instrument_id); xóa người dùng hoặc mã thì xóa cờ (CASCADE).
- candles: nến 1m, 1h, 1d. Khóa (instrument_id, interval, open_time, source) để một ô giờ giữ được cả nến thật và
  nến mô phỏng. Ràng buộc OHLCV: 0 < low <= min(open, close) <= max(open, close) <= high, volume >= 0.
- Downgrade xóa ba bảng và toàn bộ dữ liệu của chúng (danh mục, cờ, nến). Các bảng cũ không bị đụng tới.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014_instruments"
down_revision: str | None = "0013_alert_indicator_kinds"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "instruments",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("symbol", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("quote_currency", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_symbol", sa.Text(), nullable=True),
        sa.Column("price_decimals", sa.SmallInteger(), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("symbol", name="uq_instruments_symbol"),
        sa.CheckConstraint("symbol = upper(symbol)", name="ck_instruments_symbol_upper"),
        sa.CheckConstraint(
            "kind IN ('forex', 'crypto', 'commodity', 'index', 'stock', 'etf')", name="ck_instruments_kind"
        ),
        sa.CheckConstraint("source IN ('binance_spot', 'binance_futures', 'simulated')", name="ck_instruments_source"),
        sa.CheckConstraint("price_decimals BETWEEN 0 AND 8", name="ck_instruments_price_decimals"),
    )

    op.create_table(
        "instrument_flags",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "instrument_id"),
    )

    op.create_table(
        "candles",
        sa.Column("instrument_id", sa.BigInteger(), nullable=False),
        sa.Column("interval", sa.Text(), nullable=False),
        sa.Column("open_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("open", sa.Numeric(24, 8), nullable=False),
        sa.Column("high", sa.Numeric(24, 8), nullable=False),
        sa.Column("low", sa.Numeric(24, 8), nullable=False),
        sa.Column("close", sa.Numeric(24, 8), nullable=False),
        sa.Column("volume", sa.Numeric(28, 8), nullable=False),
        sa.Column("is_final", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("instrument_id", "interval", "open_time", "source"),
        sa.CheckConstraint("\"interval\" IN ('1m', '1h', '1d')", name="ck_candles_interval"),
        sa.CheckConstraint("source IN ('simulated', 'binance_spot', 'binance_futures')", name="ck_candles_source"),
        sa.CheckConstraint("low > 0", name="ck_candles_low_positive"),
        sa.CheckConstraint(
            "low <= LEAST(open, close) AND GREATEST(open, close) <= high", name="ck_candles_ohlc_consistent"
        ),
        sa.CheckConstraint("volume >= 0", name="ck_candles_volume_nonneg"),
    )


def downgrade() -> None:
    op.drop_table("candles")
    op.drop_table("instrument_flags")
    op.drop_table("instruments")
