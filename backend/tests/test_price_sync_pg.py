"""T11-2 trên PostgreSQL: POST /admin/price-sync và GET /admin/price-sync-runs qua API thật.

Nhà cung cấp là phản hồi mô phỏng (transport giả, không gọi mạng). Khóa TWELVE_DATA_API_KEY là giá trị giả đặt
trong biến môi trường của test. Mỗi phản hồi được đối chiếu với docs/hop-dong/openapi.yaml bằng
assert_matches_contract. Trạng thái giá được đọc trực tiếp từ bảng price_history.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.admin import price_sync_clock, price_sync_session_factory, provider_hooks
from app.core.config import get_settings
from app.db.models import Asset, PriceHistory, PriceSyncRun
from app.market_data.twelvedata import HttpResponse
from app.services.assets import load_seed_file, upsert_assets
from app.services.price_sync import STALE_ERROR, ProviderHooks
from tests.conftest import PASSWORD_A, START, FakeClock
from tests.contract import assert_matches_contract, operation
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

FIXTURES = Path(__file__).parent / "fixtures" / "twelvedata"
CATALOG = Path(__file__).parent / "data" / "asset_catalog_t08.json"
TEST_API_KEY = "test-key-only-not-a-real-credential"
ADMIN_EMAIL = "quan.admin.sync@example.com"
USER_EMAIL = "minh.user.sync@example.com"
POST_PATH = "/api/v1/admin/price-sync"
RUNS_PATH = "/api/v1/admin/price-sync-runs"
ADMIN_POST = "adminStartPriceSync"
ADMIN_GET = "adminListPriceSyncRuns"
ONE_WINDOW = {"symbols": ["AAPL"], "start": "2026-10-13", "end": "2026-10-19"}


# ----------------------------------------------------------------- nhà cung cấp mô phỏng
def _payload(symbol: str, rows: list[tuple[str, str]]) -> bytes:
    body = {
        "meta": {
            "symbol": symbol,
            "interval": "1day",
            "exchange_timezone": "America/New_York",
            "exchange": "NASDAQ",
        },
        "values": [{"datetime": day, "close": close} for day, close in rows],
    }
    return json.dumps(body).encode("utf-8")


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


COMPLETE_AAPL = _fixture("complete_aapl.json")
TOO_MANY_DECIMALS_AAPL = _fixture("too_many_decimals_aapl.json")
PROVIDER_ERROR = _fixture("provider_error.json")
EMPTY = b'{"meta": {}, "values": []}'


class SimulatedTwelveData:
    """Transport giả theo mã. Trả phản hồi đã cấu hình và ghi lại mọi truy vấn để test kiểm tra khoảng ngày."""

    def __init__(self, responses: dict[str, bytes]) -> None:
        self.responses = responses
        self.queries: list[dict[str, str]] = []

    def __call__(self, url: str, *, headers: Any, timeout: float) -> HttpResponse:
        query = {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}
        self.queries.append(query)
        return HttpResponse(200, self.responses.get(query["symbol"], EMPTY), {})

    def symbols_called(self) -> set[str]:
        return {query["symbol"] for query in self.queries}


# ----------------------------------------------------------------- dựng môi trường
@pytest.fixture
def sync_env(
    make_app: Callable[..., FastAPI],
    db_session: Session,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Any]:
    upsert_assets(db_session, load_seed_file(CATALOG))
    db_session.commit()
    # Phiên dài hơn các bước đồng hồ trong test (có test tiến 5 giờ), để không bị hết hạn giả.
    app = make_app(twelve_data_api_key=TEST_API_KEY, session_idle_minutes=1000)
    # Tác vụ nền mở session riêng: trỏ vào cùng engine (cùng schema của test) thay vì URL mặc định.
    background_factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    app.dependency_overrides[price_sync_session_factory] = lambda: background_factory
    app.dependency_overrides[price_sync_clock] = lambda: clock
    client = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
    csrf = register_and_login(client, ADMIN_EMAIL, PASSWORD_A)
    db_session.execute(text("UPDATE users SET role = 'admin' WHERE email = :email"), {"email": ADMIN_EMAIL})
    db_session.commit()
    return {"app": app, "client": client, "csrf": csrf, "db": db_session, "clock": clock, "settings": app.dependency_overrides[get_settings]()}


def without_key(env: dict[str, Any]) -> None:
    """Đặt cấu hình không có khóa Twelve Data cho các yêu cầu sau đó trong cùng test."""
    settings = env["settings"].model_copy(update={"twelve_data_api_key": SecretStr("")})
    env["app"].dependency_overrides[get_settings] = lambda: settings


def use_provider(env: dict[str, Any], responses: dict[str, bytes]) -> SimulatedTwelveData:
    simulated = SimulatedTwelveData(responses)
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=simulated, sleeper=lambda _seconds: None
    )
    return simulated


def post_sync(env: dict[str, Any], body: dict[str, Any] | None = None) -> Any:
    # Mỗi lần POST tiến đồng hồ 1 phút, để started_at của các lượt khác nhau và thứ tự "mới nhất trước" xác định.
    env["clock"].advance(minutes=1)
    return env["client"].post(POST_PATH, json=body if body is not None else {}, headers=csrf_headers(env["csrf"]))


def get_runs(env: dict[str, Any], limit: int | None = None) -> Any:
    params = {} if limit is None else {"limit": limit}
    return env["client"].get(RUNS_PATH, params=params)


def run_rows(db: Session) -> list[PriceSyncRun]:
    return list(db.scalars(select(PriceSyncRun).order_by(PriceSyncRun.started_at, PriceSyncRun.id)).all())


def stored_closes(db: Session, symbol: str) -> dict[str, Decimal]:
    rows = db.execute(
        select(PriceHistory.session_date, PriceHistory.close)
        .join(Asset, Asset.id == PriceHistory.asset_id)
        .where(Asset.symbol == symbol)
    ).all()
    return {row.session_date.isoformat(): row.close for row in rows}


def details_of(response: Any) -> list[tuple[str, str]]:
    return [(item["field"], item["code"]) for item in response.json()["error"]["details"]]


# ----------------------------------------------------------------- phân quyền và thứ tự lỗi
def test_authentication_then_csrf_then_admin_order(sync_env: dict[str, Any], new_client: Any) -> None:
    """Thứ tự khớp openapi: chưa đăng nhập 401; có phiên nhưng thiếu CSRF 403 csrf_failed; không phải admin 403."""
    # Không có cookie phiên: 401, dù có CSRF hợp lệ của admin.
    anonymous = new_client()
    unauth = anonymous.post(POST_PATH, json={}, headers=csrf_headers(sync_env["csrf"]))
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "unauthenticated"
    assert_matches_contract(ADMIN_POST, 401, unauth)
    assert_matches_contract(ADMIN_GET, 401, anonymous.get(RUNS_PATH))

    # Người dùng thường đã đăng nhập.
    user = new_client()
    user_csrf = register_and_login(user, USER_EMAIL, PASSWORD_A)

    missing_csrf = user.post(POST_PATH, json={})
    assert missing_csrf.status_code == 403
    assert missing_csrf.json()["error"]["code"] == "csrf_failed"

    not_admin = user.post(POST_PATH, json={}, headers=csrf_headers(user_csrf))
    assert not_admin.status_code == 403
    assert not_admin.json()["error"]["code"] == "forbidden"
    assert_matches_contract(ADMIN_POST, 403, not_admin)

    listed = user.get(RUNS_PATH)
    assert listed.status_code == 403
    assert listed.json()["error"]["code"] == "forbidden"
    assert_matches_contract(ADMIN_GET, 403, listed)


# ----------------------------------------------------------------- 422: tham số
@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"start": "2026-10-13"}, [("end", "required")]),
        ({"end": "2026-10-19"}, [("start", "required")]),
        ({"start": "2014-12-31", "end": "2026-10-19"}, [("start", "out_of_range")]),
        ({"start": "2026-10-13", "end": "2026-11-30"}, [("end", "in_future")]),
        ({"start": "2026-10-19", "end": "2026-10-13"}, [("start", "out_of_range")]),
        ({"start": "2026-10-17", "end": "2026-10-19"}, [("start", "not_xnys_session")]),
        ({"start": "2026-1-5", "end": "2026-10-19"}, [("start", "invalid_format")]),
        ({"symbols": ["AAPL", "aapl"]}, [("symbols", "duplicate")]),
        ({"symbols": ["NOPE"]}, [("symbols", "unknown_symbol")]),
        ({"symbols": ["AAPL"] * 51}, [("symbols", "out_of_range")]),
    ],
)
def test_invalid_parameters_return_422_with_field_details(
    sync_env: dict[str, Any], body: dict[str, Any], expected: list[tuple[str, str]]
) -> None:
    simulated = use_provider(sync_env, {})
    response = post_sync(sync_env, body)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"
    assert details_of(response) == expected
    assert_matches_contract(ADMIN_POST, 422, response)
    assert simulated.queries == []
    assert run_rows(sync_env["db"]) == []


def test_limit_out_of_range_is_422(sync_env: dict[str, Any]) -> None:
    for bad in (0, 101):
        response = get_runs(sync_env, limit=bad)
        assert response.status_code == 422
        assert details_of(response) == [("limit", "out_of_range")]
        assert_matches_contract(ADMIN_GET, 422, response)


# ----------------------------------------------------------------- 503 và 409
def test_missing_provider_key_is_503_and_creates_no_run(
    sync_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    without_key(sync_env)
    simulated = use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    response = post_sync(sync_env, ONE_WINDOW)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "price_provider_not_configured"
    assert_matches_contract(ADMIN_POST, 503, response)
    assert run_rows(sync_env["db"]) == []
    assert simulated.queries == []


def test_running_run_gives_409_and_creates_no_new_run(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    db.add(
        PriceSyncRun(
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=START - timedelta(minutes=5),
            finished_at=None,
            requested_start=None,
            requested_end=None,
            symbols_requested=1,
            missing=[],
        )
    )
    db.commit()
    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    response = post_sync(sync_env, ONE_WINDOW)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "sync_already_running"
    assert_matches_contract(ADMIN_POST, 409, response)
    assert len(run_rows(db)) == 1


def test_conflict_is_checked_before_missing_key(sync_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Thứ tự khớp openapi: đang chạy (409) trước cấu hình nhà cung cấp (503)."""
    db = sync_env["db"]
    db.add(
        PriceSyncRun(
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=START - timedelta(minutes=1),
            finished_at=None,
            symbols_requested=1,
            missing=[],
        )
    )
    db.commit()
    without_key(sync_env)
    assert post_sync(sync_env, ONE_WINDOW).status_code == 409


