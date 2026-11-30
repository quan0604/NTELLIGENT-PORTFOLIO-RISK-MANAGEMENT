"""Dữ liệu bổ sung cho ca Playwright rủi ro T13 (T16-IMP-2).

Chạy BÊN TRONG container backend của stack HTTPS thử nghiệm:

    docker compose -p <project> -f deploy/compose.yaml exec -T backend \
        python - < frontend/e2e/provision-risk.py

Vì sao cần: gói demo chỉ có 4 mã và 5 phiên giá (13–19/10/2026), nên không thể có
20 lợi suất cho thẻ chỉ số, không thể có 21 mã, và không có mã nào chưa phân loại.

Bổ sung (idempotent, không sửa dữ liệu demo sẵn có):
- MSFT: thêm giá cho các phiên XNYS 01/09/2026 – 12/10/2026, nối liền mức giá 13/10.
  Không đụng AAPL vì ca "thiếu giá" của T10/T16 dựa vào việc AAPL không có giá 12/10.
- M01…M21: 21 mã tổng hợp, giá 100,00 ngày 13/10/2026; M21 không khai ngành
  (sector NULL) để giao diện phải hiện "Chưa phân loại".
"""

from __future__ import annotations

import json
import math
from datetime import date
from decimal import Decimal

import exchange_calendars as xcals
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import get_settings
from app.db.models import Asset, PriceHistory
from app.db.session import session_factory_for

SYMBOLS = [f"M{i:02d}" for i in range(1, 22)]
SYMBOL_SESSION = date(2026, 10, 13)
HISTORY_START = "2026-09-01"
HISTORY_END = "2026-10-12"
TARGET_SYMBOL = "MSFT"


def sessions_between(start: str, end: str) -> list[date]:
    calendar = xcals.get_calendar("XNYS", start=start, end=end)
    return [stamp.date() for stamp in calendar.sessions_in_range(start, end)]


def main() -> int:
    url = get_settings().require_database_url()
    factory = session_factory_for(url)
    summary: dict[str, object] = {}

    with factory() as db:
        # 21 mã tổng hợp: M01–M20 có ngành, M21 không có ngành.
        for index, symbol in enumerate(SYMBOLS, start=1):
            sector = None if symbol == "M21" else "Synthetic Sector"
            db.execute(
                pg_insert(Asset)
                .values(
                    symbol=symbol,
                    name=f"Synthetic {symbol}",
                    asset_type="stock",
                    sector=sector,
                    currency="USD",
                    exchange="NASDAQ",
                    is_active=True,
                )
                .on_conflict_do_update(
                    index_elements=[Asset.symbol, Asset.exchange],
                    set_={"name": f"Synthetic {symbol}", "sector": sector, "is_active": True},
                )
            )
        db.flush()

        assets = {
            symbol: asset
            for symbol, asset in db.execute(
                select(Asset.symbol, Asset).where(Asset.symbol.in_(SYMBOLS + [TARGET_SYMBOL]))
            )
        }

        inserted_symbol_prices = 0
        for symbol in SYMBOLS:
            statement = (
                pg_insert(PriceHistory)
                .values(
                    asset_id=assets[symbol].id,
                    session_date=SYMBOL_SESSION,
                    close=Decimal("100.00"),
                    source="fixture",
                    is_simulated=True,
                )
                .on_conflict_do_nothing(index_elements=[PriceHistory.asset_id, PriceHistory.session_date])
                .returning(PriceHistory.id)
            )
            # Đếm đúng số hàng thực sự được chèn: ON CONFLICT DO NOTHING không trả hàng khi đã tồn tại.
            # Không dùng rowcount vì trình điều khiển có thể trả -1 cho câu lệnh có mệnh đề ON CONFLICT.
            inserted_symbol_prices += len(db.execute(statement).scalars().all())

        # MSFT: chuỗi lịch sử nối liền mức giá ngày 13/10 của gói demo.
        target_row = db.execute(
            select(PriceHistory.close).where(
                PriceHistory.asset_id == assets[TARGET_SYMBOL].id,
                PriceHistory.session_date == SYMBOL_SESSION,
            )
        ).scalar_one_or_none()
        target = Decimal(str(target_row)) if target_row is not None else Decimal("420.00")
        history_days = sessions_between(HISTORY_START, HISTORY_END)
        inserted_history = 0
        for index, day in enumerate(history_days):
            drift = Decimal("0.0012") * Decimal(len(history_days) - 1 - index)
            wave = Decimal(str(round(1.8 * math.sin(index / 3.0), 2)))
            close = (target * (Decimal("1") - drift) + wave).quantize(Decimal("0.01"))
            statement = (
                pg_insert(PriceHistory)
                .values(
                    asset_id=assets[TARGET_SYMBOL].id,
                    session_date=day,
                    close=close,
                    source="fixture",
                    is_simulated=True,
                )
                .on_conflict_do_nothing(index_elements=[PriceHistory.asset_id, PriceHistory.session_date])
                .returning(PriceHistory.id)
            )
            inserted_history += len(db.execute(statement).scalars().all())
        db.commit()

        summary = {
            "symbols": len(SYMBOLS),
            "symbol_prices_inserted": inserted_symbol_prices,
            "history_symbol": TARGET_SYMBOL,
            "history_sessions": len(history_days),
            "history_inserted": inserted_history,
            "history_first_close": str(history_days[0]) if history_days else None,
            "history_last_close": str(history_days[-1]) if history_days else None,
        }

    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
