"""Seed chỉ số demo v2, API so sánh và bất biến của fixture giá FX-0."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app import cli
from app.db.models import Asset, Benchmark, Portfolio, PriceHistory, Transaction
from app.services.demo_benchmark_seed import DEMO_NAME
from tests.conftest import PASSWORD_A, START
from tests.helpers import register_and_login
from tests.test_benchmark_pg import EMAIL

pytestmark = pytest.mark.postgres


def test_benchmark_seed_is_repeatable_and_reaches_api(pg_schema, new_client, monkeypatch):
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, "session_factory_for", lambda _url: factory)
    monkeypatch.setattr(cli, "get_settings", lambda: SimpleNamespace(require_database_url=lambda: "fixture"))
    assert cli.seed_assets(Path("app/market_data/data/asset_catalog.json")) == 0
    assert cli.import_prices("app/market_data/data/price_history_demo.csv", simulated=True) == 0

    def original_price_rows():
        return select(
            Asset.symbol, PriceHistory.session_date, PriceHistory.close, PriceHistory.source, PriceHistory.is_simulated
        ).join(Asset, Asset.id == PriceHistory.asset_id).where(
            Asset.symbol.in_(("AAPL", "MSFT", "SPY", "GLD")), Asset.asset_type != "index"
        ).order_by(Asset.symbol, PriceHistory.session_date)

    with factory() as db:
        fx0_prices = db.execute(original_price_rows()).all()
    assert len(fx0_prices) == 20

    email = "benchmark.demo@example.com"
    client = new_client()
    register_and_login(client, EMAIL, PASSWORD_A)
    seed_stats = []
    for _ in range(2):
        assert cli.seed_markets(now_override=START) == 0
        assert cli.seed_demo_v2(EMAIL) == 0
        with factory() as db:
            rows = db.execute(
                select(
                    Benchmark.code, func.min(PriceHistory.session_date),
                    func.max(PriceHistory.session_date), func.count(), func.bool_and(PriceHistory.is_simulated),
                )
                .join(PriceHistory, PriceHistory.asset_id == Benchmark.asset_id)
                .group_by(Benchmark.code)
                .order_by(Benchmark.code)
            ).all()
            portfolio = db.scalar(select(Portfolio).where(Portfolio.name == DEMO_NAME))
            assert portfolio is not None
            assert len(db.scalars(select(Portfolio).where(Portfolio.name == DEMO_NAME)).all()) == 1
            assert db.scalar(select(func.count()).select_from(Transaction).where(
                Transaction.portfolio_id == portfolio.id
            )) == 2
            seed_stats.append((rows, portfolio.id))
            assert db.execute(original_price_rows()).all() == fx0_prices
            assert db.scalar(select(func.max(PriceHistory.session_date))) == date(2026, 10, 23)

    assert seed_stats[0] == seed_stats[1]
    rows, portfolio_id = seed_stats[0]
    assert {row.code for row in rows} == {"VNINDEX", "VN30", "SPX"}
    for _, first, last, count, simulated in rows:
        assert first == date(2024, 10, 24)
        assert last == date(2026, 10, 23)
        assert 480 <= count <= 525
        assert simulated is True

    listed = client.get("/api/v1/assets")
    assert listed.status_code == 200
    assert not {"VNINDEX", "VN30", "SPX"} & {row["symbol"] for row in listed.json()["items"]}

    for code in ("VNINDEX", "VN30", "SPX"):
        response = client.get(
            f"/api/v1/portfolios/{portfolio_id}/benchmark",
            params={"as_of": "2026-10-23", "period": "1M", "code": code},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok", body
        assert len(body["series"]) == body["observations"] >= 20
        assert body["is_simulated"] is True
        assert body["converted_currency"] == ("USD" if code == "SPX" else None)
