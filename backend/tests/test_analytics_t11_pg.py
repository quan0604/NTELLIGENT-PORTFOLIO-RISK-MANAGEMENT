"""T11 trên PostgreSQL: đối chiếu với docs/hop-dong/mau/dinh-gia.json, quyền sở hữu, tham số, trạng thái giá.

Mỗi ca dựng lại đúng kịch bản của mẫu bằng API thật (giao dịch) và SQL (giá, lần đồng bộ), rồi so từng ví dụ
với phản hồi. Giá là dữ liệu toàn cục nên mỗi ca có một schema PostgreSQL riêng (fixture pg_schema).
Ví dụ 22 và 21 (chỉ còn tiền mặt, NAV về 0) cùng ngày 15/10 nhưng khác trạng thái sổ trong mẫu; được dựng thành
hai biến thể B1 và B2 (xem CHÚ THÍCH ở các biến thể).
"""

from __future__ import annotations

import copy
import json
import time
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

from app.db.models import Asset, PriceHistory, PriceSyncRun
from app.services.assets import load_seed_file, upsert_assets
from tests.conftest import PASSWORD_A, PASSWORD_B, FakeClock
from tests.conftest import TEST_ORIGIN
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

CATALOG = Path(__file__).parent / "data" / "asset_catalog_t11.json"
MAU = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau" / "dinh-gia.json"
EMAIL_A = "lan.pham@example.com"
EMAIL_B = "minh.do@example.com"
MISSING_ID = "00000000-0000-4000-8000-000000000000"

FIXTURE = "fixture"
CSV = "csv"


# ----------------------------------------------------------------- mẫu và ví dụ
def _examples() -> dict[str, dict[str, Any]]:
    data = json.loads(MAU.read_text(encoding="utf-8"))
    return {example["name"]: example for example in data["examples"]}


EX = _examples()


def ex(name: str) -> dict[str, Any]:
    return EX[name]


def _assert_example(response: Any, example: dict[str, Any], portfolio_id: str | None) -> None:
    """Mã HTTP và thân khớp mẫu. Thân lỗi so mã và chi tiết (request_id và thông điệp không so)."""
    assert response.status_code == example["status"], (example["name"], response.text)
    expected = copy.deepcopy(example["response"])
    if "error" in expected:
        body = response.json()
        assert body["error"]["code"] == expected["error"]["code"], example["name"]
        assert body["error"]["details"] == expected["error"]["details"], example["name"]
        return
    if portfolio_id is not None and "portfolio_id" in expected:
        expected["portfolio_id"] = portfolio_id
    assert response.json() == expected, example["name"]


