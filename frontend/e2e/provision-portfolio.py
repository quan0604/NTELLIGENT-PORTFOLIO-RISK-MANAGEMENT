"""Dữ liệu bổ sung cho ca Playwright danh mục T17 và T10 (G-UI1-E2E-1).

Chạy BÊN TRONG container backend của stack HTTPS thử nghiệm, sau demo-seed.sh:

    docker compose -p <project> -f deploy/compose.yaml exec -T backend python - < frontend/e2e/provision-portfolio.py

Vì sao cần: gói demo chỉ có giá AAPL đến 19/10/2026, trong khi ngày chốt mặc định của API là phiên giá
mới nhất toàn kho (23/10, theo các mã MS*). Vị thế AAPL không có giá ở 20–23/10 nên định giá trả về NAV rỗng.

Bổ sung (idempotent, không sửa dữ liệu demo sẵn có):
- AAPL: giữ nguyên giá đóng cửa 19/10 (104,00) cho các phiên XNYS 20/10 – 23/10. Đây là giá giữ nguyên,
  không phải giá thị trường. Đánh dấu source = fixture và is_simulated = true như mọi dòng fixture khác.
  Với lượng 5 cổ phiếu, NAV 23/10 = 498,00 + 5 × 104,00 = 1.018,00, khớp kỳ vọng hiện có của ca T17.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import exchange_calendars as xcals
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import get_settings
from app.db.models import Asset, PriceHistory
from app.db.session import session_factory_for

SYMBOL = "AAPL"
EXCHANGE = "NASDAQ"
CARRY_START = "2026-10-20"
CARRY_END = "2026-10-23"
CARRY_CLOSE = Decimal("104.00")  # giá đóng cửa phiên 19/10/2026 trong gói demo


def sessions_between(start: str, end: str) -> list[date]:
    calendar = xcals.get_calendar("XNYS", start=start, end=end)
    return [stamp.date() for stamp in calendar.sessions_in_range(start, end)]


def main() -> int:
    factory = session_factory_for(get_settings().require_database_url())
    with factory() as db:
        asset_id = db.execute(
            select(Asset.id).where(Asset.symbol == SYMBOL, Asset.exchange == EXCHANGE)
        ).scalar_one()
        days = sessions_between(CARRY_START, CARRY_END)
        inserted = 0
        for day in days:
            statement = (
                pg_insert(PriceHistory)
                .values(
                    asset_id=asset_id,
                    session_date=day,
                    close=CARRY_CLOSE,
                    source="fixture",
                    is_simulated=True,
                )
                .on_conflict_do_nothing(index_elements=[PriceHistory.asset_id, PriceHistory.session_date])
                .returning(PriceHistory.id)
            )
            inserted += len(db.execute(statement).scalars().all())
        db.commit()
        summary = {
            "symbol": SYMBOL,
            "carry_sessions": len(days),
            "carry_inserted": inserted,
            "carry_first": str(days[0]) if days else None,
            "carry_last": str(days[-1]) if days else None,
            "carry_close": str(CARRY_CLOSE),
        }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
