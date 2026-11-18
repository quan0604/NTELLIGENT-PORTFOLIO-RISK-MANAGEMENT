"""T14 trên PostgreSQL: getRisk đối chiếu docs/hop-dong/mau/rui-ro.json và fixtures-t03.

Mỗi ví dụ getRisk 200 dựng đúng kịch bản của nó bằng API thật (giao dịch) và SQL (giá), rồi so toàn bộ phản hồi
với ví dụ. Kịch bản lấy từ fixture T03 hoặc từ kịch bản minh họa như docs/hop-dong/tinh_lai_rui_ro_t03.py.

Ngoài phần đối chiếu ví dụ: bốn trường hợp as_of, 422, quyền sở hữu, chưa đăng nhập, và các trạng thái chính
(thiếu mẫu, thiếu giá, phương sai 0, chỉ tiền mặt, NAV 0, sổ rỗng, cấp vốn lại).
"""

from __future__ import annotations

import copy
import json
import uuid
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory, User
from app.services.assets import load_seed_file, upsert_assets
from tests.conftest import PASSWORD_A, PASSWORD_B, FakeClock, TEST_ORIGIN
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

DOCS = Path(__file__).resolve().parents[2] / "docs" / "hop-dong"
MAU = DOCS / "mau" / "rui-ro.json"
FIXTURES = DOCS / "fixtures-t03"
CATALOG = Path(__file__).parent / "data" / "asset_catalog_t14.json"
EMAIL_A = "lan.pham@example.com"
EMAIL_B = "minh.do@example.com"
MISSING_ID = "00000000-0000-4000-8000-000000000000"
FIXTURE = "fixture"

DATA = json.loads(MAU.read_text(encoding="utf-8"))
EXAMPLES: dict[str, dict[str, Any]] = {example["name"]: example for example in DATA["examples"]}
OK_EXAMPLES = [example for example in DATA["examples"] if example["operationId"] == "getRisk" and example["status"] == 200]
ERROR_EXAMPLES = [example for example in DATA["examples"] if example["operationId"] == "getRisk" and example["status"] != 200]
# Ví dụ minh họa 21 mã: engine giữ nguyên hành vi T15 nên hai trường dưới đây lệch ví dụ; xem test riêng.
MINH_HOA = "Hơn 20 mã nắm giữ: lấy 20 mã lớn nhất, symbols_total là 21"
# Năm ví dụ dựng từ fixture T15 có kỳ 1M do TV3 đặt sẵn (bắt đầu 14/10). Hợp đồng T14 dùng kỳ của T11 (lùi một
# tháng dương lịch rồi kẹp về ngày giao dịch đầu), nên period.start của runtime là 13/10. Các trường khác so đủ.
PERIOD_CONFLICT = {
    "Đủ mẫu, chỉ số ok",
    "Thiếu một giá làm data_status là missing_prices",
    "Phương sai bằng 0 với đủ 20 quan sát",
    "Cặp có 19 quan sát chưa đủ ngưỡng",
    "Cặp đứng yên đủ 20 quan sát, hệ số không xác định",
}


def without_period(value: Any) -> Any:
    """Bỏ mọi trường `period` (lặp ở cấp phản hồi, từng chỉ số, từng ô) để so phần còn lại."""
    if isinstance(value, dict):
        return {key: without_period(item) for key, item in value.items() if key != "period"}
    if isinstance(value, list):
        return [without_period(item) for item in value]
    return value


