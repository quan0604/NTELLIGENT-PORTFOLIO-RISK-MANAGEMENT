"""Add source column to live_quotes to prevent simulated/OANDA misattribution."""

from alembic import op
import sqlalchemy as sa

revision = "0023_live_quote_source"
down_revision = "0022_fx_usd_live_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("live_quotes", sa.Column("source", sa.Text(), nullable=True))
    op.execute(
        """
        UPDATE live_quotes AS q
        SET source = CASE
            WHEN q.state = 'simulated' THEN 'simulated'
            ELSE COALESCE(
                (SELECT i.source FROM instruments AS i WHERE i.id = q.instrument_id),
                'simulated'
            )
        END
        """
    )
    op.alter_column("live_quotes", "source", nullable=False, server_default=sa.text("'simulated'"))
    op.create_check_constraint(
        "ck_live_quotes_source",
        "live_quotes",
        "source IN ('binance_spot', 'binance_futures', 'oanda', 'simulated')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_live_quotes_source", "live_quotes", type_="check")
    op.drop_column("live_quotes", "source")