# ----------------------------------------------------------------- dựng thế giới thử
class World:
    """Một người dùng A (và B khi cần). Giao dịch đi qua API; giá và lần đồng bộ ghi thẳng vào bảng."""

    def __init__(self, new_client: Callable[..., TestClient], db: Session, clock: FakeClock) -> None:
        self.db = db
        self.clock = clock
        # Đồng hồ giả có thể nhảy hàng tháng về trước/sau: không để phiên hết hạn vì thời gian chờ.
        self.client = new_client(session_idle_minutes=10**7, session_absolute_hours=10**6)
        self.token = register_and_login(self.client, EMAIL_A, PASSWORD_A)
        upsert_assets(db, load_seed_file(CATALOG))
        db.commit()

    def at(self, day: str, hour: int = 20) -> None:
        """Đặt đồng hồ về 20:00 UTC của ngày đó (16:00 giờ New York cùng ngày)."""
        y, m, d = (int(part) for part in day.split("-"))
        self.clock.now = datetime(y, m, d, hour, 0, 0, tzinfo=UTC)

    def portfolio(self, name: str = "Danh mục đối chiếu") -> str:
        created = self.client.post(
            "/api/v1/portfolios", json={"name": name, "base_currency": "USD"}, headers=csrf_headers(self.token)
        )
        assert created.status_code == 201, created.text
        return str(created.json()["id"])

    def tx(self, pid: str, body: dict[str, Any]) -> None:
        response = self.client.post(
            f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(self.token)
        )
        assert response.status_code == 201, response.text

    def deposit(self, pid: str, day: str, amount: str) -> None:
        self.tx(pid, {"type": "deposit", "trade_date": day, "amount": amount})

    def withdraw(self, pid: str, day: str, amount: str) -> None:
        self.tx(pid, {"type": "withdrawal", "trade_date": day, "amount": amount})

    def buy(self, pid: str, day: str, symbol: str, quantity: str, price: str, fee: str = "0") -> None:
        self.tx(
            pid,
            {"type": "buy", "trade_date": day, "symbol": symbol, "quantity": quantity, "price": price, "fee": fee},
        )

    def sell(self, pid: str, day: str, symbol: str, quantity: str, price: str, fee: str = "0") -> None:
        self.tx(
            pid,
            {"type": "sell", "trade_date": day, "symbol": symbol, "quantity": quantity, "price": price, "fee": fee},
        )

    def prices(self, rows: Iterable[tuple[str, str, str, str, bool]]) -> None:
        """Mỗi dòng: (mã, ngày phiên, giá đóng cửa, nguồn, mô phỏng)."""
        ids = {symbol: asset_id for symbol, asset_id in self.db.execute(select(Asset.symbol, Asset.id)).all()}
        for symbol, day, close, source, simulated in rows:
            y, m, d = (int(part) for part in day.split("-"))
            self.db.add(
                PriceHistory(
                    asset_id=ids[symbol],
                    session_date=date(y, m, d),
                    close=Decimal(close),
                    source=source,
                    is_simulated=simulated,
                )
            )
        self.db.commit()

    def sync_run(self, status: str = "success", finished: datetime = datetime(2026, 10, 15, 22, 5, tzinfo=UTC)) -> None:
        self.db.add(
            PriceSyncRun(
                id=uuid.uuid4(),
                trigger="manual_csv",
                source="csv",
                status=status,
                started_at=datetime(2026, 10, 15, 22, 0, tzinfo=UTC),
                finished_at=finished,
                symbols_requested=1,
                records_upserted=2,
                records_rejected=0,
                missing=[],
                last_error=None,
            )
        )
        self.db.commit()

    def get(self, path: str, client: TestClient | None = None) -> Any:
        return (client or self.client).get(path)

    def other_client(self, new_client: Callable[..., TestClient]) -> TestClient:
        client = new_client()
        register(client, EMAIL_B, PASSWORD_B, origin=TEST_ORIGIN)
        login(client, EMAIL_B, PASSWORD_B, origin=TEST_ORIGIN)
        return client


# ----------------------------------------------------------------- kịch bản mẫu (mau/dinh-gia.json, mục Mô tả)
PRICES_A = [
    ("DEMO", "2026-10-14", "100.00", FIXTURE, True),
    ("DEMO", "2026-10-15", "120.00", FIXTURE, True),
]


def scenario_a(w: World, pid: str) -> None:
    """Nạp 1.000 ngày 13/10; mua 5 DEMO giá 100 phí 2 ngày 14/10; bán 2 DEMO giá 120 phí 1 ngày 15/10."""
    w.deposit(pid, "2026-10-13", "1000.00")
    w.buy(pid, "2026-10-14", "DEMO", "5", "100.00", "2.00")
    w.sell(pid, "2026-10-15", "DEMO", "2", "120.00", "1.00")


def scenario_b1(w: World, pid: str) -> None:
    """A cộng bán nốt 3 DEMO giá 120 phí 0 ngày 15/10 (sổ dừng sau khi bán, chưa rút).

    CHÚ THÍCH: mẫu ghi "B tại 15/10" cho cả cash_only (sau khi bán) và nav_zero (sau khi rút). Hai trạng thái
    này không cùng tồn tại trong một sổ ở cùng ngày chốt, nên cash_only dựng bằng B1 và nav_zero bằng B2.
    """
    scenario_a(w, pid)
    w.sell(pid, "2026-10-15", "DEMO", "3", "120.00", "0.00")


def scenario_b2(w: World, pid: str) -> None:
    """B1 cộng rút 1.097 ngày 15/10 (NAV về 0). Ca nạp 500 ngày 16/10 do từng test tự thêm."""
    scenario_b1(w, pid)
    w.withdraw(pid, "2026-10-15", "1097.00")


def scenario_c_no_1410(w: World, pid: str) -> None:
    """Kịch bản A. Giá DEMO 14/10 do từng test bỏ đi (mẫu thiếu giá ngày 14/10)."""
    scenario_a(w, pid)