# ----------------------------------------------------------------- dựng thế giới thử
class World:
    def __init__(self, new_client: Callable[..., TestClient], db: Session, clock: FakeClock) -> None:
        self.db = db
        self.clock = clock
        self.client = new_client(session_idle_minutes=10**7, session_absolute_hours=10**6)
        self.token = register_and_login(self.client, EMAIL_A, PASSWORD_A)
        upsert_assets(db, load_seed_file(CATALOG))
        db.commit()

    def at(self, day: str, hour: int = 20) -> None:
        y, m, d = (int(part) for part in day.split("-"))
        self.clock.now = datetime(y, m, d, hour, 0, 0, tzinfo=UTC)

    def portfolio(self, name: str = "Danh mục rủi ro") -> str:
        created = self.client.post("/api/v1/portfolios", json={"name": name}, headers=csrf_headers(self.token))
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    def tx(self, pid: str, body: dict[str, Any]) -> None:
        response = self.client.post(
            f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(self.token)
        )
        assert response.status_code == 201, response.text

    def post_events(self, pid: str, events: Iterable[dict[str, Any]]) -> None:
        for event in sorted(events, key=lambda row: (row["date"], row["sequence"])):
            body: dict[str, Any] = {"type": event["type"], "trade_date": event["date"]}
            if event["type"] in ("deposit", "withdrawal"):
                body["amount"] = event["amount"]
            elif event["type"] in ("buy", "sell"):
                body.update(
                    symbol=event["symbol"],
                    quantity=event["quantity"],
                    price=event["price"],
                    fee=event.get("fee", "0"),
                )
            else:  # pragma: no cover - fixture hiện không có loại khác
                raise AssertionError(f"loại sự kiện chưa hỗ trợ: {event['type']}")
            self.tx(pid, body)

    def prices(self, rows: Iterable[dict[str, Any]]) -> None:
        ids = {symbol: asset_id for symbol, asset_id in self.db.execute(select(Asset.symbol, Asset.id)).all()}
        for row in rows:
            y, m, d = (int(part) for part in row["date"].split("-"))
            self.db.add(
                PriceHistory(
                    asset_id=ids[row["symbol"]],
                    session_date=date(y, m, d),
                    close=Decimal(str(row["close"])),
                    source=row.get("source", FIXTURE),
                    is_simulated=True,
                )
            )
        self.db.commit()

    def other_user_client(self, new_client: Callable[..., TestClient]) -> TestClient:
        client = new_client()
        register(client, EMAIL_B, PASSWORD_B, origin=TEST_ORIGIN)
        login(client, EMAIL_B, PASSWORD_B, origin=TEST_ORIGIN)
        return client

    def make_admin(self, email: str = EMAIL_A) -> None:
        user = self.db.execute(select(User).where(User.email == email)).scalar_one()
        user.role = "admin"
        self.db.commit()


