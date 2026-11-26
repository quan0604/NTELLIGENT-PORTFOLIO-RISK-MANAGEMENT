"""T26 / E1-E2 trên PostgreSQL: nạp demo VN, sync-fx, và năm endpoint thị trường qua API thật.

Dữ liệu là mô phỏng (fixture trong app/market_data/data). Không gọi nhà cung cấp thật. Mỗi phản hồi được đối
chiếu với docs/hop-dong/openapi.yaml bằng assert_matches_contract.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory
from app.services import markets as markets_service
from app.services.markets import FxProviderError, FxRecord, FxSyncBusy, run_fx_sync, seed_market_demo
from tests.conftest import PASSWORD_A, START, TEST_ORIGIN, FakeClock
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

ADMIN_EMAIL = "quan.admin.markets@example.com"
USER_EMAIL = "minh.user.markets@example.com"
VN_CATALOG = Path(__file__).resolve().parents[1] / "app" / "market_data" / "data" / "vn_catalog_demo.json"
VN_SYMBOLS = [row["symbol"] for row in json.loads(VN_CATALOG.read_text(encoding="utf-8"))["assets"]]


@pytest.fixture
def user(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    c = new_client()
    token = register_and_login(c, USER_EMAIL, PASSWORD_A)
    return c, token


@pytest.fixture
def client(user: tuple[TestClient, str]) -> TestClient:
    return user[0]


@pytest.fixture
def seeded(db_session: Session) -> Session:
    seed_market_demo(db_session, now=START)
    db_session.commit()
    return db_session


# ----------------------------------------------------------------- nạp demo
def test_seed_market_demo_loads_twenty_vn_assets_as_vnd_simulated(db_session: Session) -> None:
    counts = seed_market_demo(db_session, now=START)
    db_session.commit()
    assert counts["assets"] == 20
    assert counts["fee_schedules"] == 2
    rows = db_session.query(Asset).filter(Asset.symbol.in_(VN_SYMBOLS)).all()
    assert len(rows) == 20
    assert {row.currency for row in rows} == {"VND"}
    assert {row.lot_size for row in rows} == {100}
    assert {row.exchange for row in rows} == {"XSTC", "HSTC"}
    prices = db_session.query(PriceHistory).join(Asset).filter(Asset.symbol == "MSA").all()
    assert prices and all(p.currency == "VND" and p.is_simulated and p.source == "fixture" for p in prices)


def test_seed_market_demo_is_idempotent(db_session: Session) -> None:
    seed_market_demo(db_session, now=START)
    db_session.commit()
    again = seed_market_demo(db_session, now=START)
    db_session.commit()
    assert again["price_inserted"] == 0
    assert again["price_updated"] == 0
    assert again["price_unchanged"] == 200
    assert db_session.query(PriceHistory).count() == 200


# ----------------------------------------------------------------- GET /exchanges
def test_list_exchanges_hides_legacy_placeholder_and_marks_vn_simulated(
    client: TestClient, seeded: Session
) -> None:
    response = client.get("/api/v1/exchanges")
    assert response.status_code == 200, response.text
    assert_matches_contract("listExchanges", 200, response)
    by_mic = {item["mic"]: item for item in response.json()["items"]}
    assert sorted(by_mic) == ["ARCX", "HSTC", "XNAS", "XNYS", "XSTC"]
    assert by_mic["XSTC"]["is_simulated"] is True
    assert by_mic["XNYS"]["is_simulated"] is False
    assert by_mic["XSTC"]["close_time"] == "14:45"


def test_list_exchanges_requires_session(new_client: Callable[..., TestClient], seeded: Session) -> None:
    anonymous = new_client()
    response = anonymous.get("/api/v1/exchanges")
    assert response.status_code == 401
    assert_matches_contract("listExchanges", 401, response)


# ----------------------------------------------------------------- GET /exchanges/{mic}/sessions
def test_sessions_skip_tet_gap_and_weekends(client: TestClient, seeded: Session) -> None:
    response = client.get("/api/v1/exchanges/XSTC/sessions", params={"from": "2026-02-10", "to": "2026-02-25"})
    assert response.status_code == 200, response.text
    assert_matches_contract("listExchangeSessions", 200, response)
    dates = [item["session_date"] for item in response.json()["items"]]
    assert dates == [
        "2026-02-10", "2026-02-11", "2026-02-12", "2026-02-13",
        "2026-02-23", "2026-02-24", "2026-02-25",
    ]


def test_sessions_unknown_mic_is_404(client: TestClient, seeded: Session) -> None:
    response = client.get("/api/v1/exchanges/NOSUCH/sessions", params={"from": "2026-02-10", "to": "2026-02-11"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_sessions_range_checks_return_422(client: TestClient, seeded: Session) -> None:
    backwards = client.get("/api/v1/exchanges/XSTC/sessions", params={"from": "2026-03-01", "to": "2026-02-01"})
    assert backwards.status_code == 422
    assert backwards.json()["error"]["details"][0]["code"] == "invalid_range"
    too_long = client.get("/api/v1/exchanges/XSTC/sessions", params={"from": "2025-01-01", "to": "2026-06-01"})
    assert too_long.status_code == 422
    assert too_long.json()["error"]["details"][0]["code"] == "range_too_large"


# ----------------------------------------------------------------- GET /fee-schedules
def test_fee_schedules_are_simulated_and_filterable(client: TestClient, seeded: Session) -> None:
    response = client.get("/api/v1/fee-schedules", params={"exchange": "xstc"})
    assert response.status_code == 200, response.text
    assert_matches_contract("listFeeSchedules", 200, response)
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["exchange_mic"] == "XSTC"
    assert item["buy_fee_rate"] == "0.00150000"
    assert item["sell_tax_rate"] == "0.00100000"
    assert item["is_simulated"] is True


# ----------------------------------------------------------------- GET /fx-rates
def test_fx_rates_validate_currency_and_serve_simulated_series(client: TestClient, db_session: Session) -> None:
    assert run_fx_sync(db_session, markets_service.FixtureFxProvider(), as_of=date(2026, 10, 31)).status == "success"
    db_session.commit()
    response = client.get("/api/v1/fx-rates", params={"base": "USD", "quote": "VND"})
    assert response.status_code == 200, response.text
    assert_matches_contract("listFxRates", 200, response)
    items = response.json()["items"]
    assert items and all(item["is_simulated"] and item["source"] == "fixture" for item in items)
    assert all(len(item["rate"].split(".")[1]) == 8 for item in items)

    bad = client.get("/api/v1/fx-rates", params={"base": "EUR"})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"


# ----------------------------------------------------------------- POST /admin/fx-sync
def _make_admin(db_session: Session) -> None:
    db_session.execute(text("UPDATE users SET role = 'admin' WHERE email = :email"), {"email": ADMIN_EMAIL})
    db_session.commit()


def test_admin_fx_sync_runs_once_then_reports_unchanged(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    admin = new_client()
    token = register_and_login(admin, ADMIN_EMAIL, PASSWORD_A)
    _make_admin(db_session)

    first = admin.post("/api/v1/admin/fx-sync", headers=csrf_headers(token))
    assert first.status_code == 202, first.text
    assert_matches_contract("adminSyncFx", 202, first)
    body = first.json()
    assert body["status"] == "success" and body["inserted"] == 22 and body["rejected"] == 0

    second = admin.post("/api/v1/admin/fx-sync", headers=csrf_headers(token))
    assert second.status_code == 202, second.text
    assert second.json()["inserted"] == 0 and second.json()["unchanged"] == 22


def test_fx_sync_requires_csrf_and_admin(user: tuple[TestClient, str]) -> None:
    client, token = user
    no_csrf = client.post("/api/v1/admin/fx-sync")
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "csrf_failed"
    assert_matches_contract("adminSyncFx", 403, no_csrf)

    # Người dùng thường có CSRF đúng vẫn bị từ chối vì không phải quản trị viên.
    forbidden = client.post("/api/v1/admin/fx-sync", headers=csrf_headers(token))
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "forbidden"
    assert_matches_contract("adminSyncFx", 403, forbidden)


def test_fx_sync_busy_lock_returns_409(
    new_client: Callable[..., TestClient], db_session: Session, pg_schema: tuple[Any, str]
) -> None:
    from sqlalchemy.orm import sessionmaker

    admin = new_client()
    token = register_and_login(admin, ADMIN_EMAIL, PASSWORD_A)
    _make_admin(db_session)

    engine, _schema = pg_schema
    holder = sessionmaker(bind=engine)()
    try:
        holder.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": markets_service.FX_SYNC_LOCK_KEY})
        response = admin.post("/api/v1/admin/fx-sync", headers=csrf_headers(token))
        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == "sync_already_running"
        assert_matches_contract("adminSyncFx", 409, response)
    finally:
        holder.rollback()
        holder.close()


# ----------------------------------------------------------------- phân loại dòng lỗi của tỷ giá
class _StaticProvider:
    def __init__(self, records: list[FxRecord]) -> None:
        self._records = records

    def fetch(self) -> list[FxRecord]:
        return self._records


def _rec(base: str, quote: str, rate: str, day: date = date(2026, 10, 1)) -> FxRecord:
    return FxRecord(base=base, quote=quote, rate_date=day, rate=Decimal(rate), source="fixture", is_simulated=True)


def test_fx_sync_partial_when_some_rows_invalid(db_session: Session) -> None:
    provider = _StaticProvider([_rec("USD", "VND", "25400"), _rec("EUR", "VND", "27000"), _rec("USD", "VND", "0")])
    result = run_fx_sync(db_session, provider, as_of=date(2026, 10, 1))  # type: ignore[arg-type]
    db_session.commit()
    assert result.status == "partial"
    assert result.inserted == 1 and result.rejected == 2
    assert result.rejected_codes == ("rate_not_positive", "unsupported_currency")


def test_fx_sync_failed_when_nothing_valid(db_session: Session) -> None:
    provider = _StaticProvider([_rec("USD", "USD", "1")])
    result = run_fx_sync(db_session, provider, as_of=date(2026, 10, 1))  # type: ignore[arg-type]
    assert result.status == "failed" and result.inserted == 0


def test_fixture_provider_rejects_non_simulated_file(tmp_path: Any) -> None:
    path = tmp_path / "fx.json"
    path.write_text('{"is_simulated": false, "rates": []}', encoding="utf-8")
    with pytest.raises(FxProviderError):
        markets_service.FixtureFxProvider(path).fetch()


def test_busy_lock_raises_fx_sync_busy(db_session: Session, pg_schema: tuple[Any, str]) -> None:
    from sqlalchemy.orm import sessionmaker

    engine, _schema = pg_schema
    holder = sessionmaker(bind=engine)()
    try:
        holder.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": markets_service.FX_SYNC_LOCK_KEY})
        with pytest.raises(FxSyncBusy):
            run_fx_sync(db_session, _StaticProvider([]), as_of=date(2026, 10, 1))  # type: ignore[arg-type]
    finally:
        holder.rollback()
        holder.close()


# ----------------------------------------------------------------- symbol trùng ở nhiều sàn
def _add_second_listing(db_session: Session) -> None:
    """Thêm AAPL ở XNAS cạnh AAPL ở XNYS (hợp lệ theo unique (symbol, exchange))."""
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, sector, currency, exchange, is_active, lot_size)"
            " VALUES ('AAPL', 'Apple (Nasdaq)', 'stock', 'Information Technology', 'USD', 'XNAS', true, 1)"
        )
    )
    db_session.commit()


def test_find_active_asset_reports_ambiguous_symbol(db_session: Session) -> None:
    from app.services.assets import AmbiguousSymbol, find_active_asset_by_symbol

    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active)"
            " VALUES ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true)"
        )
    )
    db_session.commit()
    assert find_active_asset_by_symbol(db_session, "AAPL") is not None
    _add_second_listing(db_session)
    with pytest.raises(AmbiguousSymbol) as info:
        find_active_asset_by_symbol(db_session, "AAPL")
    assert sorted(row.exchange for row in info.value.candidates) == ["XNAS", "XNYS"]


def test_transaction_service_maps_ambiguous_symbol_to_422(db_session: Session) -> None:
    from app.core.errors import ApiError
    from app.services.transactions import _find_asset

    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active)"
            " VALUES ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true)"
        )
    )
    _add_second_listing(db_session)
    with pytest.raises(ApiError) as info:
        _find_asset(db_session, "AAPL")
    assert info.value.status_code == 422
    assert info.value.code == "ambiguous_symbol"
    assert sorted(item["message"].split(":")[0] for item in info.value.details) == ["Sàn XNAS", "Sàn XNYS"]


def test_price_repository_refuses_symbol_listed_on_two_exchanges(db_session: Session) -> None:
    from datetime import datetime

    from app.market_data.sql_repository import AmbiguousSymbolError, SqlPriceHistoryRepository
    from app.market_data.types import PriceRecord

    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active)"
            " VALUES ('AAPL', 'Apple', 'stock', 'USD', 'XNYS', true)"
        )
    )
    _add_second_listing(db_session)
    repo = SqlPriceHistoryRepository(db_session, sync_run_id=None, updated_at=datetime(2026, 10, 13, tzinfo=UTC))
    record = PriceRecord(symbol="AAPL", session_date=date(2026, 10, 13), close=Decimal("100"), source="csv", is_simulated=False)
    with pytest.raises(AmbiguousSymbolError):
        repo.upsert_by_symbol_and_session_date([record])
