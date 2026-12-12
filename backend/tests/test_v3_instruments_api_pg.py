"""API danh mục mã, nến theo khung giờ và cờ yêu thích (v3 Task 16) trên PostgreSQL.

Dữ liệu tay có giá kiểm được: BTCUSDT có 10 nến mô phỏng và 5 nến Binance thật chung ô đầu tiên;
EURUSD có 30 nến mô phỏng (6 ô 5 phút). Một ca dùng seed thật cho BTC và vàng.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Instrument, InstrumentCandle, InstrumentFlag
from app.feed.store import set_feed_status
from app.market_data.instruments import INSTRUMENT_CATALOG, seed_instruments, sync_catalog
from tests.conftest import PASSWORD_A, PASSWORD_B, START
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "instrument.a@example.com"
EMAIL_B = "instrument.b@example.com"
T0 = int(datetime(2026, 12, 12, 12, 0, tzinfo=UTC).timestamp())


def _at(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, UTC)


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_A, PASSWORD_A)


@pytest.fixture
def client_b(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_B, PASSWORD_B)


@pytest.fixture
def hand_data(db_session: Session) -> dict[str, int]:
    """Danh mục đầy đủ và nến tay. Trả khóa mã → id."""
    sync_catalog(db_session)
    ids = dict(db_session.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]
    rows: list[InstrumentCandle] = []
    for i in range(10):  # BTC mô phỏng: 10 phút, hai ô 5 phút
        open_ = Decimal(100 + i)
        rows.append(
            InstrumentCandle(
                instrument_id=ids["BTCUSDT"], interval="1m", open_time=_at(T0 + i * 60), source="simulated",
                open=open_, high=open_ + 2, low=open_ - 1, close=open_ + 1, volume=Decimal(1 + i), is_final=True,
            )
        )
    for i in range(5):  # BTC Binance thật, chung ô 12:00 với nến mô phỏng
        open_ = Decimal(200 + i)
        rows.append(
            InstrumentCandle(
                instrument_id=ids["BTCUSDT"], interval="1m", open_time=_at(T0 + i * 60), source="binance_spot",
                open=open_, high=Decimal(210 + i), low=Decimal(190 + i), close=Decimal(205 + i),
                volume=Decimal(7), is_final=True,
            )
        )
    for i in range(30):  # EURUSD mô phỏng: 30 phút
        open_ = Decimal("1.0800") + Decimal("0.0001") * i
        rows.append(
            InstrumentCandle(
                instrument_id=ids["EURUSD"], interval="1m", open_time=_at(T0 + i * 60), source="simulated",
                open=open_, high=open_ + Decimal("0.0005"), low=open_ - Decimal("0.0005"),
                close=open_ + Decimal("0.0002"), volume=Decimal(5), is_final=True,
            )
        )
    db_session.add_all(rows)
    db_session.commit()
    return ids


def _candles(client: TestClient, instrument_id: int, interval: str, limit: int | None = None) -> Any:
    params: dict[str, Any] = {"interval": interval}
    if limit is not None:
        params["limit"] = limit
    response = client.get(f"/api/v1/instruments/{instrument_id}/candles", params=params)
    assert response.status_code == 200, response.text
    assert_matches_contract("getInstrumentCandles", 200, response)
    return response.json()


def _listed(client: TestClient, **params: str) -> list[dict[str, Any]]:
    response = client.get("/api/v1/instruments", params=params)
    assert response.status_code == 200, response.text
    assert_matches_contract("listInstruments", 200, response)
    return response.json()["items"]


# --- Xác thực, CSRF, mã không tồn tại, tham số ------------------------------------------------


def test_list_requires_login(new_client: Callable[..., TestClient]) -> None:
    response = new_client().get("/api/v1/instruments")
    assert response.status_code == 401
    assert_matches_contract("listInstruments", 401, response)


def test_candles_require_login(new_client: Callable[..., TestClient]) -> None:
    response = new_client().get("/api/v1/instruments/1/candles", params={"interval": "1m"})
    assert response.status_code == 401
    assert_matches_contract("getInstrumentCandles", 401, response)


@pytest.mark.parametrize("method", ["put", "delete"])
def test_flag_writes_require_login(new_client: Callable[..., TestClient], method: str) -> None:
    response = getattr(new_client(), method)("/api/v1/instruments/1/flag")
    assert response.status_code == 401
    op_id = "setInstrumentFlag" if method == "put" else "clearInstrumentFlag"
    assert_matches_contract(op_id, 401, response)


@pytest.mark.parametrize(("method", "op_id"), [("put", "setInstrumentFlag"), ("delete", "clearInstrumentFlag")])
def test_flag_write_without_csrf_is_403(
    client_a: tuple[TestClient, str], hand_data: dict[str, int], method: str, op_id: str
) -> None:
    client, _ = client_a
    response = getattr(client, method)(f"/api/v1/instruments/{hand_data['BTCUSDT']}/flag")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
    assert_matches_contract(op_id, 403, response)


def test_unknown_instrument_is_404_on_every_route(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, token = client_a
    candles = client.get("/api/v1/instruments/999999/candles", params={"interval": "1m"})
    assert candles.status_code == 404
    assert_matches_contract("getInstrumentCandles", 404, candles)
    for method, op_id in (("put", "setInstrumentFlag"), ("delete", "clearInstrumentFlag")):
        response = getattr(client, method)("/api/v1/instruments/999999/flag", headers=csrf_headers(token))
        assert response.status_code == 404
        assert_matches_contract(op_id, 404, response)


@pytest.mark.parametrize(
    "params",
    [{"interval": "7m"}, {"interval": "5m", "limit": "0"}, {"interval": "5m", "limit": "1501"}, {}],
)
def test_bad_candle_parameters_are_422(
    client_a: tuple[TestClient, str], hand_data: dict[str, int], params: dict[str, str]
) -> None:
    client, _ = client_a
    response = client.get(f"/api/v1/instruments/{hand_data['BTCUSDT']}/candles", params=params)
    assert response.status_code == 422
    assert_matches_contract("getInstrumentCandles", 422, response)


def test_unknown_kind_is_422(client_a: tuple[TestClient, str]) -> None:
    client, _ = client_a
    response = client.get("/api/v1/instruments", params={"kind": "bond"})
    assert response.status_code == 422
    assert_matches_contract("listInstruments", 422, response)


# --- Danh mục ---------------------------------------------------------------------------------


def test_list_returns_all_sixteen_in_sort_order(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, _ = client_a
    items = _listed(client)
    expected = [spec.symbol for spec in sorted(INSTRUMENT_CATALOG, key=lambda spec: spec.sort_order)]
    assert [item["symbol"] for item in items] == expected
    assert len(items) == 16


def test_search_matches_symbol_in_lowercase(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, _ = client_a
    assert [item["symbol"] for item in _listed(client, q="btc")] == ["BTCUSDT"]
    assert [item["symbol"] for item in _listed(client, q="BtC")] == ["BTCUSDT"]


def test_search_matches_name_case_insensitively(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, _ = client_a
    assert [item["symbol"] for item in _listed(client, q="nvidia")] == ["NVDA"]


def test_kind_filter_returns_only_forex(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, _ = client_a
    items = _listed(client, kind="forex")
    assert [item["symbol"] for item in items] == ["EURUSD", "USDJPY", "GBPUSD", "AUDUSD"]
    assert {item["kind"] for item in items} == {"forex"}


def test_list_fields_carry_routing_and_quote_data(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, _ = client_a
    btc = next(item for item in _listed(client) if item["symbol"] == "BTCUSDT")
    assert btc["id"] == hand_data["BTCUSDT"]
    assert btc["source"] == "binance_spot"  # nguồn dự kiến của mã
    assert btc["is_live"] is False  # chưa có feed ở Giai đoạn 4
    assert btc["flagged"] is False
    assert btc["asset_id"] is None
    assert btc["sort_order"] == 1
    assert Decimal(btc["last"]) == Decimal("209")  # close của nến 1m thật mới nhất (205 + 4)
    assert btc["day_change_pct"] is None  # không có nến cách 24 giờ trước


# --- Nến theo khung giờ và nguồn --------------------------------------------------------------


def test_candles_publish_the_actual_source_and_only_real_bars(
    client_a: tuple[TestClient, str], hand_data: dict[str, int]
) -> None:
    client, _ = client_a
    series = _candles(client, hand_data["BTCUSDT"], "1m")
    assert series["source"] == "binance_spot"
    assert series["symbol"] == "BTCUSDT" and series["interval"] == "1m"
    times = [bar["open_time"] for bar in series["bars"]]
    assert times == [T0 + i * 60 for i in range(5)]
    assert len(set(times)) == len(times)
    first = series["bars"][0]
    assert (Decimal(first["open"]), Decimal(first["high"]), Decimal(first["low"]), Decimal(first["close"])) == (
        Decimal("200"), Decimal("210"), Decimal("190"), Decimal("205"),
    )
    assert first["source"] == "binance_spot"


def test_five_minute_bar_aggregates_only_the_same_source(
    client_a: tuple[TestClient, str], hand_data: dict[str, int]
) -> None:
    client, _ = client_a
    series = _candles(client, hand_data["BTCUSDT"], "5m")
    assert series["source"] == "binance_spot"
    assert len(series["bars"]) == 1  # ô 12:05 không có nến thật nên để trống, không lấy nến mô phỏng
    bar = series["bars"][0]
    assert bar["open_time"] == T0
    assert (Decimal(bar["open"]), Decimal(bar["high"]), Decimal(bar["low"]), Decimal(bar["close"])) == (
        Decimal("200"), Decimal("214"), Decimal("190"), Decimal("209"),
    )
    assert Decimal(bar["volume"]) == Decimal("35")


def test_limit_applies_after_resampling(client_a: tuple[TestClient, str], hand_data: dict[str, int]) -> None:
    client, _ = client_a
    five = _candles(client, hand_data["EURUSD"], "5m", limit=2)
    assert five["source"] == "simulated"
    assert [bar["open_time"] for bar in five["bars"]] == [T0 + 1200, T0 + 1500]
    assert [Decimal(bar["volume"]) for bar in five["bars"]] == [Decimal("25"), Decimal("25")]
    assert Decimal(five["bars"][0]["open"]) == Decimal("1.0820")
    one = _candles(client, hand_data["EURUSD"], "1m", limit=2)
    assert [bar["open_time"] for bar in one["bars"]] == [T0 + 28 * 60, T0 + 29 * 60]


def test_simulated_feed_mode_routes_candles_and_quote_to_simulated(
    client_a: tuple[TestClient, str], hand_data: dict[str, int], db_session: Session
) -> None:
    """Mode feed simulated và có nến simulated ở khung gốc thì chọn nguồn simulated, cả nến lẫn giá danh mục."""
    client, _ = client_a
    btc = hand_data["BTCUSDT"]
    # Chưa có feed_status hoặc mode live: giữ hành vi cũ, chọn nguồn dự kiến binance_spot.
    assert _candles(client, btc, "1m")["source"] == "binance_spot"
    set_feed_status(db_session, "live", "live", {})
    db_session.commit()
    assert _candles(client, btc, "1m")["source"] == "binance_spot"
    assert Decimal(next(item for item in _listed(client) if item["symbol"] == "BTCUSDT")["last"]) == Decimal("209")

    set_feed_status(db_session, "simulated", "simulated", {})
    db_session.commit()
    series = _candles(client, btc, "1m")
    assert series["source"] == "simulated"
    assert [bar["open_time"] for bar in series["bars"]] == [T0 + i * 60 for i in range(10)]
    assert {bar["source"] for bar in series["bars"]} == {"simulated"}
    btc_row = next(item for item in _listed(client) if item["symbol"] == "BTCUSDT")
    assert Decimal(btc_row["last"]) == Decimal("110")  # close nến simulated phút cuối (100 + 9 + 1)


def test_empty_instrument_returns_no_source_and_no_bars(
    client_a: tuple[TestClient, str], hand_data: dict[str, int]
) -> None:
    client, _ = client_a
    series = _candles(client, hand_data["ETHUSDT"], "1h")
    assert series["source"] is None
    assert series["bars"] == []


def test_seeded_btc_and_gold_are_simulated_and_five_minute_is_about_a_fifth(
    client_a: tuple[TestClient, str], db_session: Session
) -> None:
    client, _ = client_a
    seed_instruments(db_session, now=START)
    db_session.commit()
    ids = dict(db_session.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]

    hourly = _candles(client, ids["BTCUSDT"], "1h")
    assert hourly["source"] == "simulated"
    assert len(hourly["bars"]) == 500  # mặc định

    gold = _candles(client, ids["XAUUSD"], "1m", limit=1500)
    assert gold["source"] == "simulated"
    assert len(gold["bars"]) == 1500

    one = _candles(client, ids["BTCUSDT"], "1m", limit=1500)
    five = _candles(client, ids["BTCUSDT"], "5m", limit=1500)
    total_minutes = db_session.scalar(
        select(func.count()).select_from(InstrumentCandle).where(
            InstrumentCandle.instrument_id == ids["BTCUSDT"],
            InstrumentCandle.interval == "1m",
        )
    )
    assert total_minutes == 2880
    assert abs(len(five["bars"]) - total_minutes / 5) <= 1
    assert len(one["bars"]) == 1500


# --- Cờ yêu thích -----------------------------------------------------------------------------


def test_repeated_put_keeps_one_flag_and_repeated_delete_is_204(
    client_a: tuple[TestClient, str], hand_data: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    btc = hand_data["BTCUSDT"]
    for _ in range(2):
        response = client.put(f"/api/v1/instruments/{btc}/flag", headers=csrf_headers(token))
        assert response.status_code == 204
        assert_matches_contract("setInstrumentFlag", 204, response)
    assert db_session.scalar(select(func.count()).select_from(InstrumentFlag)) == 1
    flagged = [item for item in _listed(client) if item["flagged"]]
    assert [item["symbol"] for item in flagged] == ["BTCUSDT"]

    for _ in range(2):
        response = client.delete(f"/api/v1/instruments/{btc}/flag", headers=csrf_headers(token))
        assert response.status_code == 204
        assert_matches_contract("clearInstrumentFlag", 204, response)
    assert [item for item in _listed(client) if item["flagged"]] == []


def test_flags_are_isolated_between_two_users(
    client_a: tuple[TestClient, str],
    client_b: tuple[TestClient, str],
    hand_data: dict[str, int],
    db_session: Session,
) -> None:
    a, token_a = client_a
    b, token_b = client_b
    btc, eth = hand_data["BTCUSDT"], hand_data["ETHUSDT"]

    assert a.put(f"/api/v1/instruments/{btc}/flag", headers=csrf_headers(token_a)).status_code == 204
    assert [item["symbol"] for item in _listed(b) if item["flagged"]] == []

    # B xóa cờ của A: lệnh vẫn 204 nhưng không ảnh hưởng dòng của A.
    assert b.delete(f"/api/v1/instruments/{btc}/flag", headers=csrf_headers(token_b)).status_code == 204
    assert [item["symbol"] for item in _listed(a) if item["flagged"]] == ["BTCUSDT"]

    assert b.put(f"/api/v1/instruments/{eth}/flag", headers=csrf_headers(token_b)).status_code == 204
    assert [item["symbol"] for item in _listed(a) if item["flagged"]] == ["BTCUSDT"]
    assert [item["symbol"] for item in _listed(b) if item["flagged"]] == ["ETHUSDT"]
    assert db_session.scalar(select(func.count()).select_from(InstrumentFlag)) == 2
