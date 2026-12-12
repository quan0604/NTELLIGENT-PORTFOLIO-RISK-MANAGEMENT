"""Cảnh báo giá theo cắt qua mức (v3 Task 23).

Revision ID: 0016_price_alerts
Revises: 0015_live_quotes

- price_alerts: mỗi cảnh báo thuộc một người dùng, một mã và một nguồn (binance_spot, binance_futures, simulated).
  direction ∈ {cross_up, cross_down}; status ∈ {active, triggered, cancelled}; email_status rỗng hoặc
  ∈ {pending, sent, failed, skipped}.
- Hai chỉ mục từng phần cho cảnh báo active: theo (mã, nguồn) để đánh giá mỗi tick, theo người dùng để đếm giới hạn.
- Downgrade xóa bảng này; danh mục, quote và feed ở các revision trước không bị đụng tới.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016_price_alerts"
down_revision: str | None = "0015_live_quotes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "price_alerts",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("instrument_id", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("target_price", sa.Numeric(24, 8), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'active'"), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("triggered_price", sa.Numeric(24, 8), nullable=True),
        sa.Column("email_status", sa.Text(), nullable=True),
        sa.Column("email_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.CheckConstraint(
            "source IN ('binance_spot', 'binance_futures', 'simulated')", name="ck_price_alerts_source"
        ),
        sa.CheckConstraint("target_price > 0", name="ck_price_alerts_target_positive"),
        sa.CheckConstraint("direction IN ('cross_up', 'cross_down')", name="ck_price_alerts_direction"),
        sa.CheckConstraint("status IN ('active', 'triggered', 'cancelled')", name="ck_price_alerts_status"),
        sa.CheckConstraint(
            "email_status IS NULL OR email_status IN ('pending', 'sent', 'failed', 'skipped')",
            name="ck_price_alerts_email_status",
        ),
        sa.CheckConstraint("email_attempts >= 0", name="ck_price_alerts_email_attempts_nonneg"),
        sa.CheckConstraint(
            "status <> 'triggered' OR (triggered_at IS NOT NULL AND triggered_price IS NOT NULL)",
            name="ck_price_alerts_triggered_fields",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_price_alerts_active_instrument_source",
        "price_alerts",
        ["instrument_id", "source"],
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "ix_price_alerts_active_user",
        "price_alerts",
        ["user_id"],
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("ix_price_alerts_active_user", table_name="price_alerts")
    op.drop_index("ix_price_alerts_active_instrument_source", table_name="price_alerts")
    op.drop_table("price_alerts")
