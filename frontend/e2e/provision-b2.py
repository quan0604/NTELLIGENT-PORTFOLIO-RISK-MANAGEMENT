"""Dữ liệu bổ sung cho ca Playwright B2/T30 (FX-4, FX-5, theo dõi, bộ lọc).

Chạy BÊN TRONG container backend của stack HTTPS thử nghiệm:

    docker compose -p <project> -f deploy/compose.yaml exec -T \
        -e B2_STAGE=main -e B2_EMAIL=<email> backend python - < frontend/e2e/provision-b2.py

Ba giai đoạn (đổi B2_STAGE):
- `main`: chuỗi SPX và BMKFX5 đúng FX-5 (26 phiên XNYS từ 01/10/2026), mã ABC/XSTC cho FX-4,
  25 mã B2S01..B2S25 (ngành "B2 Screener") cho ca phân trang bộ lọc.
- `flat`: thay SPX bằng 26 mức phẳng 1000 (danh mục vẫn có lợi suất như FX-5 → beta zero_variance).
- `short`: thay SPX bằng 20 mức tăng dần (19 lợi suất → insufficient_observations).

Lợi suất danh mục/chỉ số lấy từ fixture FX-5 qua biến môi trường B2_PORTFOLIO_RETURNS và
B2_BENCHMARK_RETURNS (mảng JSON chuỗi thập phân), nên script không chép lại đáp án.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import get_settings
from app.db.models import Asset, Benchmark, PriceHistory
from app.db.session import session_factory_for
from app.services.benchmark import seed_demo_benchmarks
from app.services.calendar import xnys_sessions_through

NEW_YORK = ZoneInfo("America/New_York")
BASE_LEVEL = Decimal("1000")
SESSIONS_NEEDED = 26
SYNTHETIC_COUNT = 25
SYNTHETIC_SESSIONS = (date(2026, 11, 16), date(2026, 11, 17))
SYNTHETIC_SECTOR = "B2 Screener"


def level_series(returns: list[str]) -> list[Decimal]:
    levels = [BASE_LEVEL]
    for item in returns:
        levels.append(levels[-1] * (Decimal("1") + Decimal(item)))
    return levels


def sessions() -> list[date]:
    # Mốc "hôm nay" theo giờ New York, đúng quy tắc backend (`in_future`). Không dùng UTC: từ 00:00 đến 05:00 UTC
    # ngày UTC đã sang ngày mới trong khi New York còn ngày cũ.
    now = datetime.now(NEW_YORK)
    through = xnys_sessions_through(date(2026, 12, 31), now)
    picked = [day for day in through if day >= date(2026, 10, 1)][:SESSIONS_NEEDED]
    if len(picked) != SESSIONS_NEEDED:
        raise SystemExit(f"Không đủ {SESSIONS_NEEDED} phiên XNYS từ 01/10/2026.")
    return picked


def ensure_asset(db, symbol: str, name: str, asset_type: str, currency: str, exchange: str, lot: int, sector=None) -> Asset:
    row = db.scalar(select(Asset).where(Asset.symbol == symbol, Asset.exchange == exchange))
    if row is None:
        row = Asset(
            symbol=symbol,
            name=name,
            asset_type=asset_type,
            currency=currency,
            exchange=exchange,
            lot_size=lot,
            sector=sector,
            is_active=True,
        )
        db.add(row)
        db.flush()
    else:
        row.is_active = True
        row.name = name
        row.sector = sector
    return row


def replace_window_prices(db, asset_id: int, days: list[date], levels: list[Decimal]) -> None:
    db.execute(
        delete(PriceHistory).where(
            PriceHistory.asset_id == asset_id,
            PriceHistory.session_date >= days[0],
            PriceHistory.session_date <= days[-1],
        )
    )
    for day, level in zip(days, levels):
        db.add(PriceHistory(asset_id=asset_id, session_date=day, close=level, source="fixture", is_simulated=True))


def spx_asset_id(db) -> int:
    seed_demo_benchmarks(db)
    db.flush()
    row = db.scalar(select(Benchmark.asset_id).where(Benchmark.code == "SPX"))
    if row is None:
        raise SystemExit("Thiếu chỉ số SPX sau seed_demo_benchmarks.")
    return int(row)


def stage_main(db, bmk_returns: list[str], portfolio_returns: list[str]) -> dict:
    days = sessions()
    spx_id = spx_asset_id(db)
    replace_window_prices(db, spx_id, days, level_series(bmk_returns))

    bmkfx5 = ensure_asset(db, "BMKFX5", "Mã kiểm FX-5", "stock", "USD", "XNYS", 1)
    replace_window_prices(db, bmkfx5.id, days, level_series(portfolio_returns))

    ensure_asset(db, "ABC", "ABC demo", "stock", "VND", "XSTC", 100)
    # Mã cố ý không có giá để ca theo dõi kiểm trạng thái "Thiếu giá".
    ensure_asset(db, "B2NP", "Mã không giá B2", "stock", "VND", "XSTC", 100)
    for index in range(1, SYNTHETIC_COUNT + 1):
        asset = ensure_asset(
            db,
            f"B2S{index:02d}",
            f"Mã lọc B2 {index:02d}",
            "stock",
            "VND",
            "XSTC",
            100,
            sector=SYNTHETIC_SECTOR,
        )
        close = Decimal(20000 + (index - 1) * 1000)
        for day in SYNTHETIC_SESSIONS:
            db.execute(
                pg_insert(PriceHistory)
                .values(asset_id=asset.id, session_date=day, close=close, source="fixture", is_simulated=True)
                .on_conflict_do_update(
                    index_elements=[PriceHistory.asset_id, PriceHistory.session_date],
                    set_={"close": close, "source": "fixture", "is_simulated": True},
                )
            )
    db.commit()
    return {
        "stage": "main",
        "sessions": [day.isoformat() for day in days],
        "bmkfx5_id": str(bmkfx5.id),
        "synthetic": SYNTHETIC_COUNT,
    }


def stage_flat(db) -> dict:
    days = sessions()
    spx_id = spx_asset_id(db)
    replace_window_prices(db, spx_id, days, [BASE_LEVEL] * SESSIONS_NEEDED)
    db.commit()
    return {"stage": "flat", "sessions": [day.isoformat() for day in days]}


def stage_short(db) -> dict:
    days = sessions()
    spx_id = spx_asset_id(db)
    levels = [BASE_LEVEL * (Decimal("1") + Decimal(index) / 100) for index in range(20)]
    db.execute(
        delete(PriceHistory).where(
            PriceHistory.asset_id == spx_id,
            PriceHistory.session_date >= days[0],
            PriceHistory.session_date <= days[-1],
        )
    )
    for day, level in zip(days, levels):
        db.add(PriceHistory(asset_id=spx_id, session_date=day, close=level, source="fixture", is_simulated=True))
    db.commit()
    return {"stage": "short", "sessions": [day.isoformat() for day in days]}


def main() -> int:
    stage = os.environ.get("B2_STAGE", "")
    # Mã người dùng chỉ dùng để kiểm tra tài khoản tồn tại; không ghi bí mật.
    email = os.environ.get("B2_EMAIL", "").strip().lower()
    portfolio_returns = json.loads(os.environ.get("B2_PORTFOLIO_RETURNS", "[]"))
    benchmark_returns = json.loads(os.environ.get("B2_BENCHMARK_RETURNS", "[]"))
    if stage not in {"main", "flat", "short"}:
        print(f"B2_STAGE không hợp lệ: {stage!r}", flush=True)
        return 2
    if not email:
        print("Thiếu B2_EMAIL.", flush=True)
        return 2
    if stage == "main" and (len(portfolio_returns) != 25 or len(benchmark_returns) != 25):
        print("Thiếu lợi suất FX-5 (cần 25 phần tử mỗi chuỗi).", flush=True)
        return 2

    url = get_settings().require_database_url()
    with session_factory_for(url)() as db:
        if stage == "main":
            summary = stage_main(db, benchmark_returns, portfolio_returns)
        elif stage == "flat":
            summary = stage_flat(db)
        else:
            summary = stage_short(db)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
