"""Add persistent AI chat sessions and messages tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0027_v3_ai_chat_sessions"
down_revision = "0026_v3_phone_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_chat_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=16), nullable=False, server_default="drawer"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("channel IN ('drawer', 'script')", name="ck_ai_chat_sessions_channel"),
    )
    op.create_index(
        "ix_ai_chat_sessions_user_channel_updated",
        "ai_chat_sessions",
        ["user_id", "channel", "updated_at"],
    )

    op.create_table(
        "ai_chat_messages",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ai_chat_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_ai_chat_messages_role"),
    )
    op.create_index(
        "ix_ai_chat_messages_session_id_id",
        "ai_chat_messages",
        ["session_id", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_chat_messages_session_id_id", table_name="ai_chat_messages")
    op.drop_table("ai_chat_messages")
    op.drop_index("ix_ai_chat_sessions_user_channel_updated", table_name="ai_chat_sessions")
    op.drop_table("ai_chat_sessions")