def test_stuck_run_older_than_30_minutes_is_failed_then_new_run_accepted(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    db.add(
        PriceSyncRun(
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=START - timedelta(minutes=31),
            finished_at=None,
            requested_start=date(2026, 10, 13),
            requested_end=date(2026, 10, 13),
            symbols_requested=1,
            missing=[],
        )
    )
    db.commit()
    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    response = post_sync(sync_env, ONE_WINDOW)
    assert response.status_code == 202, response.text

    listing = get_runs(sync_env)
    assert_matches_contract(ADMIN_GET, 200, listing)
    items = listing.json()["items"]
    stuck = next(item for item in items if item["status"] == "failed" and item["last_error"] == STALE_ERROR)
    # Thời điểm chuyển là thời điểm của yêu cầu mới (đồng hồ test đã tiến 1 phút trước POST).
    assert stuck["finished_at"] == "2026-11-16T09:01:00Z"
    assert stuck["requested_start"] == "2026-10-13"
    assert stuck["requested_end"] == "2026-10-13"
    assert items[0]["status"] == "success"  # lượt mới đã chạy xong sau khi lượt treo bị đánh dấu


# ----------------------------------------------------------------- đường thành công và độ chính xác
def test_eight_digit_prices_are_stored_exactly_and_repeat_is_idempotent(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})

    accepted = post_sync(sync_env, ONE_WINDOW)
    assert accepted.status_code == 202, accepted.text
    assert_matches_contract(ADMIN_POST, 202, accepted)
    assert accepted.json()["status"] == "running"
    assert accepted.json()["finished_at"] is None
    assert accepted.json()["requested_start"] == "2026-10-13"
    assert accepted.json()["requested_end"] == "2026-10-19"

    listing = get_runs(sync_env).json()["items"]
    assert listing[0]["status"] == "success"
    assert listing[0]["records_upserted"] == 5
    assert listing[0]["records_rejected"] == 0
    assert listing[0]["missing"] == []
    assert listing[0]["last_error"] is None
    assert listing[0]["trigger"] == "manual_api"
    assert listing[0]["source"] == "twelvedata"
    assert len(stored_closes(db, "AAPL")) == 5
    assert stored_closes(db, "AAPL")["2026-10-13"] == Decimal("100.12345678")

    again = post_sync(sync_env, ONE_WINDOW)
    assert again.status_code == 202
    latest = get_runs(sync_env).json()["items"][0]
    assert latest["status"] == "success"
    assert latest["records_upserted"] == 0
    assert len(stored_closes(db, "AAPL")) == 5
    assert_matches_contract(ADMIN_GET, 200, get_runs(sync_env))


