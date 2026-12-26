"""Add Vietnam phone authentication columns, challenges, and rate buckets."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0026_v3_phone_auth"
down_revision = "0025_merge_chatbot_fx_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone_e164", sa.String(length=16), nullable=True))
    op.add_column("users", sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        "ck_users_phone_verified_pair",
        "users",
        "(phone_e164 IS NULL) = (phone_verified_at IS NULL)",
    )
    op.create_check_constraint(
        "ck_users_phone_e164_vn",
        "users",
        r"phone_e164 IS NULL OR phone_e164 ~ '^\+84[0-9]{9}$'",
    )
    op.create_index(
        "uq_users_phone_e164",
        "users",
        ["phone_e164"],
        unique=True,
        postgresql_where=sa.text("phone_e164 IS NOT NULL"),
    )

    op.create_table(
        "phone_challenges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("phone_e164", sa.String(length=16), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("sms_code_hmac", sa.CHAR(length=64), nullable=False),
        sa.Column("email_code_hmac", sa.CHAR(length=64), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sms_status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("email_status", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("purpose IN ('registration', 'password_reset')", name="ck_phone_challenges_purpose"),
        sa.CheckConstraint(r"phone_e164 ~ '^\+84[0-9]{9}$'", name="ck_phone_challenges_phone_vn"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_phone_challenges_attempt_count_nonneg"),
        sa.CheckConstraint("max_attempts >= 1", name="ck_phone_challenges_max_attempts_pos"),
        sa.CheckConstraint(
            "sms_status IN ('pending', 'accepted', 'rejected', 'unknown')",
            name="ck_phone_challenges_sms_status",
        ),
        sa.CheckConstraint(
            "email_status IS NULL OR email_status IN ('pending', 'accepted', 'rejected')",
            name="ck_phone_challenges_email_status",
        ),
        sa.CheckConstraint(
            "(purpose = 'registration' AND email IS NOT NULL AND email_code_hmac IS NOT NULL "
            "AND email_status IS NOT NULL AND user_id IS NULL) OR "
            "(purpose = 'password_reset' AND user_id IS NOT NULL AND email IS NULL "
            "AND email_code_hmac IS NULL AND email_status IS NULL)",
            name="ck_phone_challenges_purpose_fields",
        ),
    )
    op.create_index(
        "uq_phone_challenges_active_phone_purpose",
        "phone_challenges",
        ["phone_e164", "purpose"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL AND invalidated_at IS NULL"),
    )
    op.create_index(
        "ix_phone_challenges_user_id",
        "phone_challenges",
        ["user_id"],
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )
    op.create_index("ix_phone_challenges_expires_at", "phone_challenges", ["expires_at"])

    op.create_table(
        "phone_rate_buckets",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("identifier_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_event_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("scope", "identifier_hash", "window_start", name="uq_phone_rate_buckets_scope_id_window"),
        sa.CheckConstraint(
            "scope IN ('send_phone', 'send_ip', 'send_email', 'verify_phone', 'verify_ip', 'send_phone_cooldown')",
            name="ck_phone_rate_buckets_scope",
        ),
        sa.CheckConstraint("count >= 0", name="ck_phone_rate_buckets_count_nonneg"),
        sa.CheckConstraint("window_end > window_start", name="ck_phone_rate_buckets_window_order"),
    )
    op.create_index("ix_phone_rate_buckets_window_end", "phone_rate_buckets", ["window_end"])


def downgrade() -> None:
    op.drop_index("ix_phone_rate_buckets_window_end", table_name="phone_rate_buckets")
    op.drop_table("phone_rate_buckets")

    op.drop_index("ix_phone_challenges_expires_at", table_name="phone_challenges")
    op.drop_index("ix_phone_challenges_user_id", table_name="phone_challenges")
    op.drop_index("uq_phone_challenges_active_phone_purpose", table_name="phone_challenges")
    op.drop_table("phone_challenges")

    op.drop_index("uq_users_phone_e164", table_name="users")
    op.drop_constraint("ck_users_phone_e164_vn", "users", type_="check")
    op.drop_constraint("ck_users_phone_verified_pair", "users", type_="check")
    op.drop_column("users", "phone_verified_at")
    op.drop_column("users", "phone_e164")
