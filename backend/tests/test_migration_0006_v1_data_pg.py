"""Migration 0006 trên dữ liệu v1 (T26): số dòng trước/sau khớp, mặc định v1 giữ nguyên, downgrade có chốt chặn.

Cần PostgreSQL (DATABASE_URL_TEST). Dữ liệu v1 được nạp bằng SQL trực tiếp ở revision 0005.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from datetime import date, datetime, timezone
from typing import Any

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests.conftest import (
    _alembic_config,
    create_test_schema,
    drop_test_schema,
    make_schema_engine,
)
from tests.contract import assert_matches_contract

pytestmark = pytest.mark.postgres

COUNT_SQL = {
    "portfolios": "SELECT count(*) FROM portfolios",
    "assets": "SELECT count(*) FROM assets",
    "transactions": "SELECT count(*) FROM transactions",
    "price_history": "SELECT count(*) FROM price_history",
}


@pytest.fixture
def schema_engine() -> Iterator[object]:
    schema = create_test_schema()
    engine = make_schema_engine(schema)
    try:
        yield engine
    finally:
        engine.dispose()
        drop_test_schema(schema)


def _migrate(engine: object, target: str) -> None:
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, target)
        conn.commit()


def _downgrade(engine: object, target: str) -> None:
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, target)
        conn.commit()


def _counts(engine: object) -> dict[str, int]:
    with engine.connect() as conn:  # type: ignore[attr-defined]
        return {name: conn.execute(text(sql)).scalar_one() for name, sql in COUNT_SQL.items()}


def _seed_v1(engine: object) -> dict[str, object]:
    """Nạp dữ liệu giống v1 (mã NYSE và mã NASDAQ ngoài danh mục seed, danh mục USD, giao dịch và giá)."""

    user_id = uuid.uuid4()
    portfolio_id = uuid.uuid4()
    now = datetime(2026, 10, 15, tzinfo=timezone.utc)
    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text(
                "INSERT INTO users (id, email, password_hash, display_name, role, is_active, failed_login_count,"
                " created_at, updated_at) VALUES (:id, 'v1@example.com', 'h', 'v1', 'user', true, 0, :now, :now)"
            ),
            {"id": user_id, "now": now},
        )
        conn.execute(
            text(
                "INSERT INTO portfolios (id, user_id, name, base_currency, last_sequence, created_at, updated_at)"
                " VALUES (:id, :uid, 'Danh mục v1', 'USD', 3, :now, :now)"
            ),
            {"id": portfolio_id, "uid": user_id, "now": now},
        )
        asset_ids = {}
        for symbol, exchange in (("AAPL", "XNYS"), ("MSFT", "NASDAQ")):
            asset_ids[symbol] = conn.execute(
                text(
                    "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active)"
                    " VALUES (:s, :s, 'stock', 'USD', :x, true) RETURNING id"
                ),
                {"s": symbol, "x": exchange},
            ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, amount, fee, created_by, created_at)"
                " VALUES (:id, :pid, 1, '2026-10-13', 'deposit', 1000, 0, :uid, :now)"
            ),
            {"id": uuid.uuid4(), "pid": portfolio_id, "uid": user_id, "now": now},
        )
        conn.execute(
            text(
                "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, asset_id, quantity, price, fee,"
                " created_by, created_at) VALUES (:id, :pid, 2, '2026-10-14', 'buy', :aid, 10, 100, 0.15, :uid, :now)"
            ),
            {"id": uuid.uuid4(), "pid": portfolio_id, "aid": asset_ids["AAPL"], "uid": user_id, "now": now},
        )
        conn.execute(
            text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, updated_at)"
                " VALUES (:aid, '2026-10-14', 100, 'csv', false, :now)"
            ),
            {"aid": asset_ids["AAPL"], "now": now},
        )
    return {"user_id": user_id, "portfolio_id": portfolio_id, "asset_ids": asset_ids}


def test_v1_rows_survive_upgrade_with_v1_defaults(schema_engine: object) -> None:
    engine = schema_engine
    _migrate(engine, "0005_login_attempts")
    _seed_v1(engine)
    before = _counts(engine)
    assert before == {"portfolios": 1, "assets": 2, "transactions": 2, "price_history": 1}

    _migrate(engine, "head")
    assert _counts(engine) == before

    with engine.connect() as conn:  # type: ignore[attr-defined]
        kind, base = conn.execute(text("SELECT kind, base_currency FROM portfolios")).one()
        assert (kind, base) == ("real", "USD")
        currencies = conn.execute(text("SELECT DISTINCT currency FROM assets")).scalars().all()
        assert currencies == ["USD"]
        lot = conn.execute(text("SELECT DISTINCT lot_size FROM assets")).scalars().all()
        assert lot == [1]
        tx = conn.execute(
            text("SELECT DISTINCT currency, source, tax, fx_rate FROM transactions")
        ).all()
        assert tx == [("USD", "manual", 0, None)]
        price_currency = conn.execute(text("SELECT DISTINCT currency FROM price_history")).scalars().all()
        assert price_currency == ["USD"]
        legacy = conn.execute(
            text("SELECT mic, is_legacy_placeholder FROM exchanges WHERE mic IN ('XNYS', 'NASDAQ') ORDER BY mic")
        ).all()
        assert legacy == [("NASDAQ", True), ("XNYS", False)]


def test_exchange_foreign_key_and_v2_checks_are_enforced(schema_engine: object) -> None:
    engine = schema_engine
    _migrate(engine, "0005_login_attempts")
    seeded = _seed_v1(engine)
    _migrate(engine, "head")

    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text("INSERT INTO assets (symbol, name, asset_type, currency, exchange) VALUES ('VNM', 'VNM', 'stock', 'VND', 'XSTC')")
        )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:  # type: ignore[attr-defined]
            conn.execute(
                text("INSERT INTO assets (symbol, name, asset_type, currency, exchange) VALUES ('ZZZ', 'ZZZ', 'stock', 'USD', 'NOSUCH')")
            )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:  # type: ignore[attr-defined]
            conn.execute(
                text("INSERT INTO assets (symbol, name, asset_type, currency, exchange) VALUES ('AAPL', 'dup', 'stock', 'USD', 'XNYS')")
            )
    # Cùng mã ở sàn khác là hợp lệ (unique (symbol, exchange)).
    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text("INSERT INTO assets (symbol, name, asset_type, currency, exchange) VALUES ('AAPL', 'AAPL', 'stock', 'USD', 'XNAS')")
        )

    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text("INSERT INTO portfolios (id, user_id, name, base_currency, kind, created_at, updated_at)"
                 " VALUES (:id, :uid, 'VND', 'VND', 'real', now(), now())"),
            {"id": uuid.uuid4(), "uid": seeded["user_id"]},
        )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:  # type: ignore[attr-defined]
            conn.execute(
                text("INSERT INTO portfolios (id, user_id, name, base_currency, kind, created_at, updated_at)"
                     " VALUES (:id, :uid, 'EUR', 'EUR', 'real', now(), now())"),
                {"id": uuid.uuid4(), "uid": seeded["user_id"]},
            )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:  # type: ignore[attr-defined]
            conn.execute(
                text("INSERT INTO portfolios (id, user_id, name, base_currency, kind, created_at, updated_at)"
                     " VALUES (:id, :uid, 'Giấy lạ', 'USD', 'demo', now(), now())"),
                {"id": uuid.uuid4(), "uid": seeded["user_id"]},
            )

    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text(
                "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, amount, fee, tax, currency,"
                " fx_rate, fx_to_currency, fx_to_amount, created_by, created_at)"
                " SELECT :id, id, 9, '2026-10-20', 'fx_exchange', 254000000, 0, 0, 'VND', 25400, 'USD', 10000,"
                " :uid, now() FROM portfolios WHERE name = 'Danh mục v1'"
            ),
            {"id": uuid.uuid4(), "uid": seeded["user_id"]},
        )
    with pytest.raises(IntegrityError):
        with engine.begin() as conn:  # type: ignore[attr-defined]
            conn.execute(
                text(
                    "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, amount, fee, tax, currency,"
                    " created_by, created_at) SELECT :id, id, 10, '2026-10-20', 'fx_exchange', 1, 0, 0, 'VND',"
                    " :uid, now() FROM portfolios WHERE name = 'Danh mục v1'"
                ),
                {"id": uuid.uuid4(), "uid": seeded["user_id"]},
            )


def test_downgrade_restores_v1_rows_and_refuses_when_v2_data_exists(schema_engine: object) -> None:
    engine = schema_engine
    _migrate(engine, "0005_login_attempts")
    seeded = _seed_v1(engine)
    before = _counts(engine)
    _migrate(engine, "head")

    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text("INSERT INTO portfolios (id, user_id, name, base_currency, kind, created_at, updated_at)"
                 " VALUES (:id, :uid, 'VND v2', 'VND', 'real', now(), now())"),
            {"id": uuid.uuid4(), "uid": seeded["user_id"]},
        )
    with pytest.raises(RuntimeError, match="Không thể downgrade 0006"):
        _downgrade(engine, "0005_login_attempts")

    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(text("DELETE FROM portfolios WHERE base_currency = 'VND'"))
    _downgrade(engine, "0005_login_attempts")
    counts_after = _counts(engine)
    assert counts_after["portfolios"] == before["portfolios"]
    assert counts_after["assets"] == before["assets"]
    assert counts_after["transactions"] == before["transactions"]
    assert counts_after["price_history"] == before["price_history"]
    with engine.connect() as conn:  # type: ignore[attr-defined]
        tables = set(conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")).scalars())
    assert not {"exchanges", "fx_rates", "fee_schedules", "trading_calendars"} & tables


class _Response:
    """Phản hồi tối thiểu để kiểm assert_matches_contract trên payload dựng trực tiếp từ service."""

    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload
        self.content = json.dumps(payload).encode("utf-8")
        self.text = self.content.decode("utf-8")

    def json(self) -> dict[str, Any]:
        return self._payload


def _seed_nyse_arca_v1(engine: object) -> dict[str, object]:
    """Dữ liệu v1 trước 0006: mã SPY có sàn là tên hiển thị 'NYSE Arca' (chưa đổi sang MIC ARCX), một lệnh mua."""
    user_id = uuid.uuid4()
    portfolio_id = uuid.uuid4()
    now = datetime(2026, 10, 15, tzinfo=timezone.utc)
    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text(
                "INSERT INTO users (id, email, password_hash, display_name, role, is_active, failed_login_count,"
                " created_at, updated_at) VALUES (:id, 'arca@example.com', 'h', 'arca', 'user', true, 0, :now, :now)"
            ),
            {"id": user_id, "now": now},
        )
        conn.execute(
            text(
                "INSERT INTO portfolios (id, user_id, name, base_currency, last_sequence, created_at, updated_at)"
                " VALUES (:id, :uid, 'Danh mục NYSE Arca', 'USD', 2, :now, :now)"
            ),
            {"id": portfolio_id, "uid": user_id, "now": now},
        )
        asset_id = conn.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active)"
                " VALUES ('SPY', 'SPY', 'etf', 'USD', 'NYSE Arca', true) RETURNING id"
            )
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, amount, fee, created_by, created_at)"
                " VALUES (:id, :pid, 1, '2026-10-13', 'deposit', 1000, 0, :uid, :now)"
            ),
            {"id": uuid.uuid4(), "pid": portfolio_id, "uid": user_id, "now": now},
        )
        buy_id = uuid.uuid4()
        conn.execute(
            text(
                "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, asset_id, quantity, price, fee,"
                " created_by, created_at) VALUES (:id, :pid, 2, '2026-10-14', 'buy', :aid, 2, 100, 0, :uid, :now)"
            ),
            {"id": buy_id, "pid": portfolio_id, "aid": asset_id, "uid": user_id, "now": now},
        )
    return {"user_id": user_id, "portfolio_id": portfolio_id, "asset_id": asset_id, "buy_id": buy_id}


def test_nyse_arca_v1_asset_holdings_after_upgrade_match_contract(schema_engine: object) -> None:
    """Hồi quy: mã NYSE Arca có trước 0006. Sau nâng cấp, ID tài sản và liên kết giao dịch giữ nguyên, holdings v2 phát 'NYSE Arca' và khớp getHoldings."""
    from app.db.models import Portfolio
    from app.services import analytics_v2

    engine = schema_engine
    _migrate(engine, "0005_login_attempts")
    seeded = _seed_nyse_arca_v1(engine)
    _migrate(engine, "head")

    with engine.connect() as conn:  # type: ignore[attr-defined]
        symbol, exchange = conn.execute(
            text("SELECT symbol, exchange FROM assets WHERE id = :aid"), {"aid": seeded["asset_id"]}
        ).one()
        buy_asset = conn.execute(
            text("SELECT asset_id FROM transactions WHERE id = :tid"), {"tid": seeded["buy_id"]}
        ).scalar_one()
    assert (symbol, exchange) == ("SPY", "NYSE Arca"), "tài sản SPY giữ nguyên ID và sàn 'NYSE Arca' sau 0006"
    assert buy_asset == seeded["asset_id"], "giao dịch mua vẫn trỏ tới đúng tài sản sau 0006"

    day = datetime(2026, 10, 15, tzinfo=timezone.utc)
    with engine.begin() as conn:  # type: ignore[attr-defined]
        # Lịch XNYS cho các ngày dùng trong ca (dữ liệu lịch không nằm trong migration).
        for session_day in ("2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"):
            conn.execute(
                text("INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES ('XNYS', :d, false)"),
                {"d": session_day},
            )
        # Đưa danh mục sang đường đa tiền tệ bằng fx_exchange USD→VND, có tỷ giá cho ngày chốt.
        conn.execute(
            text(
                "INSERT INTO transactions (id, portfolio_id, sequence, trade_date, type, amount, fee, tax, currency,"
                " fx_rate, fx_to_currency, fx_to_amount, created_by, created_at)"
                " VALUES (:id, :pid, 3, '2026-10-15', 'fx_exchange', 100, 0, 0, 'USD', 25400, 'VND', 2540000, :uid, :now)"
            ),
            {"id": uuid.uuid4(), "pid": seeded["portfolio_id"], "uid": seeded["user_id"], "now": day},
        )
        conn.execute(
            text(
                "INSERT INTO fx_rates (base, quote, rate_date, rate, source, is_simulated)"
                " VALUES ('USD', 'VND', '2026-10-15', 25400, 'fixture', true)"
            )
        )
        conn.execute(text("UPDATE portfolios SET last_sequence = 3 WHERE id = :pid"), {"pid": seeded["portfolio_id"]})

    with engine.connect() as conn:  # type: ignore[attr-defined]
        exchange_row = conn.execute(
            text("SELECT is_legacy_placeholder FROM exchanges WHERE mic = 'NYSE Arca'")
        ).scalar_one()
    assert exchange_row is True, "mã sàn v1 'NYSE Arca' phải thành dòng placeholder Legacy sau 0006"

    with Session(engine) as db:  # type: ignore[arg-type]
        portfolio = db.get(Portfolio, seeded["portfolio_id"])
        assert portfolio is not None
        out = analytics_v2.holdings(db, portfolio=portfolio, as_of=date(2026, 10, 15), now=day)
    payload = json.loads(out.model_dump_json())
    assert payload["positions"], payload
    assert payload["positions"][0]["exchange"] == "NYSE Arca"
    assert_matches_contract("getHoldings", 200, _Response(200, payload))


@pytest.mark.parametrize("mic", ["xnys", "nyse arca"])
def test_lowercase_mic_on_regular_exchange_is_rejected(schema_engine: object, mic: str) -> None:
    """Sàn thường (không placeholder) vẫn phải viết hoa MIC: constraint ck_exchanges_mic_upper từ chối mã chữ thường."""
    engine = schema_engine
    _migrate(engine, "head")
    with pytest.raises(IntegrityError, match="ck_exchanges_mic_upper"):
        with engine.begin() as conn:  # type: ignore[attr-defined]
            conn.execute(
                text(
                    "INSERT INTO exchanges (mic, name, country, timezone, currency, calendar_id, close_time,"
                    " default_lot_size, is_legacy_placeholder, is_simulated)"
                    " VALUES (:mic, 'Thử', 'US', 'America/New_York', 'USD', 'XNYS', '16:00', 1, false, false)"
                ),
                {"mic": mic},
            )


def test_nyse_arca_v1_upgrade_downgrade_upgrade_keeps_ids_and_holdings(schema_engine: object) -> None:
    """Chạy lại nâng cấp/hạ cấp trên dữ liệu có 'NYSE Arca': ID tài sản và giao dịch không đổi qua các vòng."""
    engine = schema_engine
    _migrate(engine, "0005_login_attempts")
    seeded = _seed_nyse_arca_v1(engine)
    _migrate(engine, "head")
    _downgrade(engine, "0005_login_attempts")
    _migrate(engine, "head")
    with engine.connect() as conn:  # type: ignore[attr-defined]
        rows = conn.execute(
            text(
                "SELECT a.id, a.exchange, t.asset_id FROM assets a JOIN transactions t ON t.asset_id = a.id"
                " WHERE t.id = :tid"
            ),
            {"tid": seeded["buy_id"]},
        ).one()
        placeholder = conn.execute(
            text("SELECT is_legacy_placeholder FROM exchanges WHERE mic = 'NYSE Arca'")
        ).scalar_one()
    assert rows == (seeded["asset_id"], "NYSE Arca", seeded["asset_id"])
    assert placeholder is True
