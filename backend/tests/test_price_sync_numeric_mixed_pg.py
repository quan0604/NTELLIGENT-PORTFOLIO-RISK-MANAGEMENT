"""T11-2 trên PostgreSQL: giá sát miền 24,8, lô hỗn hợp và số nguyên quá dài trong JSON.

1. Đường nhập CSV (T06) và đồng bộ Twelve Data qua API (nguồn mô phỏng): 9999999999999999.99999999 được lưu chính xác;
   giá từ 1E16 trở lên bị loại theo từng dòng; giá cũ ở khóa lỗi được giữ; các dòng hợp lệ vẫn được ghi. Trạng thái
   lượt, số bản ghi và danh sách thiếu được đối chiếu với bảng price_history.
2. Số nguyên quá dài trong JSON của một mã (HTTP 200): mã đó thiếu đủ năm phiên, mã còn lại đủ năm giá được ghi; lượt là
   partial; mỗi mã chỉ gọi nhà cung cấp một lần.

Nhà cung cấp là bản mô phỏng (không gọi mạng). Khóa là giá trị giả. In ra JSON để lưu minh chứng (chạy với -s).
"""

from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory, PriceSyncRun
from app.market_data.catalog import DATA_DIR, load_demo_catalog
from app.market_data.calendar import load_demo_calendar
from app.market_data.service import ensure_catalog_assets, run_csv_import
from app.market_data.types import PriceKey
from tests.contract import assert_matches_contract
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    ADMIN_POST,
    ONE_WINDOW,
    _fixture,
    _payload,
    get_runs,
    post_sync,
    run_rows,
    stored_closes,
    sync_env,
    use_provider,
)

pytestmark = pytest.mark.postgres

NUMERIC_AAPL = _fixture("numeric_24_8_aapl.json")
MAX_ACCEPTED = Decimal("9999999999999999.99999999")
MSFT_WEEK = [
    ("2026-10-13", "310.10"),
    ("2026-10-14", "311.20"),
    ("2026-10-15", "312.30"),
    ("2026-10-16", "313.40"),
    ("2026-10-19", "314.50"),
]
AAPL_WEEK_SESSIONS = ["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16", "2026-10-19"]


def _asset(db: Session, symbol: str) -> Asset:
    return db.scalar(select(Asset).where(Asset.symbol == symbol))


def _seed_old_price(db: Session, symbol: str, day: date, close: str) -> None:
    db.add(
        PriceHistory(
            asset_id=_asset(db, symbol).id,
            session_date=day,
            close=Decimal(close),
            source="csv",
            is_simulated=False,
        )
    )
    db.commit()


def _price_rows(db: Session, symbol: str) -> dict[str, str]:
    db.expire_all()
    rows = db.execute(
        select(PriceHistory.session_date, PriceHistory.close)
        .join(Asset, Asset.id == PriceHistory.asset_id)
        .where(Asset.symbol == symbol)
        .order_by(PriceHistory.session_date)
    ).all()
    return {row.session_date.isoformat(): str(row.close) for row in rows}


# ----------------------------------------------------------------- 1a. đường nhập CSV T06
def test_csv_import_stores_boundary_price_exactly_and_rejects_out_of_range_lines(db_session: Session) -> None:
    catalog = load_demo_catalog()
    calendar = load_demo_calendar()
    ensure_catalog_assets(db_session, catalog)
    db_session.commit()
    _seed_old_price(db_session, "AAPL", date(2026, 10, 14), "101.20")

    csv_text = (DATA_DIR / "price_history_demo_numeric_24_8.csv").read_text(encoding="utf-8")
    expected = tuple(PriceKey("AAPL", date.fromisoformat(day)) for day in ("2026-10-13", "2026-10-14", "2026-10-15"))
    report = run_csv_import(
        db_session,
        csv_text=csv_text,
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )

    db_session.expire_all()
    prices = _price_rows(db_session, "AAPL")
    run = db_session.get(PriceSyncRun, report.run_id)
    assert run is not None
    evidence = {
        "status": report.status,
        "records_upserted": run.records_upserted,
        "records_rejected": run.records_rejected,
        "missing": run.missing,
        "last_error": run.last_error,
        "db_aapl": prices,
    }
    print("EVIDENCE_CSV", json.dumps(evidence, ensure_ascii=False, sort_keys=True))

    assert run.trigger == "manual_csv"
    assert run.status == report.status == "partial"
    assert run.records_rejected == 2
    assert run.records_upserted == 1
    assert run.missing == [{"symbol": "AAPL", "date": "2026-10-14"}, {"symbol": "AAPL", "date": "2026-10-15"}]
    # Giá biên được lưu đúng từng chữ số; hai dòng vượt miền không tạo dòng; khóa lỗi giữ giá cũ.
    assert Decimal(prices["2026-10-13"]) == MAX_ACCEPTED
    assert prices["2026-10-13"] == "9999999999999999.99999999"
    assert Decimal(prices["2026-10-14"]) == Decimal("101.20")
    assert set(prices) == {"2026-10-13", "2026-10-14"}


