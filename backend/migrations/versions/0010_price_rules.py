"""Quy tắc giá có hiệu lực cho lệnh giấy (V2-T31): bước giá, biên độ, lô và ngày hiệu lực.

Revision ID: 0010_price_rules
Revises: 0009_reports_ai

- Tạo `price_rule_sets` (quy tắc theo sàn, loại tài sản, loại phiên, có hiệu lực từ đến) và `price_tick_bands`
  (các vùng bước giá của quy tắc).
- Seed XSTC, phiên thường, cho `stock` và `etf`, theo QĐ 22/QĐ-HĐTV ngày 16/03/2026, Điều 2 (hiệu lực từ ngày ký),
  Điều 32 và Phụ lục III mục 1.1–1.3. Cổ phiếu: bước 10 dưới 10.000, 50 từ 10.000 đến dưới 50.000, 100 từ 50.000
  trở lên. ETF: bước 10 mọi mức giá. Cả hai: lô 100, biên độ ±7%. Nguồn đầy đủ ở docs/tv3/v2/nguon-t31.md.
- Không đổi bảng nào đã có. Downgrade xóa hai bảng mới; không đụng dữ liệu của các bảng cũ.
"""

from collections.abc import Sequence
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision: str = "0010_price_rules"
down_revision: str | None = "0009_reports_ai"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SOURCE = "QĐ 22/QĐ-HĐTV 16/03/2026 Điều 2, Điều 32, Phụ lục III mục 1.1–1.3"
_EFFECTIVE_FROM = "2026-03-16"
# (loại tài sản, lô, biên độ, các vùng (min_price, tick))
_SEED: tuple[tuple[str, int, Decimal, tuple[tuple[Decimal, Decimal], ...]], ...] = (
    (
        "stock",
        100,
        Decimal("0.07"),
        (
            (Decimal("0"), Decimal("10")),
            (Decimal("10000"), Decimal("50")),
            (Decimal("50000"), Decimal("100")),
        ),
    ),
    ("etf", 100, Decimal("0.07"), ((Decimal("0"), Decimal("10")),)),
)


def upgrade() -> None:
    op.create_table(
        "price_rule_sets",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("exchange_mic", sa.Text(), sa.ForeignKey("exchanges.mic", ondelete="RESTRICT"), nullable=False),
        sa.Column("asset_type", sa.Text(), nullable=False),
        sa.Column("session_kind", sa.Text(), nullable=False, server_default="regular"),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("lot_size", sa.Integer(), nullable=False),
        sa.Column("band_pct", sa.Numeric(6, 4), nullable=False),
        sa.Column("source_ref", sa.Text(), nullable=False),
        sa.UniqueConstraint("exchange_mic", "asset_type", "session_kind", "effective_from",
                            name="uq_price_rule_sets_scope_from"),
        sa.CheckConstraint("asset_type IN ('stock', 'etf')", name="ck_price_rule_sets_asset_type"),
        sa.CheckConstraint("session_kind IN ('regular')", name="ck_price_rule_sets_session_kind"),
        sa.CheckConstraint("lot_size > 0", name="ck_price_rule_sets_lot_size_positive"),
        sa.CheckConstraint("band_pct > 0 AND band_pct < 1", name="ck_price_rule_sets_band_pct_range"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to > effective_from",
                           name="ck_price_rule_sets_effective_order"),
    )
    op.create_table(
        "price_tick_bands",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("rule_set_id", sa.BigInteger(),
                  sa.ForeignKey("price_rule_sets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("min_price", sa.Numeric(24, 8), nullable=False),
        sa.Column("tick", sa.Numeric(24, 8), nullable=False),
        sa.UniqueConstraint("rule_set_id", "min_price", name="uq_price_tick_bands_rule_min"),
        sa.CheckConstraint("min_price >= 0", name="ck_price_tick_bands_min_nonnegative"),
        sa.CheckConstraint("tick > 0", name="ck_price_tick_bands_tick_positive"),
    )

    conn = op.get_bind()
    for asset_type, lot_size, band_pct, bands in _SEED:
        rule_id = conn.execute(
            sa.text(
                "INSERT INTO price_rule_sets (exchange_mic, asset_type, session_kind, effective_from, lot_size,"
                " band_pct, source_ref)"
                " VALUES ('XSTC', :asset_type, 'regular', CAST(:effective_from AS date), :lot_size, :band_pct,"
                " :source_ref) RETURNING id"
            ),
            {
                "asset_type": asset_type,
                "effective_from": _EFFECTIVE_FROM,
                "lot_size": lot_size,
                "band_pct": band_pct,
                "source_ref": _SOURCE,
            },
        ).scalar_one()
        for min_price, tick in bands:
            conn.execute(
                sa.text(
                    "INSERT INTO price_tick_bands (rule_set_id, min_price, tick) VALUES (:rule_id, :min_price, :tick)"
                ),
                {"rule_id": rule_id, "min_price": min_price, "tick": tick},
            )


def downgrade() -> None:
    op.drop_table("price_tick_bands")
    op.drop_table("price_rule_sets")
