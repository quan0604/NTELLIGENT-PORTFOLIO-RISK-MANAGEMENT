"""V2B4-IMP-2 · GET /assets trên PostgreSQL: không 500 khi có mã VND và chỉ số tham chiếu.

Trước sửa: seed demo có mã VND và chỉ số (asset_type = index); AssetOut chỉ nhận USD và không có index nên trả 500.
Sau sửa: chỉ mục tham chiếu không được liệt kê (enum AssetType của hợp đồng không có index), mã VND trả đúng currency.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_A
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres


def test_assets_list_includes_vnd_and_excludes_index(new_client: Callable[..., TestClient], db_session: Session) -> None:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
            " ('MSA', 'MS A', 'stock', 'VND', 'XSTC', true, 100, 'Ngân hàng'),"
            " ('AAA', 'AAA demo', 'stock', 'USD', 'NASDAQ', true, 1, 'Công nghệ'),"
            " ('VNINDEX', 'VN-Index', 'index', 'VND', 'XSTC', true, 1, NULL)"
        )
    )
    db_session.commit()
    client = new_client()
    register_and_login(client, "assets.list.owner@example.com", PASSWORD_A)

    response = client.get("/api/v1/assets")
    assert response.status_code == 200, response.text
    items = {item["symbol"]: item for item in response.json()["items"]}
    assert "VNINDEX" not in items, "chỉ mục tham chiếu không thuộc enum AssetType"
    assert items["MSA"]["currency"] == "VND" and items["MSA"]["exchange"] == "XSTC"
    assert items["AAA"]["currency"] == "USD"
    assert {item["asset_type"] for item in response.json()["items"]} <= {"stock", "etf", "gold_etf"}