# ----------------------------------------------------------------- 1b. API đồng bộ, lô hỗn hợp
def test_api_mixed_batch_stores_boundary_price_exactly_keeps_old_value_and_writes_valid_rows(
    sync_env: dict[str, Any],
) -> None:
    env = sync_env
    db = env["db"]
    _seed_old_price(db, "AAPL", date(2026, 10, 14), "101.20")
    simulated = use_provider(env, {"AAPL": NUMERIC_AAPL})

    accepted = post_sync(env, ONE_WINDOW)
    assert accepted.status_code == 202, accepted.text
    assert_matches_contract(ADMIN_POST, 202, accepted)

    listed = get_runs(env).json()["items"][0]
    prices = _price_rows(db, "AAPL")
    evidence = {
        "http_run": {key: listed[key] for key in ("status", "records_upserted", "records_rejected", "missing", "last_error")},
        "db_aapl": prices,
        "provider_calls": len(simulated.queries),
    }
    print("EVIDENCE_API_MIXED", json.dumps(evidence, ensure_ascii=False, sort_keys=True))

    assert listed["status"] == "partial"
    assert listed["records_upserted"] == 3  # 10/13, 10/16, 10/19
    assert listed["records_rejected"] == 2  # 10/14 và 10/15 vượt miền
    assert listed["missing"] == [{"symbol": "AAPL", "date": "2026-10-14"}, {"symbol": "AAPL", "date": "2026-10-15"}]
    assert prices["2026-10-13"] == "9999999999999999.99999999"
    assert {day: Decimal(close) for day, close in prices.items()} == {
        "2026-10-13": MAX_ACCEPTED,
        "2026-10-14": Decimal("101.20"),
        "2026-10-16": Decimal("101.00"),
        "2026-10-19": Decimal("103.5"),
    }
    assert Decimal(prices["2026-10-13"]) == MAX_ACCEPTED


# ----------------------------------------------------------------- 2. số nguyên quá dài ở một mã
def _oversized_integer_body() -> bytes:
    digit_limit = sys.get_int_max_str_digits()
    oversized = b"9" * (digit_limit + 1)
    return (
        b'{"meta": {"symbol": "AAPL", "interval": "1day", "exchange_timezone": "America/New_York", "exchange": "NASDAQ"},'
        b' "values": [{"datetime": "2026-10-13", "close": ' + oversized + b"}]}"
    )


def test_oversized_integer_for_one_symbol_leaves_the_other_symbol_complete_and_calls_each_once(
    sync_env: dict[str, Any],
) -> None:
    env = sync_env
    db = env["db"]
    db.add(
        Asset(
            symbol="MSFT",
            name="Microsoft Corporation",
            asset_type="stock",
            sector="Information Technology",
            currency="USD",
            exchange="NASDAQ",
            is_active=True,
        )
    )
    db.commit()
    simulated = use_provider(env, {"AAPL": _oversized_integer_body(), "MSFT": _payload("MSFT", MSFT_WEEK)})
    digit_limit_before = sys.get_int_max_str_digits()

    accepted = post_sync(env, {"symbols": ["AAPL", "MSFT"], "start": "2026-10-13", "end": "2026-10-19"})
    assert accepted.status_code == 202, accepted.text
    assert_matches_contract(ADMIN_POST, 202, accepted)

    listed = get_runs(env).json()["items"][0]
    assert_matches_contract("adminListPriceSyncRuns", 200, get_runs(env))
    msft_prices = _price_rows(db, "MSFT")
    aapl_prices = _price_rows(db, "AAPL")
    calls_by_symbol: dict[str, int] = {}
    for query in simulated.queries:
        calls_by_symbol[query["symbol"]] = calls_by_symbol.get(query["symbol"], 0) + 1
    evidence = {
        "http_post_status": accepted.status_code,
        "http_post_run_status": accepted.json()["status"],
        "http_run": {key: listed[key] for key in ("status", "records_upserted", "records_rejected", "missing", "last_error")},
        "db_msft": msft_prices,
        "db_aapl": aapl_prices,
        "provider_calls_by_symbol": calls_by_symbol,
    }
    print("EVIDENCE_OVERSIZED", json.dumps(evidence, ensure_ascii=False, sort_keys=True))

    assert listed["status"] == "partial"
    assert listed["records_upserted"] == 5
    assert listed["records_rejected"] == 0
    assert listed["missing"] == [{"symbol": "AAPL", "date": day} for day in AAPL_WEEK_SESSIONS]
    assert listed["last_error"] and "AAPL" in listed["last_error"] and "Traceback" not in listed["last_error"]
    assert {day: Decimal(close) for day, close in msft_prices.items()} == {day: Decimal(close) for day, close in MSFT_WEEK}
    assert aapl_prices == {}
    assert calls_by_symbol == {"AAPL": 1, "MSFT": 1}
    assert sys.get_int_max_str_digits() == digit_limit_before