def test_nine_digit_price_is_partial_keeps_old_value_then_one_key_updates(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    post_sync(sync_env, ONE_WINDOW)
    old_price = stored_closes(db, "AAPL")["2026-10-14"]
    assert old_price == Decimal("101.20")

    use_provider(sync_env, {"AAPL": TOO_MANY_DECIMALS_AAPL})
    partial = post_sync(sync_env, ONE_WINDOW)
    assert partial.status_code == 202
    run = get_runs(sync_env).json()["items"][0]
    assert run["status"] == "partial"
    assert run["missing"] == [{"symbol": "AAPL", "date": "2026-10-14"}]
    assert run["records_rejected"] == 1
    assert run["records_upserted"] == 0
    assert "AAPL 2026-10-14" in run["last_error"]
    assert "8 chữ số" in run["last_error"]
    assert stored_closes(db, "AAPL")["2026-10-14"] == old_price  # khóa lỗi giữ giá cũ
    assert_matches_contract(ADMIN_GET, 200, get_runs(sync_env))

    corrected = json.loads(COMPLETE_AAPL)
    corrected["values"][1]["close"] = "102.12345678"
    use_provider(sync_env, {"AAPL": json.dumps(corrected).encode()})
    fixed = post_sync(sync_env, ONE_WINDOW)
    assert fixed.status_code == 202
    run = get_runs(sync_env).json()["items"][0]
    assert run["status"] == "success"
    assert run["records_upserted"] == 1  # chỉ một khóa được cập nhật
    assert run["missing"] == []
    assert len(stored_closes(db, "AAPL")) == 5
    assert stored_closes(db, "AAPL")["2026-10-14"] == Decimal("102.12345678")


def test_all_prices_invalid_is_failed_and_writes_nothing(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    rows = [
        ("2026-10-13", "100.123456789"),
        ("2026-10-14", "0"),
        ("2026-10-15", "-3"),
        ("2026-10-16", "abc"),
        ("2026-10-19", "1.123456789"),
    ]
    use_provider(sync_env, {"AAPL": _payload("AAPL", rows)})
    assert post_sync(sync_env, ONE_WINDOW).status_code == 202
    run = get_runs(sync_env).json()["items"][0]
    assert run["status"] == "failed"
    assert run["records_upserted"] == 0
    assert len(run["missing"]) == 5
    assert run["last_error"]
    assert stored_closes(db, "AAPL") == {}
    assert_matches_contract(ADMIN_GET, 200, get_runs(sync_env))


def test_provider_error_is_failed_then_retry_succeeds(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    use_provider(sync_env, {"AAPL": PROVIDER_ERROR})
    post_sync(sync_env, ONE_WINDOW)
    failed = get_runs(sync_env).json()["items"][0]
    assert failed["status"] == "failed"
    assert failed["records_upserted"] == 0
    assert "AAPL" in failed["last_error"]
    assert stored_closes(db, "AAPL") == {}

    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    post_sync(sync_env, ONE_WINDOW)
    retried = get_runs(sync_env).json()["items"][0]
    assert retried["status"] == "success"
    assert retried["records_upserted"] == 5


# ----------------------------------------------------------------- khoảng mặc định theo từng mã
def test_default_window_is_per_symbol_and_ends_at_expected_session(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    aapl = db.scalar(select(Asset).where(Asset.symbol == "AAPL"))
    db.add(
        PriceHistory(
            asset_id=aapl.id,
            session_date=datetime(2026, 10, 14, tzinfo=UTC).date(),
            close=Decimal("101.20"),
            source="csv",
            is_simulated=False,
        )
    )
    db.commit()
    simulated = use_provider(sync_env, {"AAPL": COMPLETE_AAPL})

    accepted = post_sync(sync_env, {})
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["requested_start"] is None
    assert accepted.json()["requested_end"] is None
    # Danh mục T08 có sáu mã đang hoạt động: AAA, AAPL, BBB, DEMO, GLD, SPY.
    assert accepted.json()["symbols_requested"] == 6

    expected = sync_env["client"].get("/api/v1/prices/status").json()["expected_session_date"]
    assert expected == "2026-11-13"
    starts = {query["symbol"]: query["start_date"] for query in simulated.queries}
    ends = {query["end_date"] for query in simulated.queries}
    assert starts["AAPL"] == "2026-10-15"  # sau phiên 14/10 có giá
    assert starts["SPY"] == "2025-11-13"  # chưa có giá: từ một năm trước end
    assert ends == {expected}

    run = get_runs(sync_env).json()["items"][0]
    assert run["requested_start"] is None
    assert run["requested_end"] is None
    assert_matches_contract(ADMIN_GET, 200, get_runs(sync_env))


# ----------------------------------------------------------------- lịch sử
def test_history_is_newest_first_with_limit(sync_env: dict[str, Any]) -> None:
    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    post_sync(sync_env, ONE_WINDOW)
    use_provider(sync_env, {"AAPL": PROVIDER_ERROR})
    post_sync(sync_env, ONE_WINDOW)

    everything = get_runs(sync_env).json()["items"]
    assert [item["status"] for item in everything] == ["failed", "success"]
    newest_only = get_runs(sync_env, limit=1).json()["items"]
    assert len(newest_only) == 1
    assert newest_only[0] == everything[0]


def test_stored_run_rows_match_contract_constraints(sync_env: dict[str, Any]) -> None:
    db = sync_env["db"]
    use_provider(sync_env, {"AAPL": COMPLETE_AAPL})
    post_sync(sync_env, ONE_WINDOW)
    row = run_rows(db)[0]
    assert row.requested_start.isoformat() == "2026-10-13"
    assert row.requested_end.isoformat() == "2026-10-19"
    assert row.finished_at is not None
    assert row.last_error is None



# ----------------------------------------------------------------- đối chiếu ví dụ OpenAPI
def _named_examples(op_id: str, status: str) -> dict[str, Any]:
    _, _, op = operation(op_id)
    return op["responses"][status]["content"]["application/json"]["examples"]


def _single_example(op_id: str, status: str) -> Any:
    _, _, op = operation(op_id)
    return op["responses"][status]["content"]["application/json"]["example"]


def _request_examples(op_id: str) -> dict[str, Any]:
    _, _, op = operation(op_id)
    return op["requestBody"]["content"]["application/json"]["examples"]


def test_contract_examples_of_get_history_are_shaped_like_runs(sync_env: dict[str, Any]) -> None:
    """Ví dụ GET 200 có cùng bộ trường với PriceSyncRunOut; lượt treo trong ví dụ có đúng thông điệp của máy chủ."""
    examples = _named_examples(ADMIN_GET, "200")
    history = examples["running_and_history"]["value"]["items"]
    stuck = examples["stuck_marked_failed"]["value"]["items"][0]
    assert len(history) == 3
    for item in history:
        assert set(item) == {
            "id", "trigger", "source", "status", "started_at", "finished_at", "requested_start",
            "requested_end", "symbols_requested", "records_upserted", "records_rejected", "missing", "last_error",
        }
    assert stuck["status"] == "failed"
    assert stuck["last_error"] == STALE_ERROR


def test_contract_examples_of_post_request_and_202_are_reconciled(sync_env: dict[str, Any]) -> None:
    """Request with_window và defaults; đáp ứng 202 khớp ví dụ đơn lẻ ở mọi trường không phụ thuộc thời gian."""
    example_202 = _single_example(ADMIN_POST, "202")

    with_window = _request_examples(ADMIN_POST)["with_window"]["value"]
    use_provider(sync_env, {})
    accepted = post_sync(sync_env, with_window)
    assert accepted.status_code == 202, accepted.text
    assert_matches_contract(ADMIN_POST, 202, accepted)
    body = accepted.json()
    assert set(body) == set(example_202)
    for field in (
        "trigger", "source", "status", "finished_at", "requested_start", "requested_end",
        "symbols_requested", "records_upserted", "records_rejected", "missing", "last_error",
    ):
        assert body[field] == example_202[field], field

    defaults = _request_examples(ADMIN_POST)["defaults"]["value"]
    assert defaults == {}
    use_provider(sync_env, {})
    default_run = post_sync(sync_env, defaults)
    assert default_run.status_code == 202
    assert default_run.json()["requested_start"] is None
    assert default_run.json()["requested_end"] is None


def test_contract_error_examples_of_post_match_codes_and_messages(
    sync_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    conflict_example = _single_example(ADMIN_POST, "409")["error"]
    not_configured_example = _single_example(ADMIN_POST, "503")["error"]

    db = sync_env["db"]
    db.add(
        PriceSyncRun(
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=START,
            finished_at=None,
            symbols_requested=1,
            missing=[],
        )
    )
    db.commit()
    conflict = post_sync(sync_env, ONE_WINDOW)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == conflict_example["code"]
    assert conflict.json()["error"]["message"] == conflict_example["message"]
    assert_matches_contract(ADMIN_POST, 409, conflict)

    db.execute(text("UPDATE price_sync_runs SET status = 'failed', finished_at = started_at"))
    db.commit()
    without_key(sync_env)
    not_configured = post_sync(sync_env, ONE_WINDOW)
    assert not_configured.status_code == 503
    assert not_configured.json()["error"]["code"] == not_configured_example["code"]
    assert not_configured.json()["error"]["message"] == not_configured_example["message"]
    assert_matches_contract(ADMIN_POST, 503, not_configured)
