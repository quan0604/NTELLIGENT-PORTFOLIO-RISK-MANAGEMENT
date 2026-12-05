"""T28 · trên cùng một cây: chuỗi chỉ số demo dùng được để so sánh, và không ghi được giao dịch trên chỉ số.

Ghép dữ liệu của V3S2B (seed chỉ số) với bản chặn V2S-F. Dữ liệu mô phỏng.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app import cli
from app.db.models import Asset, Portfolio, Transaction
from app.services.demo_benchmark_seed import DEMO_NAME
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login
from tests.test_benchmark_pg import EMAIL

pytestmark = pytest.mark.postgres

CODES = ("VNINDEX", "VN30", "SPX")


def test_seeded_indices_compare_but_cannot_be_traded(pg_schema, new_client, monkeypatch):
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, "session_factory_for", lambda _url: factory)
    monkeypatch.setattr(cli, "get_settings", lambda: SimpleNamespace(require_database_url=lambda: "fixture"))
    assert cli.seed_assets(Path("app/market_data/data/asset_catalog.json")) == 0
    assert cli.import_prices("app/market_data/data/price_history_demo.csv", simulated=True) == 0
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    assert cli.seed_markets(now_override=START) == 0
    assert cli.seed_demo_v2(EMAIL) == 0

    with factory() as db:
        index_assets = db.scalars(select(Asset).where(Asset.asset_type == "index").order_by(Asset.symbol)).all()
        assert sorted(asset.symbol for asset in index_assets) == sorted(CODES)
        portfolio_id = db.scalar(select(Portfolio.id).where(Portfolio.name == DEMO_NAME))
        before = db.scalar(select(func.count()).select_from(Transaction))

    for asset in index_assets:
        response = client.post(
            f"/api/v1/portfolios/{portfolio_id}/transactions",
            json={"type": "buy", "trade_date": "2026-10-23", "asset_id": str(asset.id), "quantity": "1", "price": "1"},
            headers=csrf_headers(token),
        )
        assert response.status_code == 422, (asset.symbol, response.text)
        assert [(d["field"], d["code"]) for d in response.json()["error"]["details"]] == [("asset_id", "unknown_asset")]

    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Transaction)) == before

    for code in CODES:
        response = client.get(
            f"/api/v1/portfolios/{portfolio_id}/benchmark", params={"as_of": "2026-10-23", "period": "1M", "code": code}
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "ok" and body["observations"] >= 20 and body["is_simulated"] is True, (code, body)
