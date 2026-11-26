"""Thị trường, tiền tệ và tỷ giá v2 (T26, Kiến trúc v2 mục 3.1–3.3).

Revision ID: 0006_exchanges_currency
Revises: 0005_login_attempts

- Tạo `exchanges`, `trading_calendars`, `fee_schedules`, `fx_rates`.
- Nới ràng buộc USD-only của `portfolios`, `assets`, `transactions`, `price_history` thành USD|VND.
- `portfolios.kind` (real|paper) và `paper_group_id` (chưa có khoá ngoại; bảng nhóm ở 0008).
- `assets`: unique (symbol, exchange) thay cho unique symbol; `exchange` thành khoá ngoại tới
  `exchanges.mic`; thêm `lot_size`, `tick_rule_id`; `asset_type` thêm `index`.
- `transactions`: thêm `currency`, `fx_rate`, `tax`, `fx_to_currency`, `fx_to_amount`, `import_batch_id`,
  `source`; loại giao dịch thêm `stock_dividend`, `fx_exchange`.
- Dữ liệu v1 được gán mặc định: USD, sàn XNYS, portfolio `real`, nguồn `manual`, thuế 0.
  Mã sàn v1 chưa có trong danh mục seed được thêm thành dòng `Legacy` (đánh dấu rõ) để khoá ngoại không gãy.

`downgrade` chặn khi còn dữ liệu chỉ có ở v2 (danh mục VND/giấy, tài sản VND, giao dịch v2, tỷ giá),
thay vì xoá âm thầm dữ liệu.
"""

from collections.abc import Sequence
from datetime import time

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_exchanges_currency"
down_revision: str | None = "0005_login_attempts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# XSTC và HSTC là mã mô phỏng cho demo VN (dữ liệu và lịch đều mô phỏng).
_SIMULATED_MICS = frozenset({"XSTC", "HSTC"})

_SEED_EXCHANGES = (
    # mic, name, country, timezone, currency, calendar_id, close_time, default_lot_size
    ("XNYS", "New York Stock Exchange", "US", "America/New_York", "USD", "XNYS", time(16, 0), 1),
    ("XNAS", "Nasdaq", "US", "America/New_York", "USD", "XNAS", time(16, 0), 1),
    # ARCX (NYSE Arca) xuất hiện trong danh mục seed v1 (ETF); dùng lịch XNYS.
    ("ARCX", "NYSE Arca", "US", "America/New_York", "USD", "XNYS", time(16, 0), 1),
    # HOSE: giờ đóng cửa 14:45 là mốc mô phỏng của FX-6 (đặc tả 02 mục 5), không phải giờ thật.
    ("XSTC", "Sở Giao dịch Chứng khoán TP.HCM (HOSE)", "VN", "Asia/Ho_Chi_Minh", "VND", "XSTC", time(14, 45), 100),
    # HNX và UPCoM dùng chung MIC HSTC (D-T24-01); giờ đóng cửa là mốc mô phỏng.
    ("HSTC", "Sở Giao dịch Chứng khoán Hà Nội (HNX/UPCoM)", "VN", "Asia/Ho_Chi_Minh", "VND", "HSTC", time(14, 45), 100),
)


