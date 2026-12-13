"""Kiểm tra trường spark của GET /api/v1/instruments trên PostgreSQL (Task 40).

- Trả tối đa 24 giá đóng cửa nến 1h gần nhất theo thứ tự thời gian tăng dần.
- Đúng mã và đúng một nguồn theo chính sách _choose_source (không trộn nguồn, không nội suy).
- Khi thiếu nến 1h hoặc không có nến: trả các nến hiện có hoặc [], không tự sinh điểm giá.
- Khớp OpenAPI contract và giữ tương thích các trường hiện có.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Instrument, InstrumentCandle
from app.feed.store import set_feed_status
from app.market_data.instruments import sync_catalog
from tests.conftest import PASSWORD_A
from tests.contract import assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres

T0 = int(datetime(2026, 12, 10, 0, 0, tzinfo=UTC).timestamp())


def _at(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, UTC)


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> TestClient:
    client = new_client()
    register_and_login(client, "spark.a@example.com", PASSWORD_A)
    return client


def test_instruments_spark_returns_latest_24_1h_closes_single_source(
    client_a: TestClient,
    db_session: Session,
) -> None:
    sync_catalog(db_session)
    ids = dict(db_session.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]
    rows: list[InstrumentCandle] = []

    # BTCUSDT: 30 nến 1h nguồn binance_spot (close = 100..129) và 5 nến simulated (900..904)
    for i in range(30):
        c = Decimal(100 + i)
        rows.append(
            InstrumentCandle(
                instrument_id=ids["BTCUSDT"],
                interval="1h",
                open_time=_at(T0 + i * 3600),
                source="binance_spot",
                open=c,
                high=c + 1,
                low=c - 1,
                close=c,
                volume=Decimal("10"),
                is_final=True,
            )
        )
    for i in range(5):
        c = Decimal(900 + i)
        rows.append(
            InstrumentCandle(
                instrument_id=ids["BTCUSDT"],
                interval="1h",
                open_time=_at(T0 + (40 + i) * 3600),
                source="simulated",
                open=c,
                high=c + 1,
                low=c - 1,
                close=c,
                volume=Decimal("10"),
                is_final=True,
            )
        )

    # ETHUSDT: chỉ có 3 nến 1h simulated (không nội suy thành 24)
    for i in range(3):
        c = Decimal(200 + i)
        rows.append(
            InstrumentCandle(
                instrument_id=ids["ETHUSDT"],
                interval="1h",
                open_time=_at(T0 + i * 3600),
                source="simulated",
                open=c,
                high=c + 1,
                low=c - 1,
                close=c,
                volume=Decimal("5"),
                is_final=True,
            )
        )

    db_session.add_all(rows)
    set_feed_status(db_session, mode="live", state="live", detail=None)
    db_session.commit()

    response = client_a.get("/api/v1/instruments?kind=crypto")
    assert response.status_code == 200
    payload = response.json()
    assert_matches_contract("listInstruments", 200, response)

    by_symbol = {item["symbol"]: item for item in payload["items"]}
    # BTCUSDT: feed_mode=live -> ưu tiên expected=binance_spot, lấy 24 nến cuối (106..129), không trộn 900..904
    assert by_symbol["BTCUSDT"]["spark"] == [float(100 + i) for i in range(6, 30)]
    # ETHUSDT: chỉ có 3 nến -> trả đúng 3 điểm, không nội suy
    assert by_symbol["ETHUSDT"]["spark"] == [200.0, 201.0, 202.0]
    # SOLUSDT: không có nến 1h -> []
    assert by_symbol["SOLUSDT"]["spark"] == []

    # Khi chuyển feed_mode=simulated, BTCUSDT chọn nguồn simulated (900..904)
    set_feed_status(db_session, mode="simulated", state="simulated", detail=None)
    db_session.commit()
    res_sim = client_a.get("/api/v1/instruments?q=BTCUSDT")
    assert res_sim.status_code == 200
    assert res_sim.json()["items"][0]["spark"] == [900.0, 901.0, 902.0, 903.0, 904.0]
