"""Fixture FX-3/FX-8 for B4 Playwright on an isolated HTTPS stack.

Run inside the test backend container. It changes only shared market fixture rows in
that isolated database; each browser test creates its own investor and portfolio.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256

from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import Asset, FxRate, NewsItem, PriceHistory
from app.db.session import session_factory_for


def main() -> None:
    factory = session_factory_for(get_settings().require_database_url())
    with factory() as db:
        asset = db.scalar(select(Asset).where(Asset.symbol == "XYZ", Asset.exchange == "XNYS"))
        if asset is None:
            asset = Asset(
                symbol="XYZ",
                name="Demo XYZ FX-3",
                asset_type="stock",
                currency="USD",
                exchange="XNYS",
                is_active=True,
                lot_size=1,
                sector="Technology",
            )
            db.add(asset)
            db.flush()

        prices = (
            ("2026-11-02", "100"),
            ("2026-11-03", "110"),
            ("2026-11-04", "110"),
            ("2026-11-05", "110"),
            ("2026-11-06", "110"),
            ("2026-11-09", "110"),
            ("2026-11-10", "110"),
            ("2026-11-11", "120"),
        )
        for day, close in prices:
            row = db.scalar(
                select(PriceHistory).where(
                    PriceHistory.asset_id == asset.id,
                    PriceHistory.session_date == date.fromisoformat(day),
                )
            )
            if row is None:
                row = PriceHistory(
                    asset_id=asset.id,
                    session_date=date.fromisoformat(day),
                    close=Decimal(close),
                    source="fixture",
                    is_simulated=True,
                    currency="USD",
                )
                db.add(row)
            else:
                row.close = Decimal(close)
                row.source = "fixture"
                row.is_simulated = True
                row.currency = "USD"

        for day, rate in (("2026-11-02", "25400"), ("2026-11-03", "25900")):
            row = db.get(FxRate, ("USD", "VND", date.fromisoformat(day)))
            if row is None:
                db.add(
                    FxRate(
                        base="USD",
                        quote="VND",
                        rate_date=date.fromisoformat(day),
                        rate=Decimal(rate),
                        source="fixture",
                        is_simulated=True,
                    )
                )
            else:
                row.rate = Decimal(rate)
                row.source = "fixture"
                row.is_simulated = True

        title = "XYZ công bố kết quả kinh doanh mô phỏng"
        url = "https://example.invalid/fixture/fx8-news"
        item_hash = sha256((title + url).encode("utf-8")).hexdigest()
        item = db.scalar(select(NewsItem).where(NewsItem.content_sha256 == item_hash))
        if item is None:
            item = NewsItem(
                source="fixture",
                source_url=url,
                published_at=datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc),
                title=title,
                body_excerpt="Dữ liệu tin dùng cho kiểm thử FX-8, không phải tin thật.",
                symbols=["XYZ"],
                language="vi",
                is_simulated=True,
                content_sha256=item_hash,
                summary_text="XYZ ghi nhận một bản tin mô phỏng để kiểm tra nguồn và liên kết.",
                summary_status="ok",
            )
            db.add(item)
        db.commit()

    print("B4 fixture ready: XYZ XNYS, 8 prices, 2 FX rates, 1 simulated news item.")


if __name__ == "__main__":
    main()
