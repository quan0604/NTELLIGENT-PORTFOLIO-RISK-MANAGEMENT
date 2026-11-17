"""Tạo bảng price_sync_runs và price_history (T06, nối vào T11), khớp app/db/models.py và docs/tv2/erd.md.

Revision ID: 0003
Revises: 0002

Bảng assets đã được tạo ở revision 0002 (T08) và không thay đổi ở đây.
Thêm so với ERD, do PostgreSQL thực thi:
- uq_price_history_asset_session: khóa duy nhất (asset_id, session_date).
- ck_price_history_fixture_simulated: dòng nguồn fixture bắt buộc is_simulated = true.
- requested_start, requested_end: khoảng ngày phiên yêu cầu của lần gọi API (NULL với nạp CSV), do T11 thêm.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "price_sync_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trigger", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_start", sa.Date(), nullable=True),
        sa.Column("requested_end", sa.Date(), nullable=True),
        sa.Column("symbols_requested", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_upserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("missing", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "triggered_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "trigger IN ('manual_csv', 'manual_api', 'scheduled')", name="ck_price_sync_runs_trigger"
        ),
        sa.CheckConstraint(
            "status IN ('running', 'success', 'partial', 'failed')", name="ck_price_sync_runs_status"
        ),
        sa.CheckConstraint(
            "symbols_requested >= 0 AND records_upserted >= 0 AND records_rejected >= 0",
            name="ck_price_sync_runs_counts_nonneg",
        ),
    )

    op.create_table(
        "price_history",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "asset_id",
            sa.BigInteger(),
            sa.ForeignKey("assets.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("close", sa.Numeric(24, 8), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "sync_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("price_sync_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("asset_id", "session_date", name="uq_price_history_asset_session"),
        sa.CheckConstraint("close > 0", name="ck_price_history_close_positive"),
        sa.CheckConstraint("source IN ('csv', 'twelvedata', 'fixture')", name="ck_price_history_source"),
        sa.CheckConstraint("source <> 'fixture' OR is_simulated", name="ck_price_history_fixture_simulated"),
    )


def downgrade() -> None:
    op.drop_table("price_history")
    op.drop_table("price_sync_runs")