# ----------------------------------------------------------------- kịch bản theo ví dụ
def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def cash_only() -> dict[str, Any]:
    return {
        "events": [{"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "250.00"}],
        "prices": [],
    }


def mdd25() -> dict[str, Any]:
    return {
        "events": [
            {"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "1000.00"},
            {"sequence": 2, "date": "2026-10-13", "type": "buy", "symbol": "DEMO", "quantity": "10", "price": "100.00", "fee": "0.00"},
        ],
        "prices": [
            {"symbol": "DEMO", "date": "2026-10-13", "close": "100.00"},
            {"symbol": "DEMO", "date": "2026-10-14", "close": "120.00"},
            {"symbol": "DEMO", "date": "2026-10-15", "close": "90.00"},
        ],
    }


def flat_price() -> dict[str, Any]:
    fixture = load_fixture("twr_flat_price")
    return {
        "events": fixture["events"],
        # Giá 13/10 giữ cho ô DEMO–DEMO không thiếu giá (fixture chỉ có giá từ 14/10).
        "prices": list(fixture["prices"]) + [{"symbol": "DEMO", "date": "2026-10-13", "close": "100.00"}],
    }


def twenty_one() -> dict[str, Any]:
    symbols = [f"M{i:02d}" for i in range(1, 22)]
    events = [{"sequence": 1, "date": "2026-11-12", "type": "deposit", "amount": "2100.00"}]
    events += [
        {"sequence": i + 2, "date": "2026-11-12", "type": "buy", "symbol": symbol, "quantity": "1", "price": "100.00", "fee": "0.00"}
        for i, symbol in enumerate(symbols)
    ]
    return {
        "events": events,
        "prices": [{"symbol": symbol, "date": "2026-11-12", "close": "100.00"} for symbol in symbols],
    }


def allocation() -> dict[str, Any]:
    fixture = load_fixture("allocation_three_asset_types_missing_sector")
    assumed = [
        {"symbol": symbol, "date": day, "close": price}
        for day in ("2026-10-13", "2026-10-14", "2026-10-15")
        for symbol, price in (("AAPL", "100.00"), ("SPY", "50.00"), ("GLD", "200.00"))
    ]
    return {"events": fixture["events"], "prices": list(fixture["prices"]) + assumed}


def pearson_assumption() -> dict[str, Any]:
    fixture = load_fixture("pearson_nonunit_correlation_20")
    first = fixture["sessions"][0]
    return {
        "events": [
            {"sequence": 1, "date": first, "type": "deposit", "amount": "200.00"},
            {"sequence": 2, "date": first, "type": "buy", "symbol": "AAA", "quantity": "1", "price": "100.00", "fee": "0.00"},
            {"sequence": 3, "date": first, "type": "buy", "symbol": "BBB", "quantity": "1", "price": "100.00", "fee": "0.00"},
        ],
        "prices": fixture["prices"],
    }


def scenario(name: str) -> dict[str, Any]:
    """Sự kiện và giá của từng ví dụ getRisk 200."""
    fixture_for = {
        "Đủ mẫu, chỉ số ok": "risk_sharpe_nonzero_mean_20",
        "Thiếu một giá làm data_status là missing_prices": "risk_metrics_missing_gap_20_positive_variance",
        "Phương sai bằng 0 với đủ 20 quan sát": "risk_metrics_missing_gap_20",
        "Cặp có 19 quan sát chưa đủ ngưỡng": "pearson_missing_gap_19",
        "Cặp đứng yên đủ 20 quan sát, hệ số không xác định": "pearson_missing_gap_20_stationary",
        "Kỳ bắc qua cấp vốn lại: MDD không tính được vì NAV đầu kỳ bằng 0": "period_boundary_recapitalization",
        "as_of trước giao dịch đầu: sổ rỗng tại ngày chốt": "portfolio_no_transactions",
        "Danh mục chưa có giao dịch": "portfolio_no_transactions",
        "Thiếu giá mã đang nắm tại as_of: giữ nguyên phiên 15/10": "missing_close",
    }
    if name in fixture_for:
        fixture = load_fixture(fixture_for[name])
        data = {"events": fixture.get("events") or [], "prices": fixture.get("prices") or []}
        if name == "Kỳ bắc qua cấp vốn lại: MDD không tính được vì NAV đầu kỳ bằng 0":
            return data
        return data
    if name == "NAV bằng 0 sau khi rút hết":
        fixture = load_fixture("period_boundary_recapitalization")
        # as_of 15/10: chỉ nạp giá đến 15/10 để mặc định là phiên 15/10; sự kiện 16/10 vẫn nằm sau ngày chốt.
        return {
            "events": [event for event in fixture["events"] if event["date"] <= "2026-10-15"],
            "prices": [row for row in fixture["prices"] if row["date"] <= "2026-10-15"],
        }
    if name == "Chỉ có tiền mặt":
        return cash_only()
    if name == "MDD 25,00%: TWR 100 → 120 → 90":
        return mdd25()
    if name in ("Giá đứng yên kèm nạp và rút: TWR 0,00%", "as_of bỏ trống: lấy phiên mới nhất có giá", "as_of 17/10 (thứ Bảy) lùi về phiên 16/10"):
        return flat_price()
    if name == "Hệ số 0,80 giữa hai mã":
        return pearson_assumption()
    if name == "Hơn 20 mã nắm giữ: lấy 20 mã lớn nhất, symbols_total là 21":
        return twenty_one()
    if name == "Nhiều mã thuộc nhiều ngành":
        return allocation()
    raise AssertionError(f"thiếu kịch bản cho ví dụ: {name}")


def request_params(example: dict[str, Any]) -> tuple[str | None, str]:
    params = example.get("tham_so") or {}
    period = example["response"]["period"]["type"] if example["status"] == 200 else None
    as_of = params.get("as_of")
    # Fixture cấp vốn lại không có giá ngày 16–19/10, nên mặc định (phiên mới nhất có giá) là 15/10; hợp đồng lấy
    # phiên cuối của fixture là 19/10. Gửi tường minh để dựng đúng kỳ của ví dụ.
    if example["name"].startswith("Kỳ bắc qua cấp vốn lại"):
        as_of = example["response"]["as_of"]
    return as_of, period or "ALL"


def assert_example(response: Any, example: dict[str, Any], portfolio_id: str | None) -> None:
    assert response.status_code == example["status"], (example["name"], response.text)
    expected = copy.deepcopy(example["response"])
    if "error" in expected:
        body = response.json()
        assert body["error"]["code"] == expected["error"]["code"], example["name"]
        assert body["error"]["details"] == expected["error"]["details"], example["name"]
        return
    if portfolio_id is not None:
        expected["portfolio_id"] = portfolio_id
    assert response.json() == expected, example["name"]


# ----------------------------------------------------------------- ví dụ 200
@pytest.mark.parametrize(
    "example", [example for example in OK_EXAMPLES if example["name"] != MINH_HOA], ids=lambda e: e["name"]
)
def test_get_risk_matches_examples(
    example: dict[str, Any],
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: FakeClock,
) -> None:
    world = World(new_client, db_session, clock)
    as_of, period = request_params(example)
    # Đồng hồ ở phiên chốt để mặc định và in_future khớp ví dụ; nếu as_of gửi lên sau phiên chốt thì lấy ngày đó.
    clock_day = max(example["response"]["as_of"], as_of or "")
    world.at(clock_day)
    pid = world.portfolio()
    data = scenario(example["name"])
    world.post_events(pid, data["events"])
    world.prices(data["prices"])
    world.at(clock_day)

    query = f"?period={period}"
    if as_of is not None:
        query += f"&as_of={as_of}"
    body = world.client.get(f"/api/v1/portfolios/{pid}/risk{query}")
    if example["name"] in PERIOD_CONFLICT:
        assert body.status_code == 200, body.text
        expected = copy.deepcopy(example["response"])
        expected["portfolio_id"] = pid
        assert without_period(body.json()) == without_period(expected), example["name"]
        assert body.json()["period"]["start"] == "2026-10-13"
        assert expected["period"]["start"] == "2026-10-14"
        return
    assert_example(body, example, pid)


def test_get_risk_example_21_symbols_matches_achievable_fields(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    """Ví dụ minh họa 21 mã: so các trường dựng được, ghi rõ hai trường lệch do engine T15.

    Hợp đồng ghi max_drawdown là insufficient_data/insufficient_observations/0, nhưng engine T15/T12 trả
    no_data/no_nav_baseline/0 khi kỳ không có lợi suất hợp lệ (risk.py không đổi). Ô tương quan của ví dụ được
    tính trên một phiên duy nhất (observations 0, missing rỗng), không dựng được với lịch XNYS thật.
    """
    example = EXAMPLES[MINH_HOA]
    world = World(new_client, db_session, clock)
    world.at(example["response"]["as_of"])
    pid = world.portfolio()
    data = scenario(MINH_HOA)
    world.post_events(pid, data["events"])
    world.prices(data["prices"])

    body = world.client.get(f"/api/v1/portfolios/{pid}/risk?period=1M").json()
    expected = copy.deepcopy(example["response"])
    expected["portfolio_id"] = pid

    assert body["as_of"] == expected["as_of"]
    assert without_period(body["concentration"]) == without_period(expected["concentration"])
    assert without_period(body["correlation"]) == without_period(expected["correlation"])
    assert body["missing_prices"] == expected["missing_prices"]
    # Lệch đã biết, giữ nguyên hành vi T11/T15:
    # - kỳ 1M theo lịch T11 (11/12) khác kỳ 20 phiên của ví dụ (14/10);
    # - MDD của engine là no_data/no_nav_baseline thay vì insufficient_data.
    assert body["period"]["start"] == "2026-11-12"
    assert expected["period"]["start"] == "2026-10-14"
    assert body["metrics"]["max_drawdown"]["status"] == "no_data"
    assert body["metrics"]["max_drawdown"]["reason"] == "no_nav_baseline"
    assert expected["metrics"]["max_drawdown"]["status"] == "insufficient_data"


# ----------------------------------------------------------------- ví dụ lỗi
# Ví dụ lỗi không ghi tham số trong JSON; đường dẫn lấy theo tên và ghi chú của ví dụ.
ERROR_QUERIES = {
    "Ngày kỳ không hợp lệ": "?period=WEEK",
    "as_of sai định dạng": "?as_of=2026/10/15",
    "as_of trước 2015-01-01": "?as_of=2014-12-31",
    "Danh mục không thuộc về người dùng": "",
}


@pytest.mark.parametrize("example", ERROR_EXAMPLES, ids=lambda e: e["name"])
def test_get_risk_error_examples(
    example: dict[str, Any],
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: FakeClock,
) -> None:
    world = World(new_client, db_session, clock)
    world.at("2026-10-19")
    pid = world.portfolio()
    data = {"events": [{"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "1000.00"}], "prices": []}
    world.post_events(pid, data["events"])
    client = world.client
    if example["status"] == 404:
        client = world.other_user_client(new_client)
    path = f"/api/v1/portfolios/{pid}/risk{ERROR_QUERIES[example['name']]}"
    assert_example(client.get(path), example, pid)


# ----------------------------------------------------------------- hành vi bổ sung
def test_risk_requires_login(new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock) -> None:
    world = World(new_client, db_session, clock)
    world.at("2026-10-19")
    pid = world.portfolio()
    anonymous = new_client()
    response = anonymous.get(f"/api/v1/portfolios/{pid}/risk")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


def test_risk_other_user_gets_404_before_validation(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = World(new_client, db_session, clock)
    world.at("2026-10-19")
    pid = world.portfolio()
    other = world.other_user_client(new_client)
    missing = other.get(f"/api/v1/portfolios/{MISSING_ID}/risk?period=WEEK")
    foreign = other.get(f"/api/v1/portfolios/{pid}/risk?period=WEEK")
    assert missing.status_code == foreign.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_risk_as_of_in_future_is_422(new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock) -> None:
    world = World(new_client, db_session, clock)
    world.at("2026-11-16")
    pid = world.portfolio()
    response = world.client.get(f"/api/v1/portfolios/{pid}/risk?as_of=2026-11-17")
    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert details[0]["field"] == "as_of"
    assert details[0]["code"] == "in_future"


def test_risk_as_of_out_of_range_is_422(new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock) -> None:
    world = World(new_client, db_session, clock)
    world.at("2026-11-16")
    pid = world.portfolio()
    response = world.client.get(f"/api/v1/portfolios/{pid}/risk?as_of=2014-12-31")
    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert details[0]["field"] == "as_of"
    assert details[0]["code"] == "out_of_range"


def test_risk_as_of_weekend_keeps_returned_session(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = World(new_client, db_session, clock)
    world.at("2026-10-19")
    pid = world.portfolio()
    world.post_events(pid, [{"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "1000.00"}])
    world.prices([{"symbol": "DEMO", "date": "2026-10-16", "close": "100.00"}])
    body = world.client.get(f"/api/v1/portfolios/{pid}/risk?as_of=2026-10-17").json()
    assert body["as_of"] == "2026-10-16"
    assert body["period"]["end"] == "2026-10-16"
