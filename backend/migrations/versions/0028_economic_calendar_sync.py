"""Track the last successfully committed economic calendar snapshot."""

import sqlalchemy as sa
from alembic import op

revision = "0028_economic_calendar_sync"
down_revision = "0027_v3_ai_chat_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("economic_events", sa.Column("release_time_estimated", sa.Boolean(), nullable=True))
    op.create_table(
        "economic_calendar_sync",
        sa.Column("provider", sa.Text(), primary_key=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("economic_calendar_sync")
    op.drop_column("economic_events", "release_time_estimated")
