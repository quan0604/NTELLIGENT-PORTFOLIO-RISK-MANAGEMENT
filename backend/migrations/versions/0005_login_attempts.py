"""Bảng đếm đăng nhập sai cho email chưa đăng ký và tài khoản bị vô hiệu hóa (T17-IMP-3).

Revision ID: 0005
Revises: 0004

Khóa chính là HMAC-SHA256(SECRET_KEY, email chuẩn hóa) — 32 byte, không lưu email dạng rõ.
Tài khoản có thật đang hoạt động vẫn dùng users.failed_login_count và users.locked_until.
Chỉ mục trên updated_at để lệnh dọn purge-login-attempts quét nhanh.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_login_attempts"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "login_attempts",
        sa.Column("key_hash", sa.LargeBinary(length=32), primary_key=True),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("failed_count >= 0", name="ck_login_attempts_failed_count_nonneg"),
    )
    op.create_index("ix_login_attempts_updated_at", "login_attempts", ["updated_at"])


def downgrade() -> None:
    op.drop_index("ix_login_attempts_updated_at", table_name="login_attempts")
    op.drop_table("login_attempts")