def scenario_e(w: World, pid: str) -> None:
    w.deposit(pid, "2026-10-13", "1000.00")
    w.buy(pid, "2026-10-14", "DEMO", "5", "100.00", "2.00")
    w.buy(pid, "2026-10-14", "DEMO-B", "2", "50.00", "0.00")


def scenario_d(w: World, pid: str) -> None:
    w.deposit(pid, "2026-10-13", "1000.00")
    w.buy(pid, "2026-10-14", "DEMO", "5", "100.00", "2.00")


def prices_d() -> list[tuple[str, str, str, str, bool]]:
    """Giá DEMO: 100 ngày 14/10; không có 15/10; 120 từ 16/10 đến 30/10; 126 từ 02/11 đến 17/11 (các phiên)."""
    rows = [("DEMO", "2026-10-14", "100.00", FIXTURE, True)]
    for day in sorted(_sessions_between(date(2026, 10, 16), date(2026, 10, 30))):
        rows.append(("DEMO", day.isoformat(), "120.00", FIXTURE, True))
    for day in sorted(_sessions_between(date(2026, 11, 2), date(2026, 11, 17))):
        rows.append(("DEMO", day.isoformat(), "126.00", FIXTURE, True))
    return rows


def _sessions_between(start: date, end: date) -> list[date]:
    from app.services.calendar import xnys_sessions_through

    return [day for day in xnys_sessions_through(end, datetime(2026, 11, 17, 20, tzinfo=UTC)) if start <= day <= end]


