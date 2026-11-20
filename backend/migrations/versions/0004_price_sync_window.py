"""Thêm khoảng ngày yêu cầu vào price_sync_runs (T11-2, POST /admin/price-sync).

Revision ID: 0004
Revises: 0003

Thêm requested_start và requested_end, hai cột để null khi nạp CSV hoặc khi người gọi dùng khoảng mặc định theo mã.
Hai ràng buộc do PostgreSQL thực thi:
- ck_price_sync_runs_requested_pair: hai cột cùng null hoặc cùng có giá trị, và start không sau end.
- ck_price_sync_runs_csv_no_window: lượt manual_csv không có khoảng yêu cầu.
Các dòng cũ (từ 0003) nhận null cho cả hai cột, đúng với lượt nạp CSV đã có.

Thêm chỉ mục unique từng phần uq_price_sync_runs_one_running trên status WHERE status = 'running':
tại mỗi thời điểm chỉ có tối đa một lượt đang chạy, kể cả khi hai yêu cầu POST đến cùng lúc.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("price_sync_runs", sa.Column("requested_start", sa.Date(), nullable=True))
    op.add_column("price_sync_runs", sa.Column("requested_end", sa.Date(), nullable=True))
    op.create_check_constraint(
        "ck_price_sync_runs_requested_pair",
        "price_sync_runs",
        "(requested_start IS NULL) = (requested_end IS NULL) "
        "AND (requested_start IS NULL OR requested_start <= requested_end)",
    )
    op.create_check_constraint(
        "ck_price_sync_runs_csv_no_window",
        "price_sync_runs",
        "trigger <> 'manual_csv' OR requested_start IS NULL",
    )
    op.create_index(
        "uq_price_sync_runs_one_running",
        "price_sync_runs",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'running'"),
    )


def downgrade() -> None:
    op.drop_index("uq_price_sync_runs_one_running", table_name="price_sync_runs")
    op.drop_constraint("ck_price_sync_runs_csv_no_window", "price_sync_runs", type_="check")
    op.drop_constraint("ck_price_sync_runs_requested_pair", "price_sync_runs", type_="check")
    op.drop_column("price_sync_runs", "requested_end")
    op.drop_column("price_sync_runs", "requested_start")
