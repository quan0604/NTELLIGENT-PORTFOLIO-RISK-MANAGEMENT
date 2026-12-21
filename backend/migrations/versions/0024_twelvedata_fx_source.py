"""Allow twelvedata as a live FX source for instruments, live_quotes, and candles."""

from alembic import op

revision = "0024_twelvedata_fx_source"
down_revision = "0023_live_quote_source"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_instruments_source", "instruments", type_="check")
    op.create_check_constraint(
        "ck_instruments_source",
        "instruments",
        "source IN ('binance_spot', 'binance_futures', 'oanda', 'twelvedata', 'simulated')",
    )
    op.drop_constraint("ck_live_quotes_source", "live_quotes", type_="check")
    op.create_check_constraint(
        "ck_live_quotes_source",
        "live_quotes",
        "source IN ('binance_spot', 'binance_futures', 'oanda', 'twelvedata', 'simulated')",
    )
    op.drop_constraint("ck_candles_source", "candles", type_="check")
    op.create_check_constraint(
        "ck_candles_source",
        "candles",
        "source IN ('simulated', 'binance_spot', 'binance_futures', 'oanda', 'twelvedata')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_candles_source", "candles", type_="check")
    op.create_check_constraint(
        "ck_candles_source",
        "candles",
        "source IN ('simulated', 'binance_spot', 'binance_futures', 'oanda')",
    )
    op.drop_constraint("ck_live_quotes_source", "live_quotes", type_="check")
    op.create_check_constraint(
        "ck_live_quotes_source",
        "live_quotes",
        "source IN ('binance_spot', 'binance_futures', 'oanda', 'simulated')",
    )
    op.drop_constraint("ck_instruments_source", "instruments", type_="check")
    op.create_check_constraint(
        "ck_instruments_source",
        "instruments",
        "source IN ('binance_spot', 'binance_futures', 'oanda', 'simulated')",
    )