# ----------------------------------------------------------------- phần 1: đối chiếu với mẫu
def test_valuation_full_price_matches_example_0(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/valuation")
    _assert_example(response, ex("Định giá: đủ giá, có vị thế và tiền mặt"), pid)


def test_valuation_missing_price_matches_example_1(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices([PRICES_A[0]])  # không có giá DEMO 15/10
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-15")
    _assert_example(response, ex("Định giá: thiếu giá DEMO ngày chốt"), pid)


def test_valuation_empty_portfolio_matches_example_2(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-15")
    _assert_example(response, ex("Định giá: sổ trống, chưa có giao dịch"), pid)


def test_valuation_cash_only_matches_example_3(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_b1(world, pid)  # trạng thái sau khi bán nốt, trước khi rút
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-15")
    _assert_example(response, ex("Định giá: chỉ còn tiền mặt, đã bán hết DEMO"), pid)


def test_valuation_nav_zero_matches_example_4(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_b2(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-15")
    _assert_example(response, ex("Định giá: NAV về 0 sau khi rút hết"), pid)


def test_valuation_future_as_of_is_422_example_5(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/valuation?as_of=2026-10-16")
    _assert_example(response, ex("Định giá: as_of sau hôm nay"), pid)


def test_other_users_portfolio_is_404_example_6(world: World, new_client: Callable[..., TestClient]) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    other = world.other_client(new_client)
    response = world.get(f"/api/v1/portfolios/{pid}/valuation", client=other)
    _assert_example(response, ex("Định giá: danh mục không thuộc về người dùng"), None)


def test_performance_all_matches_example_7(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: đủ giá"), pid)


def test_performance_1m_matches_example_8(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=1M")
    _assert_example(response, ex("Hiệu suất 1M: đủ giá"), pid)


def test_performance_3m_matches_example_9(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=3M")
    _assert_example(response, ex("Hiệu suất 3M: đủ giá"), pid)


def test_performance_ytd_matches_example_10(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=YTD")
    _assert_example(response, ex("Hiệu suất YTD: đủ giá"), pid)


def test_performance_mixed_sources_matches_example_11(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(
        [
            ("DEMO", "2026-10-14", "100.00", CSV, False),
            ("DEMO", "2026-10-15", "120.00", FIXTURE, True),
        ]
    )
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: giá trộn nhiều nguồn"), pid)


def test_performance_missing_price_matches_example_12(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices([PRICES_A[1]])  # không có DEMO 14/10
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: thiếu giá DEMO 14/10"), pid)


def test_performance_empty_portfolio_matches_example_13(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-15&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: danh mục chưa có giao dịch"), pid)


def test_performance_as_of_before_first_transaction_matches_example_14(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-09&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: ngày chốt sớm hơn giao dịch đầu tiên"), pid)


def test_performance_only_first_capital_session_matches_example_15(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-13&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: kỳ chỉ có phiên cấp vốn đầu tiên"), pid)


def test_performance_recapitalized_matches_example_16(world: World) -> None:
    world.at("2026-10-16")
    pid = world.portfolio()
    scenario_b2(world, pid)
    world.deposit(pid, "2026-10-16", "500.00")
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-10-16&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: NAV về 0 rồi nạp vốn lại"), pid)


def test_performance_1m_after_gap_matches_example_37(world: World) -> None:
    world.at("2026-11-17")
    pid = world.portfolio()
    scenario_d(world, pid)
    world.prices(prices_d())
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-11-17&period=1M")
    _assert_example(response, ex("Hiệu suất 1M: giá thiếu rồi xuất hiện lại"), pid)


def test_performance_all_spans_gap_matches_example_38(world: World) -> None:
    world.at("2026-11-17")
    pid = world.portfolio()
    scenario_d(world, pid)
    world.prices(prices_d())
    response = world.get(f"/api/v1/portfolios/{pid}/performance?as_of=2026-11-17&period=ALL")
    _assert_example(response, ex("Hiệu suất ALL: cùng danh mục, kỳ bao trùm đoạn thiếu"), pid)


def test_allocation_by_symbol_matches_example_17(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension=symbol&as_of=2026-10-15")
    _assert_example(response, ex("Phân bổ theo mã"), pid)


def test_allocation_by_asset_type_matches_example_18(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_a(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension=asset_type&as_of=2026-10-15")
    _assert_example(response, ex("Phân bổ theo loại tài sản"), pid)


def test_allocation_by_sector_with_unclassified_matches_example_19(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_e(world, pid)
    world.prices(
        [
            ("DEMO", "2026-10-15", "120.00", FIXTURE, True),
            ("DEMO-B", "2026-10-15", "55.00", FIXTURE, True),
        ]
    )
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension=sector&as_of=2026-10-15")
    _assert_example(response, ex("Phân bổ theo ngành: có một mã không có ngành"), pid)


def test_allocation_missing_price_matches_example_20(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_c_no_1410(world, pid)
    world.prices([PRICES_A[1]])  # không có DEMO 14/10
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension=symbol&as_of=2026-10-14")
    _assert_example(response, ex("Phân bổ: thiếu giá DEMO 14/10"), pid)


def test_allocation_nav_zero_matches_example_21(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_b2(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension=symbol&as_of=2026-10-15")
    _assert_example(response, ex("Phân bổ: NAV về 0 sau khi rút hết"), pid)


def test_allocation_cash_only_matches_example_22(world: World) -> None:
    world.at("2026-10-15")
    pid = world.portfolio()
    scenario_b1(world, pid)
    world.prices(PRICES_A)
    response = world.get(f"/api/v1/portfolios/{pid}/allocation?dimension=symbol&as_of=2026-10-15")
    _assert_example(response, ex("Phân bổ: chỉ còn tiền mặt"), pid)


def test_price_status_ok_matches_example_23(world: World) -> None:
    world.at("2026-10-15")
    world.prices(PRICES_A)
    world.sync_run()
    response = world.get("/api/v1/prices/status")
    _assert_example(response, ex("Trạng thái giá: đã đủ đến phiên kỳ vọng"), None)


def test_price_status_stale_matches_example_24(world: World) -> None:
    world.at("2026-10-16")
    world.prices([PRICES_A[0]])  # giá mới nhất 14/10
    world.sync_run()
    response = world.get("/api/v1/prices/status")
    _assert_example(response, ex("Trạng thái giá: cũ hơn phiên kỳ vọng"), None)


def test_price_status_empty_store_matches_example_25(world: World) -> None:
    world.at("2026-10-15")
    response = world.get("/api/v1/prices/status")
    _assert_example(response, ex("Trạng thái giá: kho chưa có giá nào"), None)


# ----------------------------------------------------------------- fixture
@pytest.fixture
def world(new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock) -> World:
    return World(new_client, db_session, clock)


@pytest.fixture
def anonymous(new_client: Callable[..., TestClient], db_session: Session) -> TestClient:
    upsert_assets(db_session, load_seed_file(CATALOG))
    db_session.commit()
    return new_client()
