"""Per-user saved IPRM scripts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0020_user_scripts"
down_revision = "0019_user_prefs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_scripts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("char_length(btrim(name)) >= 1 AND char_length(name) <= 80", name="ck_user_scripts_name_len"),
        sa.CheckConstraint("octet_length(code) <= 32768", name="ck_user_scripts_code_bytes"),
        sa.CheckConstraint("kind IN ('indicator', 'strategy')", name="ck_user_scripts_kind"),
    )
    op.create_index("ix_user_scripts_user_updated", "user_scripts", ["user_id", "updated_at"])


def downgrade() -> None:
    op.drop_index("ix_user_scripts_user_updated", table_name="user_scripts")
    op.drop_table("user_scripts")
