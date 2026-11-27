"""Cảnh báo, thông báo, nhóm và lệnh giao dịch giấy, nhật ký worker (V2B3 · T32, E5/E8).

Revision ID: 0008_alerts_notifications_paper
Revises: 0007_imports_watch_benchmarks

- Tạo `alert_rules`, `alert_events`, `notifications`, `paper_groups`, `paper_group_members`, `paper_orders`, `job_runs`.
- Thêm khóa ngoại `portfolios.paper_group_id` → `paper_groups.id`. Cột đã có từ 0006 nhưng chưa có khóa ngoại vì bảng nhóm
  chưa tồn tại. Mọi dòng hiện có đều NULL nên thêm khóa ngoại không đổi dữ liệu.
- `alert_events.delivery` là cột bổ sung so với ERD: hợp đồng `AlertEvent.delivery` (in_app/email/email_failed) cần một
  nơi lưu trạng thái gửi. Không có dữ liệu cũ nên không cần backfill.
- Không backfill. Không đổi dòng nào của bảng đã có.

Downgrade chỉ chạy khi các bảng mới còn trống. Nếu còn quy tắc, thông báo, nhóm, lệnh giấy hoặc nhật ký worker thì dừng,
để không mất dữ liệu người dùng mà v1 không biểu diễn được. Thứ tự xóa: khóa ngoại trên portfolios, con rồi cha, `job_runs` cuối.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_alerts_notifications_paper"
down_revision: str | None = "0007_imports_watch_benchmarks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FK_PORTFOLIO_GROUP = "fk_portfolios_paper_group_id"
_TZ = sa.DateTime(timezone=True)
_NOW = sa.text("now()")
_NEW_TABLES = (
    "paper_orders",
    "paper_group_members",
    "paper_groups",
    "alert_events",
    "alert_rules",
    "notifications",
    "job_runs",
)


def _create_alert_tables() -> None:
    op.create_table(
        "alert_rules",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("asset_id", sa.BigInteger(), sa.ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("threshold", sa.Numeric(24, 8), nullable=False),
        sa.Column("window_days", sa.Integer(), nullable=True),
        sa.Column("channels", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("cooldown_hours", sa.Integer(), nullable=False, server_default="24"),
        # Trạng thái đánh giá (FX-7): armed=false sau lần bắn, true khi quan sát trở về bình thường (hysteresis).
        sa.Column("armed", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_fired_on", sa.Date(), nullable=True),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.Column("updated_at", _TZ, nullable=False, server_default=_NOW),
        sa.CheckConstraint(
            "kind IN ('weight_above', 'drawdown_below', 'price_change', 'missing_price', 'sync_failed')",
            name="ck_alert_rules_kind",
        ),
        sa.CheckConstraint("cardinality(channels) >= 1", name="ck_alert_rules_channels_nonempty"),
        sa.CheckConstraint("channels <@ ARRAY['in_app', 'email']::text[]", name="ck_alert_rules_channels_allowed"),
        sa.CheckConstraint("cooldown_hours BETWEEN 1 AND 720", name="ck_alert_rules_cooldown_range"),
        sa.CheckConstraint("window_days IS NULL OR window_days > 0", name="ck_alert_rules_window_positive"),
        sa.CheckConstraint("threshold >= 0", name="ck_alert_rules_threshold_nonneg"),
    )
    op.create_index("ix_alert_rules_user_id", "alert_rules", ["user_id"])

    op.create_table(
        "alert_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("rule_id", sa.BigInteger(), sa.ForeignKey("alert_rules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("observed_value", sa.Numeric(24, 8), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("delivery", sa.Text(), nullable=True),
        sa.Column("dedupe_key", sa.Text(), nullable=False),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.UniqueConstraint("dedupe_key", name="uq_alert_events_dedupe_key"),
        sa.CheckConstraint("status IN ('fired', 'sent', 'suppressed')", name="ck_alert_events_status"),
        sa.CheckConstraint(
            "delivery IS NULL OR delivery IN ('in_app', 'email', 'email_failed')",
            name="ck_alert_events_delivery",
        ),
    )
    op.create_index("ix_alert_events_rule_session", "alert_events", ["rule_id", "session_date"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("link", sa.Text(), nullable=True),
        sa.Column("read_at", _TZ, nullable=True),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.CheckConstraint("kind IN ('alert')", name="ck_notifications_kind"),
    )
    op.create_index("ix_notifications_user_created", "notifications", ["user_id", "created_at"])


def _create_paper_tables() -> None:
    op.create_table(
        "paper_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("join_code", sa.Text(), nullable=False),
        sa.Column("start_cash", sa.Numeric(24, 8), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.UniqueConstraint("join_code", name="uq_paper_groups_join_code"),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_paper_groups_name_nonblank"),
        sa.CheckConstraint("join_code ~ '^[A-Z0-9]{8}$'", name="ck_paper_groups_join_code_format"),
        sa.CheckConstraint("start_cash > 0", name="ck_paper_groups_start_cash_positive"),
        sa.CheckConstraint("currency IN ('USD', 'VND')", name="ck_paper_groups_currency"),
        sa.CheckConstraint("end_date >= start_date", name="ck_paper_groups_dates"),
    )

    op.create_table(
        "paper_group_members",
        sa.Column(
            "group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("paper_groups.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("joined_at", _TZ, nullable=False, server_default=_NOW),
        sa.UniqueConstraint("portfolio_id", name="uq_paper_group_members_portfolio"),
    )

    op.create_table(
        "paper_orders",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("asset_id", sa.BigInteger(), sa.ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("side", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Numeric(24, 8), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("fill_session", sa.Date(), nullable=True),
        sa.Column("fill_price", sa.Numeric(24, 8), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column(
            "transaction_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        # Thời điểm máy chủ nhận lệnh (có múi giờ); cutoff của sàn áp lên giá trị này.
        sa.Column("order_time", _TZ, nullable=False, server_default=_NOW),
        sa.Column("created_at", _TZ, nullable=False, server_default=_NOW),
        sa.UniqueConstraint("transaction_id", name="uq_paper_orders_transaction_id"),
        sa.CheckConstraint("side IN ('buy', 'sell')", name="ck_paper_orders_side"),
        sa.CheckConstraint("status IN ('pending', 'filled', 'rejected')", name="ck_paper_orders_status"),
        sa.CheckConstraint("quantity > 0", name="ck_paper_orders_quantity_positive"),
    )
    op.create_index("ix_paper_orders_portfolio_status", "paper_orders", ["portfolio_id", "status"])


def _create_job_runs() -> None:
    op.create_table(
        "job_runs",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("job", sa.Text(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("started_at", _TZ, nullable=False, server_default=_NOW),
        sa.Column("finished_at", _TZ, nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.CheckConstraint("status IN ('running', 'success', 'failed')", name="ck_job_runs_status"),
    )


def upgrade() -> None:
    _create_alert_tables()
    _create_paper_tables()
    _create_job_runs()
    op.create_foreign_key(
        _FK_PORTFOLIO_GROUP,
        "portfolios",
        "paper_groups",
        ["paper_group_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def _guard_downgrade(bind: sa.engine.Connection) -> None:
    for table in _NEW_TABLES:
        count = bind.execute(sa.text(f"SELECT count(*) FROM {table}")).scalar_one()
        if count:
            raise RuntimeError(
                f"Không thể hạ cấp: bảng {table} còn {count} dòng. Xuất hoặc xóa dữ liệu trước khi hạ cấp."
            )


def downgrade() -> None:
    _guard_downgrade(op.get_bind())
    op.drop_constraint(_FK_PORTFOLIO_GROUP, "portfolios", type_="foreignkey")
    op.drop_index("ix_paper_orders_portfolio_status", table_name="paper_orders")
    op.drop_table("paper_orders")
    op.drop_table("paper_group_members")
    op.drop_table("paper_groups")
    op.drop_index("ix_notifications_user_created", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index("ix_alert_events_rule_session", table_name="alert_events")
    op.drop_table("alert_events")
    op.drop_index("ix_alert_rules_user_id", table_name="alert_rules")
    op.drop_table("alert_rules")
    op.drop_table("job_runs")
