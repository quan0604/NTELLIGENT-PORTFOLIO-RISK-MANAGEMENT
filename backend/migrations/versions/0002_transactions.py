"""Tạo bảng assets và transactions (T08), khớp app/db/models.py và docs/tv2/erd.md.

Revision ID: 0002
Revises: 0001

Thêm so với ERD, do PostgreSQL thực thi:
- uq_transactions_portfolio_sequence: (portfolio_id, sequence) duy nhất.
- uq_transactions_portfolio_idempotency: (portfolio_id, idempotency_key) duy nhất khi khóa khác NULL.
- ck_transactions_type_rules: quy tắc trường bắt buộc và không được có theo từng loại giao dịch.
- ck_transactions_idempotency_key: khóa 8 đến 64 ký tự [A-Za-z0-9_-], hoặc NULL.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("symbol", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("asset_type", sa.Text(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("currency", sa.CHAR(3), nullable=False, server_default="USD"),
        sa.Column("exchange", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("symbol", name="uq_assets_symbol"),
        sa.CheckConstraint("symbol = upper(symbol)", name="ck_assets_symbol_upper"),
        sa.CheckConstraint("asset_type IN ('stock', 'etf', 'gold_etf')", name="ck_assets_asset_type"),
        sa.CheckConstraint("currency = 'USD'", name="ck_assets_currency"),
    )

    op.create_table(
        "transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), sa.ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("quantity", sa.Numeric(24, 8), nullable=True),
        sa.Column("price", sa.Numeric(24, 8), nullable=True),
        sa.Column("amount", sa.Numeric(24, 8), nullable=True),
        sa.Column("fee", sa.Numeric(24, 8), nullable=False, server_default="0"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=True),
        sa.Column("request_fingerprint", sa.CHAR(64), nullable=True),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("portfolio_id", "sequence", name="uq_transactions_portfolio_sequence"),
        sa.CheckConstraint("sequence >= 1", name="ck_transactions_sequence_positive"),
        sa.CheckConstraint(
            "type IN ('deposit', 'withdrawal', 'buy', 'sell', 'fee', 'dividend')",
            name="ck_transactions_type",
        ),
        sa.CheckConstraint(
            "idempotency_key IS NULL OR idempotency_key ~ '^[A-Za-z0-9_-]{8,64}$'",
            name="ck_transactions_idempotency_key",
        ),
        sa.CheckConstraint(
            "request_fingerprint IS NULL OR request_fingerprint ~ '^[0-9a-f]{64}$'",
            name="ck_transactions_request_fingerprint",
        ),
        sa.CheckConstraint(
            "(type IN ('deposit', 'withdrawal', 'fee') AND amount > 0 AND asset_id IS NULL "
            "AND quantity IS NULL AND price IS NULL AND fee = 0) "
            "OR (type IN ('buy', 'sell') AND asset_id IS NOT NULL AND quantity > 0 AND price > 0 "
            "AND fee >= 0 AND amount IS NULL) "
            "OR (type = 'dividend' AND amount > 0 AND quantity IS NULL AND price IS NULL AND fee = 0)",
            name="ck_transactions_type_rules",
        ),
    )
    op.create_index(
        "uq_transactions_portfolio_idempotency",
        "transactions",
        ["portfolio_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        "ix_transactions_portfolio_trade_date_sequence",
        "transactions",
        ["portfolio_id", "trade_date", "sequence"],
    )


def downgrade() -> None:
    op.drop_index("ix_transactions_portfolio_trade_date_sequence", table_name="transactions")
    op.drop_index("uq_transactions_portfolio_idempotency", table_name="transactions")
    op.drop_table("transactions")
    op.drop_table("assets")
