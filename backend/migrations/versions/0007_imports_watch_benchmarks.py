"""Nhập sao kê, danh sách theo dõi và chỉ số so sánh (V2B2 · T29, E3/E4/E7).

Revision ID: 0007_imports_watch_benchmarks (tên kế hoạch 0007_imports_watchlists_benchmarks dài 34 ký tự,
vượt cột alembic_version.version_num VARCHAR(32) nên rút gọn; không đổi nội dung)
Revises: 0006_1_mic_placeholder_check

- Tạo `import_templates`, `import_batches`, `watchlists`, `watchlist_items`, `benchmarks`.
- `transactions.import_batch_id` (đã có từ 0006, chưa có khóa ngoại) được gắn khóa ngoại tới `import_batches`.
  Mọi dòng hiện có đều NULL nên thêm khóa ngoại không đổi dữ liệu.
- Mẫu hệ thống có `owner_user_id` NULL; mẫu của người dùng có owner. Mã mẫu duy nhất trong phạm vi của nó.
- Không lưu tệp gốc. `import_batches.file_name` chỉ giữ tên đã làm sạch, tối đa 120 ký tự.

`staged_rows` giữ các dòng đã chuẩn hóa của lô preview (không giữ tệp gốc); xóa khi lô được ghi. Chỉ mục theo
(portfolio_id, file_sha256) không duy nhất: nhập lại cùng tệp được phép, chống trùng nằm ở khóa idempotency của từng dòng.

Downgrade xóa khóa ngoại trên transactions trước, rồi xóa các bảng theo thứ tự phụ thuộc. Không đổi dòng nào
của bảng đã có. Nếu transactions đang tham chiếu tới một lô nhập thì downgrade dừng, để không mất liên kết.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_imports_watch_benchmarks"
down_revision: str | None = "0006_1_mic_placeholder_check"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FK_TX_BATCH = "fk_transactions_import_batch_id"


def _create_import_tables() -> None:
    op.create_table(
        "import_templates",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("file_kind", sa.Text(), nullable=False),
        sa.Column("column_map", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("date_format", sa.Text(), nullable=False),
        sa.Column("decimal_sep", sa.CHAR(1), nullable=False, server_default="."),
        sa.Column(
            "owner_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("file_kind IN ('csv', 'xlsx')", name="ck_import_templates_file_kind"),
        sa.CheckConstraint("decimal_sep IN ('.', ',')", name="ck_import_templates_decimal_sep"),
        sa.CheckConstraint("code = upper(code)", name="ck_import_templates_code_upper"),
    )
    op.create_index(
        "uq_import_templates_system_code",
        "import_templates",
        ["code"],
        unique=True,
        postgresql_where=sa.text("owner_user_id IS NULL"),
    )
    op.create_index(
        "uq_import_templates_owner_code",
        "import_templates",
        ["owner_user_id", "code"],
        unique=True,
        postgresql_where=sa.text("owner_user_id IS NOT NULL"),
    )

    op.create_table(
        "import_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "template_id",
            sa.BigInteger(),
            sa.ForeignKey("import_templates.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("file_sha256", sa.CHAR(64), nullable=False),
        sa.Column("file_name", sa.String(120), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("rows_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_ok", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_error", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("staged_rows", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('preview', 'committed', 'failed')", name="ck_import_batches_status"),
        sa.CheckConstraint(
            "rows_total >= 0 AND rows_ok >= 0 AND rows_error >= 0", name="ck_import_batches_rows_nonneg"
        ),
        sa.CheckConstraint("rows_ok + rows_error <= rows_total", name="ck_import_batches_rows_sum"),
        sa.CheckConstraint("file_sha256 ~ '^[0-9a-f]{64}$'", name="ck_import_batches_sha256"),
        sa.CheckConstraint(
            "file_name IS NULL OR char_length(file_name) <= 120", name="ck_import_batches_file_name_len"
        ),
        sa.CheckConstraint(
            "(status = 'committed') = (committed_at IS NOT NULL)", name="ck_import_batches_committed_at"
        ),
    )
    op.create_index("ix_import_batches_portfolio_created", "import_batches", ["portfolio_id", "created_at"])
    op.create_index("ix_import_batches_portfolio_sha256", "import_batches", ["portfolio_id", "file_sha256"])


def _create_watchlist_tables() -> None:
    op.create_table(
        "watchlists",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("char_length(btrim(name)) > 0", name="ck_watchlists_name_nonblank"),
    )
    op.create_index("uq_watchlists_user_lower_name", "watchlists", ["user_id", sa.text("lower(name)")], unique=True)

    op.create_table(
        "watchlist_items",
        sa.Column(
            "watchlist_id",
            sa.BigInteger(),
            sa.ForeignKey("watchlists.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("asset_id", sa.BigInteger(), sa.ForeignKey("assets.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_watchlist_items_asset_id", "watchlist_items", ["asset_id"])


def _create_benchmarks() -> None:
    op.create_table(
        "benchmarks",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), sa.ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False),
        sa.UniqueConstraint("code", name="uq_benchmarks_code"),
        sa.UniqueConstraint("asset_id", name="uq_benchmarks_asset_id"),
        sa.CheckConstraint("code IN ('VNINDEX', 'VN30', 'SPX')", name="ck_benchmarks_code"),
        sa.CheckConstraint("currency IN ('USD', 'VND')", name="ck_benchmarks_currency"),
    )


def upgrade() -> None:
    _create_import_tables()
    _create_watchlist_tables()
    _create_benchmarks()
    op.create_foreign_key(
        _FK_TX_BATCH,
        "transactions",
        "import_batches",
        ["import_batch_id"],
        ["id"],
        ondelete="SET NULL",
    )


def _guard_downgrade(bind: sa.engine.Connection) -> None:
    linked = bind.execute(sa.text("SELECT count(*) FROM transactions WHERE import_batch_id IS NOT NULL")).scalar_one()
    if linked:
        raise RuntimeError(
            f"Không thể hạ cấp: còn {linked} giao dịch gắn với lô nhập. Xóa hoặc giữ nguyên trước khi hạ cấp."
        )


def downgrade() -> None:
    _guard_downgrade(op.get_bind())
    op.drop_constraint(_FK_TX_BATCH, "transactions", type_="foreignkey")
    op.drop_table("benchmarks")
    op.drop_index("ix_watchlist_items_asset_id", table_name="watchlist_items")
    op.drop_table("watchlist_items")
    op.drop_index("uq_watchlists_user_lower_name", table_name="watchlists")
    op.drop_table("watchlists")
    op.drop_index("ix_import_batches_portfolio_sha256", table_name="import_batches")
    op.drop_index("ix_import_batches_portfolio_created", table_name="import_batches")
    op.drop_table("import_batches")
    op.drop_index("uq_import_templates_owner_code", table_name="import_templates")
    op.drop_index("uq_import_templates_system_code", table_name="import_templates")
    op.drop_table("import_templates")