def _create_reference_tables() -> None:
    op.create_table(
        "exchanges",
        sa.Column("mic", sa.Text(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("country", sa.CHAR(2), nullable=False),
        sa.Column("timezone", sa.Text(), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("calendar_id", sa.Text(), nullable=False),
        sa.Column("close_time", sa.Time(), nullable=False),
        sa.Column("default_lot_size", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_legacy_placeholder", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default="false"),
        # Dòng placeholder của mã v1 (ví dụ 'NYSE Arca') giữ nguyên tên hiển thị v1, nên được miễn ràng buộc chữ hoa.
        sa.CheckConstraint("is_legacy_placeholder OR mic = upper(mic)", name="ck_exchanges_mic_upper"),
        sa.CheckConstraint("currency IN ('USD', 'VND')", name="ck_exchanges_currency"),
        sa.CheckConstraint("default_lot_size > 0", name="ck_exchanges_lot_size_positive"),
    )

    op.create_table(
        "trading_calendars",
        sa.Column("calendar_id", sa.Text(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("is_half_day", sa.Boolean(), nullable=False, server_default="false"),
        sa.PrimaryKeyConstraint("calendar_id", "session_date", name="pk_trading_calendars"),
    )

    op.create_table(
        "fee_schedules",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("exchange_mic", sa.Text(), sa.ForeignKey("exchanges.mic", ondelete="RESTRICT"), nullable=False),
        sa.Column("broker_code", sa.Text(), nullable=False),
        sa.Column("buy_fee_rate", sa.Numeric(12, 8), nullable=False),
        sa.Column("sell_fee_rate", sa.Numeric(12, 8), nullable=False),
        sa.Column("min_fee", sa.Numeric(24, 8), nullable=False, server_default="0"),
        sa.Column("sell_tax_rate", sa.Numeric(12, 8), nullable=False, server_default="0"),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("exchange_mic", "broker_code", "effective_from", name="uq_fee_schedules_effective"),
        sa.CheckConstraint("buy_fee_rate >= 0 AND sell_fee_rate >= 0", name="ck_fee_schedules_rates_nonneg"),
        sa.CheckConstraint("min_fee >= 0 AND sell_tax_rate >= 0", name="ck_fee_schedules_amounts_nonneg"),
    )

    op.create_table(
        "fx_rates",
        sa.Column("base", sa.CHAR(3), nullable=False),
        sa.Column("quote", sa.CHAR(3), nullable=False),
        sa.Column("rate_date", sa.Date(), nullable=False),
        sa.Column("rate", sa.Numeric(24, 8), nullable=False),
        sa.Column("source", sa.Text(), nullable=False, server_default="fixture"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default="true"),
        sa.PrimaryKeyConstraint("base", "quote", "rate_date", name="pk_fx_rates"),
        sa.CheckConstraint("base <> quote", name="ck_fx_rates_distinct"),
        sa.CheckConstraint("base IN ('USD', 'VND') AND quote IN ('USD', 'VND')", name="ck_fx_rates_currency"),
        sa.CheckConstraint("rate > 0", name="ck_fx_rates_rate_positive"),
        sa.CheckConstraint("source <> 'fixture' OR is_simulated", name="ck_fx_rates_fixture_simulated"),
    )


def _seed_exchanges() -> None:
    exchanges = sa.table(
        "exchanges",
        sa.column("mic", sa.Text()),
        sa.column("name", sa.Text()),
        sa.column("country", sa.CHAR(2)),
        sa.column("timezone", sa.Text()),
        sa.column("currency", sa.CHAR(3)),
        sa.column("calendar_id", sa.Text()),
        sa.column("close_time", sa.Time()),
        sa.column("default_lot_size", sa.Integer()),
        sa.column("is_legacy_placeholder", sa.Boolean()),
        sa.column("is_simulated", sa.Boolean()),
    )
    rows = [
        {
            "mic": mic,
            "name": name,
            "country": country,
            "timezone": tz,
            "currency": currency,
            "calendar_id": calendar,
            "close_time": close_time,
            "default_lot_size": lot,
            "is_legacy_placeholder": False,
            "is_simulated": mic in _SIMULATED_MICS,
        }
        for mic, name, country, tz, currency, calendar, close_time, lot in _SEED_EXCHANGES
    ]
    op.bulk_insert(exchanges, rows)

    # Mã sàn v1 ngoài danh mục seed: thêm dòng placeholder để khoá ngoại không gãy.
    # NASDAQ luôn được thêm vì danh mục seed v1 (seed-assets) dùng mã này cho cổ phiếu Nasdaq.
    bind = op.get_bind()
    legacy = set(
        bind.execute(
            sa.text(
                "SELECT DISTINCT a.exchange FROM assets a "
                "WHERE a.exchange NOT IN (SELECT mic FROM exchanges)"
            )
        ).scalars().all()
    )
    legacy.add("NASDAQ")
    legacy = sorted(legacy)
    if legacy:
        op.bulk_insert(
            exchanges,
            [
                {
                    "mic": code,
                    "name": f"Legacy {code}",
                    "country": "US",
                    "timezone": "America/New_York",
                    "currency": "USD",
                    "calendar_id": "XNYS",
                    "close_time": time(16, 0),
                    "default_lot_size": 1,
                    "is_legacy_placeholder": True,
                    "is_simulated": False,
                }
                for code in legacy
            ],
        )


def _alter_portfolios_up() -> None:
    op.drop_constraint("ck_portfolios_base_currency", "portfolios", type_="check")
    op.create_check_constraint("ck_portfolios_base_currency", "portfolios", "base_currency IN ('USD', 'VND')")
    op.add_column(
        "portfolios",
        sa.Column("kind", sa.Text(), nullable=False, server_default="real"),
    )
    op.create_check_constraint("ck_portfolios_kind", "portfolios", "kind IN ('real', 'paper')")
    op.add_column("portfolios", sa.Column("paper_group_id", postgresql.UUID(as_uuid=True), nullable=True))


def _alter_assets_up() -> None:
    op.drop_constraint("ck_assets_currency", "assets", type_="check")
    op.create_check_constraint("ck_assets_currency", "assets", "currency IN ('USD', 'VND')")
    op.drop_constraint("ck_assets_asset_type", "assets", type_="check")
    op.create_check_constraint(
        "ck_assets_asset_type", "assets", "asset_type IN ('stock', 'etf', 'gold_etf', 'index')"
    )
    op.drop_constraint("uq_assets_symbol", "assets", type_="unique")
    op.create_unique_constraint("uq_assets_symbol_exchange", "assets", ["symbol", "exchange"])
    op.create_foreign_key(
        "fk_assets_exchange", "assets", "exchanges", ["exchange"], ["mic"], ondelete="RESTRICT"
    )
    op.add_column("assets", sa.Column("lot_size", sa.Integer(), nullable=False, server_default="1"))
    op.create_check_constraint("ck_assets_lot_size_positive", "assets", "lot_size > 0")
    op.add_column("assets", sa.Column("tick_rule_id", sa.BigInteger(), nullable=True))


def _alter_transactions_up() -> None:
    op.add_column("transactions", sa.Column("currency", sa.CHAR(3), nullable=False, server_default="USD"))
    op.add_column("transactions", sa.Column("fx_rate", sa.Numeric(24, 8), nullable=True))
    op.add_column("transactions", sa.Column("tax", sa.Numeric(24, 8), nullable=False, server_default="0"))
    op.add_column("transactions", sa.Column("fx_to_currency", sa.CHAR(3), nullable=True))
    op.add_column("transactions", sa.Column("fx_to_amount", sa.Numeric(24, 8), nullable=True))
    op.add_column("transactions", sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("transactions", sa.Column("source", sa.Text(), nullable=False, server_default="manual"))
    op.create_check_constraint("ck_transactions_currency", "transactions", "currency IN ('USD', 'VND')")
    op.create_check_constraint(
        "ck_transactions_source", "transactions", "source IN ('manual', 'import', 'paper')"
    )
    op.create_check_constraint("ck_transactions_tax_nonneg", "transactions", "tax >= 0")
    op.create_check_constraint(
        "ck_transactions_fx_to_currency", "transactions", "fx_to_currency IS NULL OR fx_to_currency IN ('USD', 'VND')"
    )

    op.drop_constraint("ck_transactions_type", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_type",
        "transactions",
        "type IN ('deposit', 'withdrawal', 'buy', 'sell', 'fee', 'dividend', 'stock_dividend', 'fx_exchange')",
    )
    op.drop_constraint("ck_transactions_type_rules", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_type_rules",
        "transactions",
        "(type IN ('deposit', 'withdrawal', 'fee') AND amount > 0 AND asset_id IS NULL "
        "AND quantity IS NULL AND price IS NULL AND fee = 0 AND tax = 0 "
        "AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
        "OR (type IN ('buy', 'sell') AND asset_id IS NOT NULL AND quantity > 0 AND price > 0 "
        "AND fee >= 0 AND amount IS NULL AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
        "OR (type = 'dividend' AND amount > 0 AND quantity IS NULL AND price IS NULL AND fee = 0 AND tax = 0 "
        "AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
        "OR (type = 'stock_dividend' AND asset_id IS NOT NULL AND quantity > 0 AND price IS NULL "
        "AND amount IS NULL AND fee = 0 AND tax = 0 AND fx_rate IS NULL AND fx_to_currency IS NULL AND fx_to_amount IS NULL) "
        "OR (type = 'fx_exchange' AND amount > 0 AND asset_id IS NULL AND quantity IS NULL AND price IS NULL "
        "AND fee >= 0 AND tax = 0 AND fx_rate > 0 AND fx_to_currency IS NOT NULL AND fx_to_amount > 0 "
        "AND fx_to_currency <> currency)",
    )


def _alter_price_history_up() -> None:
    op.add_column("price_history", sa.Column("currency", sa.CHAR(3), nullable=False, server_default="USD"))
    op.create_check_constraint("ck_price_history_currency", "price_history", "currency IN ('USD', 'VND')")


def upgrade() -> None:
    _create_reference_tables()
    _seed_exchanges()
    _alter_portfolios_up()
    _alter_assets_up()
    _alter_transactions_up()
    _alter_price_history_up()


def _guard_downgrade(bind: sa.engine.Connection) -> None:
    checks = {
        "portfolio VND hoặc giấy": "SELECT count(*) FROM portfolios WHERE base_currency <> 'USD' OR kind <> 'real'",
        "tài sản VND": "SELECT count(*) FROM assets WHERE currency <> 'USD' OR asset_type = 'index'",
        "giao dịch v2": (
            "SELECT count(*) FROM transactions WHERE type IN ('stock_dividend', 'fx_exchange') "
            "OR currency <> 'USD' OR fx_rate IS NOT NULL OR tax <> 0 OR source <> 'manual' OR import_batch_id IS NOT NULL"
        ),
        "giá không phải USD": "SELECT count(*) FROM price_history WHERE currency <> 'USD'",
        "tỷ giá": "SELECT count(*) FROM fx_rates",
        "biểu phí": "SELECT count(*) FROM fee_schedules",
    }
    blocking = {label: bind.execute(sa.text(query)).scalar_one() for label, query in checks.items()}
    found = {label: count for label, count in blocking.items() if count}
    if found:
        raise RuntimeError(f"Không thể downgrade 0006: còn dữ liệu v2 {found}. Xóa hoặc xuất trước khi downgrade.")


def downgrade() -> None:
    bind = op.get_bind()
    _guard_downgrade(bind)

    op.drop_constraint("ck_price_history_currency", "price_history", type_="check")
    op.drop_column("price_history", "currency")

    op.drop_constraint("ck_transactions_type_rules", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_type_rules",
        "transactions",
        "(type IN ('deposit', 'withdrawal', 'fee') AND amount > 0 AND asset_id IS NULL "
        "AND quantity IS NULL AND price IS NULL AND fee = 0) "
        "OR (type IN ('buy', 'sell') AND asset_id IS NOT NULL AND quantity > 0 AND price > 0 "
        "AND fee >= 0 AND amount IS NULL) "
        "OR (type = 'dividend' AND amount > 0 AND quantity IS NULL AND price IS NULL AND fee = 0)",
    )
    op.drop_constraint("ck_transactions_type", "transactions", type_="check")
    op.create_check_constraint(
        "ck_transactions_type", "transactions", "type IN ('deposit', 'withdrawal', 'buy', 'sell', 'fee', 'dividend')"
    )
    for name in (
        "ck_transactions_fx_to_currency",
        "ck_transactions_tax_nonneg",
        "ck_transactions_source",
        "ck_transactions_currency",
    ):
        op.drop_constraint(name, "transactions", type_="check")
    for column in ("source", "import_batch_id", "fx_to_amount", "fx_to_currency", "tax", "fx_rate", "currency"):
        op.drop_column("transactions", column)

    op.drop_constraint("ck_assets_lot_size_positive", "assets", type_="check")
    op.drop_column("assets", "tick_rule_id")
    op.drop_column("assets", "lot_size")
    op.drop_constraint("fk_assets_exchange", "assets", type_="foreignkey")
    op.drop_constraint("uq_assets_symbol_exchange", "assets", type_="unique")
    op.create_unique_constraint("uq_assets_symbol", "assets", ["symbol"])
    op.drop_constraint("ck_assets_asset_type", "assets", type_="check")
    op.create_check_constraint("ck_assets_asset_type", "assets", "asset_type IN ('stock', 'etf', 'gold_etf')")
    op.drop_constraint("ck_assets_currency", "assets", type_="check")
    op.create_check_constraint("ck_assets_currency", "assets", "currency = 'USD'")

    op.drop_constraint("ck_portfolios_kind", "portfolios", type_="check")
    op.drop_column("portfolios", "paper_group_id")
    op.drop_column("portfolios", "kind")
    op.drop_constraint("ck_portfolios_base_currency", "portfolios", type_="check")
    op.create_check_constraint("ck_portfolios_base_currency", "portfolios", "base_currency = 'USD'")

    op.drop_table("fx_rates")
    op.drop_table("fee_schedules")
    op.drop_table("trading_calendars")
    op.execute(sa.text("DELETE FROM exchanges"))
    op.drop_table("exchanges")
