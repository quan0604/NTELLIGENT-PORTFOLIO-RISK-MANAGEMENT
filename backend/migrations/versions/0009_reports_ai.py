"""Báo cáo định kỳ, tin tức, tóm tắt AI, hạn mức AI và cờ bật trợ lý (V2B4 · E6, E9).

Revision ID: 0009_reports_ai
Revises: 0008_alerts_notifications_paper

- Tạo `report_jobs` (E6), `news_items`, `ai_summaries`, `ai_usage` (E9) theo 01_Kien_truc_va_du_lieu_v2.md.
- Thêm `users.assistant_enabled` (mặc định false) và `users.assistant_enabled_at` cho `PATCH /profile` (CA-02).
- Phản hồi AI (`POST /assistant/feedback`) lưu ngay trên `ai_summaries` (`feedback_rating`, `feedback_reason`,
  `feedback_at`), không tạo bảng thứ năm. Đây là điểm lệch nhỏ so với bảng liệt kê ở tệp 01, ghi trong PR.
- Không backfill: không đổi dòng nào của bảng đã có. Mọi cờ trợ lý mặc định tắt.

Downgrade chỉ chạy khi các bảng mới còn trống và không có người dùng nào đã bật trợ lý. Nếu còn dữ liệu thì dừng,
để không mất báo cáo, tóm tắt hay lựa chọn đồng ý của người dùng.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_reports_ai"
down_revision: str | None = "0008_alerts_notifications_paper"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TZ = sa.DateTime(timezone=True)
_NOW = sa.text("now()")
_NEW_TABLES = ("ai_usage", "ai_summaries", "news_items", "report_jobs")


def upgrade() -> None:
    op.create_table(
        "report_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("period_kind", sa.Text(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("format", sa.Text(), nullable=False),
        sa.Column("include_ai_summary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=True),
        sa.Column("file_sha256", sa.CHAR(64), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("iprm_version", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.Column("finished_at", _TZ, nullable=True),
        sa.CheckConstraint(
            "period_kind IN ('month', 'quarter', 'year', 'custom')", name="ck_report_jobs_period_kind"
        ),
        sa.CheckConstraint("format IN ('pdf', 'xlsx')", name="ck_report_jobs_format"),
        sa.CheckConstraint("status IN ('queued', 'running', 'done', 'failed')", name="ck_report_jobs_status"),
        sa.CheckConstraint("period_end >= period_start", name="ck_report_jobs_period_order"),
        sa.CheckConstraint(
            "status <> 'done' OR (file_path IS NOT NULL AND file_sha256 IS NOT NULL)",
            name="ck_report_jobs_done_has_file",
        ),
    )
    op.create_index("ix_report_jobs_portfolio_created", "report_jobs", ["portfolio_id", "created_at"])

    op.create_table(
        "news_items",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("published_at", _TZ, nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body_excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("symbols", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("language", sa.Text(), nullable=False, server_default="vi"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("content_sha256", sa.CHAR(64), nullable=False, unique=True),
        # Tóm tắt theo lô (worker summarize-news): ghép theo custom_id, không theo thứ tự kết quả.
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("summary_status", sa.Text(), nullable=True),
        sa.Column("summary_batch_id", sa.Text(), nullable=True),
        sa.Column("summary_at", _TZ, nullable=True),
        sa.CheckConstraint(
            "summary_status IS NULL OR summary_status IN ('ok', 'rejected')",
            name="ck_news_items_summary_status",
        ),
        sa.CheckConstraint(
            "summary_status IS NULL OR summary_text IS NOT NULL OR summary_status = 'rejected'",
            name="ck_news_items_summary_text",
        ),
    )

    op.create_table(
        "ai_summaries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("facts_sha256", sa.CHAR(64), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("output", postgresql.JSONB(), nullable=False),
        sa.Column("guard_status", sa.Text(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("feedback_rating", sa.Text(), nullable=True),
        sa.Column("feedback_reason", sa.Text(), nullable=True),
        sa.Column("feedback_at", _TZ, nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.CheckConstraint("kind IN ('portfolio', 'news')", name="ck_ai_summaries_kind"),
        sa.CheckConstraint("guard_status IN ('ok', 'filtered', 'failed')", name="ck_ai_summaries_guard_status"),
        sa.CheckConstraint(
            "feedback_rating IS NULL OR feedback_rating IN ('up', 'down')", name="ck_ai_summaries_feedback_rating"
        ),
        sa.UniqueConstraint(
            "portfolio_id", "kind", "facts_sha256", "prompt_version", name="uq_ai_summaries_cache_key"
        ),
    )

    op.create_table(
        "ai_usage",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("user_id", "usage_date", name="pk_ai_usage"),
        sa.CheckConstraint("calls >= 0", name="ck_ai_usage_calls_nonneg"),
    )

    op.add_column("users", sa.Column("assistant_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("assistant_enabled_at", _TZ, nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    for table in _NEW_TABLES:
        remaining = bind.execute(sa.text(f"SELECT count(*) FROM {table}")).scalar_one()
        if remaining:
            raise RuntimeError(f"Không thể hạ cấp 0009: bảng {table} còn {remaining} dòng.")
    enabled = bind.execute(sa.text("SELECT count(*) FROM users WHERE assistant_enabled")).scalar_one()
    if enabled:
        raise RuntimeError(f"Không thể hạ cấp 0009: còn {enabled} người dùng đã bật trợ lý.")

    op.drop_column("users", "assistant_enabled_at")
    op.drop_column("users", "assistant_enabled")
    op.drop_table("ai_usage")
    op.drop_table("ai_summaries")
    op.drop_table("news_items")
    op.drop_index("ix_report_jobs_portfolio_created", table_name="report_jobs")
    op.drop_table("report_jobs")
