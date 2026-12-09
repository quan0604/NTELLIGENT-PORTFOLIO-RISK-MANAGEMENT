"""Dữ liệu bổ sung cho ca Playwright B1/T27 (FX-1, FX-2, FX-3, trùng symbol hai sàn).

Chạy BÊN TRONG container backend của stack HTTPS thử nghiệm:

    docker compose -p <project> -f deploy/compose.yaml exec -T backend \
        python - < frontend/e2e/provision-b1.py

Idempotent. Bổ sung đúng dữ liệu fixture trong docs/tv3/v2/fixtures:
- ABC (XSTC, VND): giá 11-03 25.000, 11-04 30.000 — FX-1.
- DIV (XSTC, VND): giá 11-03 20.000, 11-04 22.000 — FX-2 (dùng DIV thay XYZ để không trùng mã FX-3).
- XYZ (XNYS, USD): giá 11-02 100, 11-03 110, 11-04..11-10 110, 11-11 120 — FX-3.
- USD/VND: 11-02 25.400, 11-03 25.900; không có 11-11.
- DUP cùng symbol ở XNYS và XNAS để kiểm payload asset_id đúng sàn.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.config import get_settings
from app.db.models import Asset, FeeSchedule, FxRate, PriceHistory
from app.db.session import session_factory_for

ASSETS = [
    ("ABC", "Demo ABC", "XSTC", "VND"),
    ("DIV", "Demo Dividend", "XSTC", "VND"),
    ("XYZ", "Demo XYZ", "XNYS", "USD"),
    ("DUP", "Duplicate Symbol NYSE", "XNYS", "USD"),
    ("DUP", "Duplicate Symbol Nasdaq", "XNAS", "USD"),
]
PRICES = {
    ("ABC", "XSTC"): [("2026-11-03", "25000"), ("2026-11-04", "30000")],
    ("DIV", "XSTC"): [("2026-11-03", "20000"), ("2026-11-04", "22000")],
    ("XYZ", "XNYS"): [
        ("2026-11-02", "100"), ("2026-11-03", "110"), ("2026-11-04", "110"),
        ("2026-11-05", "110"), ("2026-11-06", "110"), ("2026-11-09", "110"),
        ("2026-11-10", "110"), ("2026-11-11", "120"),
    ],
}
FX_RATES = [("2026-11-02", "25400"), ("2026-11-03", "25900")]
FEE_SCHEDULES = [("XNYS", "2026-01-01"), ("XNAS", "2026-01-01")]


def main() -> int:
    url = get_settings().require_database_url()
    factory = session_factory_for(url)
    summary: dict[str, object] = {}

    with factory() as db:
        for symbol, name, exchange, currency in ASSETS:
            db.execute(
                pg_insert(Asset)
                .values(
                    symbol=symbol, name=name, asset_type="stock", sector=None,
                    currency=currency, exchange=exchange, is_active=True, lot_size=1,
                )
                .on_conflict_do_update(
                    index_elements=[Asset.symbol, Asset.exchange],
                    set_={"name": name, "is_active": True, "currency": currency},
                )
            )
        db.flush()

        ids: dict[str, str] = {}
        rows = db.execute(select(Asset).where(Asset.symbol.in_([item[0] for item in ASSETS]))).scalars()
        for asset in rows:
            ids[f"{asset.symbol}:{asset.exchange}"] = str(asset.id)

        prices_set = 0
        for (symbol, exchange), points in PRICES.items():
            asset = db.scalar(select(Asset).where(Asset.symbol == symbol, Asset.exchange == exchange))
            if asset is None:
                continue
            for day, close in points:
                session_date = date.fromisoformat(day)
                existing = db.scalar(
                    select(PriceHistory).where(
                        PriceHistory.asset_id == asset.id,
                        PriceHistory.session_date == session_date,
                    )
                )
                if existing is None:
                    db.add(PriceHistory(
                        asset_id=asset.id, session_date=session_date,
                        close=Decimal(close), source="fixture", is_simulated=True,
                    ))
                else:
                    existing.close = Decimal(close)
                    existing.source = "fixture"
                    existing.is_simulated = True
                prices_set += 1

        for mic, effective in FEE_SCHEDULES:
            exists = db.scalar(
                select(FeeSchedule.id).where(FeeSchedule.exchange_mic == mic, FeeSchedule.broker_code == "DEMO")
            )
            if exists is None:
                db.add(FeeSchedule(
                    exchange_mic=mic, broker_code="DEMO", buy_fee_rate=Decimal("0"),
                    sell_fee_rate=Decimal("0"), min_fee=Decimal("0"), sell_tax_rate=Decimal("0"),
                    effective_from=date.fromisoformat(effective), is_simulated=True,
                ))

        for day, rate in FX_RATES:
            exists = db.scalar(
                select(FxRate.rate_date).where(
                    FxRate.base == "USD", FxRate.quote == "VND", FxRate.rate_date == date.fromisoformat(day)
                )
            )
            if exists is None:
                db.add(FxRate(base="USD", quote="VND", rate_date=date.fromisoformat(day), rate=Decimal(rate)))
        db.commit()

    summary.update({"asset_ids": ids, "prices_set": prices_set, "fx_rates": len(FX_RATES)})
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
