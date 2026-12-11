"""Thêm bốn loại cảnh báo theo chỉ báo (v3).

Revision ID: 0013_alert_indicator_kinds
Revises: 0012_economic_events

- Mở rộng ck_alert_rules_kind với price_above_sma, price_below_sma, rsi_above, rsi_below.
- Downgrade xóa quy tắc của bốn loại mới trước khi thu hẹp ràng buộc. Lịch sử alert_events của chúng bị xóa theo
  (ON DELETE CASCADE). Quy tắc và lịch sử của các loại cũ không bị đụng tới.
- Thông báo trong ứng dụng không có khóa về quy tắc nên không bị xóa khi downgrade.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0013_alert_indicator_kinds"
down_revision: str | None = "0012_economic_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = "'weight_above', 'drawdown_below', 'price_change', 'missing_price', 'sync_failed'"
NEW = "'price_above_sma', 'price_below_sma', 'rsi_above', 'rsi_below'"


def upgrade() -> None:
    op.drop_constraint("ck_alert_rules_kind", "alert_rules", type_="check")
    op.create_check_constraint("ck_alert_rules_kind", "alert_rules", f"kind IN ({OLD}, {NEW})")


def downgrade() -> None:
    op.execute(f"DELETE FROM alert_rules WHERE kind IN ({NEW})")
    op.drop_constraint("ck_alert_rules_kind", "alert_rules", type_="check")
    op.create_check_constraint("ck_alert_rules_kind", "alert_rules", f"kind IN ({OLD})")
