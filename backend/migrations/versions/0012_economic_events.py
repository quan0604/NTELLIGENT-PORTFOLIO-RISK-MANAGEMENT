"""Bảng sự kiện lịch kinh tế (v3).

Revision ID: 0012_economic_events
Revises: 0011_ohlcv

- Tạo bảng economic_events: release_at có múi giờ, khóa duy nhất (code, release_at), importance từ 1 đến 3.
- Các cột số dùng NUMERIC(24,8). Index theo release_at phục vụ truy vấn theo khoảng thời gian.
- Downgrade gỡ index và bảng. Không đụng bảng khác.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_economic_events"
down_revision: str | None = "0011_ohlcv"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "economic_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("country", sa.CHAR(2), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("importance", sa.SmallInteger(), nullable=False),
        sa.Column("release_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("unit", sa.Text(), nullable=False, server_default=""),
        sa.Column("previous", sa.Numeric(24, 8), nullable=True),
        sa.Column("forecast", sa.Numeric(24, 8), nullable=True),
        sa.Column("actual", sa.Numeric(24, 8), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.UniqueConstraint("code", "release_at", name="uq_economic_events_code_release"),
        sa.CheckConstraint("importance BETWEEN 1 AND 3", name="ck_economic_events_importance"),
    )
    op.create_index("ix_economic_events_release_at", "economic_events", ["release_at"])


def downgrade() -> None:
    op.drop_index("ix_economic_events_release_at", table_name="economic_events")
    op.drop_table("economic_events")
