"""Per-user notification preferences."""

from alembic import op
import sqlalchemy as sa

revision = "0019_user_prefs"
down_revision = "0018_chart_drawings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("notify_email", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("users", sa.Column("notify_in_app", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    op.drop_column("users", "notify_in_app")
    op.drop_column("users", "notify_email")
