"""Add oanda source for instruments/candles and lifecycle columns for economic_events."""

from alembic import op
import sqlalchemy as sa

revision = "0022_fx_usd_live_sources"
down_revision = "0021_password_reset_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_instruments_source", "instruments", type_="check")
    op.create_check_constraint(
        "ck_instruments_source",
        "instruments",
        "source IN ('binance_spot', 'binance_futures', 'oanda', 'simulated')",
    )
    op.drop_constraint("ck_candles_source", "candles", type_="check")
    op.create_check_constraint(
        "ck_candles_source",
        "candles",
        "source IN ('simulated', 'binance_spot', 'binance_futures', 'oanda')",
    )

    op.add_column("economic_events", sa.Column("provider", sa.Text(), nullable=True))
    op.add_column("economic_events", sa.Column("provider_event_id", sa.Text(), nullable=True))
    op.add_column("economic_events", sa.Column("period", sa.Text(), nullable=True))
    op.add_column("economic_events", sa.Column("status", sa.Text(), nullable=True))
    op.add_column("economic_events", sa.Column("revised_actual", sa.Numeric(24, 8), nullable=True))
    op.add_column("economic_events", sa.Column("source_url", sa.Text(), nullable=True))
    op.add_column("economic_events", sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("economic_events", sa.Column("received_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        "ck_economic_events_status",
        "economic_events",
        "status IS NULL OR status IN ('scheduled', 'awaiting_release', 'released', 'cancelled')",
    )
    op.drop_constraint("uq_economic_events_code_release", "economic_events", type_="unique")
    op.create_index(
        "uq_economic_events_code_release",
        "economic_events",
        ["code", "release_at"],
        unique=True,
        postgresql_where=sa.text("is_simulated IS TRUE"),
    )
    op.create_index(
        "uq_economic_events_provider_event_id",
        "economic_events",
        ["provider", "provider_event_id"],
        unique=True,
        postgresql_where=sa.text("provider IS NOT NULL AND provider_event_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_economic_events_provider_event_id", table_name="economic_events")
    op.drop_index("uq_economic_events_code_release", table_name="economic_events")
    op.create_unique_constraint("uq_economic_events_code_release", "economic_events", ["code", "release_at"])
    op.drop_constraint("ck_economic_events_status", "economic_events", type_="check")
    op.drop_column("economic_events", "received_at")
    op.drop_column("economic_events", "source_updated_at")
    op.drop_column("economic_events", "source_url")
    op.drop_column("economic_events", "revised_actual")
    op.drop_column("economic_events", "status")
    op.drop_column("economic_events", "period")
    op.drop_column("economic_events", "provider_event_id")
    op.drop_column("economic_events", "provider")

    op.drop_constraint("ck_candles_source", "candles", type_="check")
    op.create_check_constraint(
        "ck_candles_source",
        "candles",
        "source IN ('simulated', 'binance_spot', 'binance_futures')",
    )
    op.drop_constraint("ck_instruments_source", "instruments", type_="check")
    op.create_check_constraint(
        "ck_instruments_source",
        "instruments",
        "source IN ('binance_spot', 'binance_futures', 'simulated')",
    )
