"""Hợp đồng getPerformance/getRisk: thiếu giá trong kỳ làm TWR và MDD `null` kể cả khi giá trở lại sau đó.

Đường v2 (danh mục VND) phải giống đường v1: ngày đầu kỳ thiếu giá, hay một phiên giữa kỳ thiếu giá, đều cho
TWR và MDD `missing_prices`; kỳ không có phiên thiếu giá vẫn tính bình thường. Báo bởi TV1 (PR #50, ca T13).
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

CLOSES = {"2026-10-13": "100000", "2026-10-14": "102000", "2026-10-15": "101500", "2026-10-16": "103000", "2026-10-19": "104000"}


def _asset(db: Session, symbol: str, skip: set[str]) -> int:
    db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES (:s, :s, 'stock', 'VND', 'XNYS', true, 1)"
        ),
        {"s": symbol},
    )
    asset_id = int(db.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())
    for day, close in CLOSES.items():
        if day in skip:
            continue
        db.execute(
            text("INSERT INTO price_history (asset_id, session_date, close, source, is_simulated) VALUES (:a, :d, :c, 'fixture', true)"),
            {"a": asset_id, "d": date.fromisoformat(day), "c": close},
        )
    db.commit()
    return asset_id


def _portfolio(client, token: str, asset_id: int, trade_date: str) -> str:
    created = client.post("/api/v1/portfolios", json={"name": "chuỗi thiếu giá", "base_currency": "VND"}, headers=csrf_headers(token))
    pid = str(created.json()["id"])
    for body in (
        {"type": "deposit", "trade_date": trade_date, "currency": "VND", "amount": "10000000"},
        {"type": "buy", "trade_date": trade_date, "asset_id": str(asset_id), "quantity": "5", "price": "100000"},
    ):
        response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
        assert response.status_code == 201, response.text
    return pid


def _read(client, pid: str) -> tuple[dict, dict]:
    performance = client.get(f"/api/v1/portfolios/{pid}/performance?period=ALL&as_of=2026-10-19").json()
    risk = client.get(f"/api/v1/portfolios/{pid}/risk?period=ALL&as_of=2026-10-19").json()
    return performance, risk


def _status(metric: dict) -> tuple[object, str, object]:
    return metric["value"], metric["status"], metric["reason"]


@pytest.mark.parametrize(
    "label,skip,trade_date",
    [("ngày đầu kỳ thiếu giá", {"2026-10-12"}, "2026-10-12"), ("phiên giữa kỳ thiếu giá", {"2026-10-15"}, "2026-10-13")],
)
def test_missing_price_in_period_nulls_twr_and_mdd(new_client, db_session: Session, label: str, skip: set[str], trade_date: str) -> None:
    asset_id = _asset(db_session, "MISSV", skip)
    client = new_client()
    token = register_and_login(client, "missing.chain@example.com", PASSWORD_A)
    performance, risk = _read(client, _portfolio(client, token, asset_id, trade_date))

    assert performance["data_status"] == risk["data_status"] == "missing_prices", label
    assert _status(performance["twr"]) == (None, "missing_prices", "missing_prices"), label
    assert _status(risk["metrics"]["max_drawdown"]) == (None, "missing_prices", "missing_prices"), label


def test_period_without_a_missing_session_is_computed(new_client, db_session: Session) -> None:
    asset_id = _asset(db_session, "FULLV", set())
    client = new_client()
    token = register_and_login(client, "full.chain@example.com", PASSWORD_A)
    performance, risk = _read(client, _portfolio(client, token, asset_id, "2026-10-13"))

    assert performance["data_status"] == risk["data_status"] == "ok"
    assert performance["twr"]["status"] == "ok" and performance["twr"]["value"] is not None
    assert risk["metrics"]["max_drawdown"]["status"] == "ok"
