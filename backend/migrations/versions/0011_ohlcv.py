"""Giá mở, cao, thấp và khối lượng cho biểu đồ nến (v3).

Revision ID: 0011_ohlcv
Revises: 0010_price_rules

- Thêm open, high, low (NUMERIC(24,8)) và volume (BIGINT) vào price_history, đều nullable: dữ liệu cũ không phải sửa.
- Thêm ba ràng buộc CHECK khi có giá trị. Cột close và các ràng buộc cũ giữ nguyên.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_ohlcv"
down_revision: str | None = "0010_price_rules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECKS = {
    "ck_price_history_ohlc_positive": "(open IS NULL OR open > 0) AND (high IS NULL OR high > 0) AND (low IS NULL OR low > 0)",
    "ck_price_history_high_low": "high IS NULL OR low IS NULL OR high >= low",
    "ck_price_history_volume_nonneg": "volume IS NULL OR volume >= 0",
}


def upgrade() -> None:
    for name in ("open", "high", "low"):
        op.add_column("price_history", sa.Column(name, sa.Numeric(24, 8), nullable=True))
    op.add_column("price_history", sa.Column("volume", sa.BigInteger(), nullable=True))
    for name, expression in CHECKS.items():
        op.create_check_constraint(name, "price_history", expression)


def downgrade() -> None:
    for name in CHECKS:
        op.drop_constraint(name, "price_history", type_="check")
    for name in ("volume", "low", "high", "open"):
        op.drop_column("price_history", name)
