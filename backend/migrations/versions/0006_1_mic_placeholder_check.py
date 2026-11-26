"""Đưa constraint mã sàn của DB đã chạy 0006 cũ về định nghĩa 0006 hiện hành (V2B1-IMP-4 D3).

Revision ID: 0006_1_mic_placeholder_check
Revises: 0006_exchanges_currency

- 0006 cũ tạo `ck_exchanges_mic_upper` là `mic = upper(mic)`. Dòng placeholder của mã v1 có tên hiển thị như
  'NYSE Arca' (có khoảng trắng) không qua được, nên nâng cấp dừng.
- 0006 đã sửa thêm vế `is_legacy_placeholder OR` cho luồng nâng cấp mới từ 0005.
- DB đã ghi nhận 0006 thì Alembic không chạy lại 0006, nên revision này đưa constraint của DB đó về định nghĩa
  hiện hành.

Idempotent: nếu constraint đã có vế `is_legacy_placeholder` (DB đi từ 0005 qua 0006 đã sửa) thì không làm gì.
Không xóa và không đổi dữ liệu: nới constraint không làm dòng nào thành không hợp lệ. Sàn thường vẫn bắt buộc chữ hoa.
Downgrade đưa constraint về đúng định nghĩa 0006 hiện hành (cùng thao tác), không xóa dòng placeholder.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_1_mic_placeholder_check"
down_revision: str | None = "0006_exchanges_currency"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CONSTRAINT = "ck_exchanges_mic_upper"
_CURRENT_EXPRESSION = "is_legacy_placeholder OR mic = upper(mic)"


def _constraint_definition(bind: sa.engine.Connection) -> str:
    definition = bind.execute(
        sa.text(
            "SELECT pg_get_constraintdef(c.oid) FROM pg_constraint c"
            " WHERE c.conrelid = 'exchanges'::regclass AND c.conname = :name"
        ),
        {"name": _CONSTRAINT},
    ).scalar_one_or_none()
    if definition is None:
        raise RuntimeError(f"Thiếu {_CONSTRAINT} trên exchanges: DB không ở đúng revision 0006.")
    return definition


def _ensure_current_definition() -> None:
    bind = op.get_bind()
    if "is_legacy_placeholder" in _constraint_definition(bind):
        return  # đã đúng định nghĩa hiện hành
    op.drop_constraint(_CONSTRAINT, "exchanges", type_="check")
    op.create_check_constraint(_CONSTRAINT, "exchanges", _CURRENT_EXPRESSION)


def upgrade() -> None:
    _ensure_current_definition()


def downgrade() -> None:
    # Về đúng định nghĩa 0006 hiện hành. Không xóa dòng nào, kể cả dòng placeholder.
    _ensure_current_definition()
