"""Merge the email/password and market-data migration branches."""

from alembic import op

revision = "0025_merge_chatbot_fx_heads"
down_revision = ("0022_password_reset", "0024_twelvedata_fx_source")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Both branches are schema-complete before this revision. The password reset
    # table is created idempotently by both branches because they share revision
    # history from 0020 and may be applied in either order.
    pass


def downgrade() -> None:
    # This is a graph-only merge revision; child migrations own all schema changes.
    pass
