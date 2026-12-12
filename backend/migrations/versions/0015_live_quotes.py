"""Giá mới nhất và trạng thái feed (v3 Task 20).

Revision ID: 0015_live_quotes
Revises: 0014_instruments

- live_quotes: giá mới nhất mỗi mã (khóa instrument_id, CASCADE khi xóa mã). state chỉ nhận live, stale, down, simulated.
- feed_status: đúng một dòng (id = 1) ghi chế độ feed, trạng thái tổng và chi tiết theo nguồn (JSONB).
- Downgrade xóa hai bảng này; danh mục và nến ở 0014 không bị đụng tới.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015_live_quotes"
down_revision: str | None = "0014_instruments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "live_quotes",
        sa.Column("instrument_id", sa.BigInteger(), nullable=False),
        sa.Column("price", sa.Numeric(24, 8), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.CheckConstraint("price > 0", name="ck_live_quotes_price_positive"),
        sa.CheckConstraint("state IN ('live', 'stale', 'down', 'simulated')", name="ck_live_quotes_state"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("instrument_id"),
    )
    op.create_table(
        "feed_status",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"),
                  nullable=False),
        sa.CheckConstraint("id = 1", name="ck_feed_status_singleton"),
        sa.CheckConstraint("mode IN ('live', 'simulated')", name="ck_feed_status_mode"),
        sa.CheckConstraint("state IN ('live', 'stale', 'down', 'simulated')", name="ck_feed_status_state"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("feed_status")
    op.drop_table("live_quotes")
