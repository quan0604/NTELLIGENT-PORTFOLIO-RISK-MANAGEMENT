"""D-T24-02 · phân bổ, nắm giữ và rủi ro dùng cùng quy tắc union carry-forward với định giá.

Dữ liệu của test_tv2_calendar_union_pg: ngày 11-03 sàn của DEF (HSTC) và XYZ (XTUS) nghỉ, XSTC mở; ngày 11-04
XTUS mở nhưng XYZ thiếu close. Đáp án tính tay: tiền VND 86.200.000; ABC 100 × 10.100; DEF 100 × 1.000 (close
11-02); XYZ 5 × 100 USD × 25.900; NAV 100.260.000. Dữ liệu mô phỏng.
"""

from __future__ import annotations

import pytest

from tests.test_tv2_calendar_union_pg import D3, D4, _get, client_a, portfolio, world  # noqa: F401

pytestmark = pytest.mark.postgres


def test_allocation_on_carry_day_matches_valuation(client_a, portfolio: str) -> None:
    valuation = _get(client_a, portfolio, f"valuation?as_of={D3}").json()

    body = _get(client_a, portfolio, f"allocation?dimension=symbol&as_of={D3}").json()

    assert body["data_status"] == "ok" and body["missing_prices"] == []
    assert body["nav"] == valuation["nav"] == "100260000"
    assert {item["key"]: item["value"] for item in body["items"]} == {"ABC": "1010000", "DEF": "100000", "XYZ": "12950000"}
    assert body["cash"]["value"] == "86200000"


def test_holdings_on_carry_day_values_every_position(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"holdings?as_of={D3}").json()

    assert body["missing_prices"] == []
    assert {item["symbol"]: item["market_value_base"] for item in body["positions"]} == {
        "ABC": "1010000", "DEF": "100000", "XYZ": "12950000",
    }


def test_risk_concentration_on_carry_day_has_a_cash_weight(client_a, portfolio: str) -> None:
    body = _get(client_a, portfolio, f"risk?period=ALL&as_of={D3}").json()

    assert body["concentration"]["cash_weight"]["value"] == "85.98"


@pytest.mark.parametrize("path", [f"allocation?dimension=symbol&as_of={D4}", f"holdings?as_of={D4}"])
def test_open_exchange_without_close_stays_missing(client_a, portfolio: str, path: str) -> None:
    body = _get(client_a, portfolio, path).json()

    assert {"symbol": "XYZ", "date": D4} in body["missing_prices"]
    key = "items" if path.startswith("allocation") else "positions"
    value = "value" if key == "items" else "market_value_base"
    xyz = next(item for item in body[key] if item.get("symbol", item.get("key")) == "XYZ")
    assert xyz[value] is None
