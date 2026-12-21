"""Cảnh báo giá trên PostgreSQL (v3 Task 23): đánh giá, đồng thời, API, nguồn và migration 0016.

Quote kiểm soát bằng tay: BTCUSDT (Binance Spot), XAUUSD (Binance Futures, đang stale), EURUSD (mô phỏng),
ETHUSDT (chưa có quote). Feed ở chế độ live hoặc simulated tùy ca.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import event, func, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import ApiError
from app.db.models import Instrument, LiveQuote, Notification, PriceAlert, User
from app.feed.store import set_feed_status
from app.market_data.instruments import sync_catalog
from app.services.price_alerts import MAX_ACTIVE_PER_USER, create_alert, evaluate_price
from tests.conftest import PASSWORD_A, PASSWORD_B, START, FakeClock, _alembic_config
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "alert.a@example.com"
EMAIL_B = "alert.b@example.com"


# --- nạp liệu -----------------------------------------------------------------------------------


def _ids(db: Session) -> dict[str, int]:
    sync_catalog(db)
    db.commit()
    return dict(db.execute(select(Instrument.symbol, Instrument.id)).all())  # type: ignore[arg-type]


def _user_id(db: Session, email: str) -> uuid.UUID:
    found = db.scalar(select(User.id).where(func.lower(User.email) == email.lower()))
    assert found is not None
    return found


def _make_user(db: Session, email: str) -> uuid.UUID:
    user_id = uuid.uuid4()
    db.add(User(id=user_id, email=email, password_hash="khong-dung", display_name="Test"))
    db.commit()
    return user_id


def _feed(db: Session, mode: str) -> None:
    state = "simulated" if mode == "simulated" else "live"
    set_feed_status(db, mode, state, {}, now=START)
    db.commit()


def _quote(db: Session, instrument_id: int, price: str, state: str) -> None:
    db.merge(LiveQuote(instrument_id=instrument_id, price=Decimal(price), ts=START, state=state))
    db.commit()


def _alert(
    db: Session,
    *,
    user_id: uuid.UUID,
    instrument_id: int,
    source: str,
    target: str,
    direction: str,
    status: str = "active",
) -> PriceAlert:
    row = PriceAlert(
        user_id=user_id,
        instrument_id=instrument_id,
        source=source,
        target_price=Decimal(target),
        direction=direction,
        status=status,
        email_attempts=0,
    )
    db.add(row)
    db.commit()
    return row


@pytest.fixture
def market(db_session: Session) -> dict[str, int]:
    """Danh mục đầy đủ; live; BTC live 47000, XAUUSD stale, EURUSD mô phỏng 1.08, ETH không có quote."""
    ids = _ids(db_session)
    _feed(db_session, "live")
    _quote(db_session, ids["BTCUSDT"], "47000", "live")
    _quote(db_session, ids["XAUUSD"], "3730", "stale")
    _quote(db_session, ids["EURUSD"], "1.08", "simulated")
    return ids


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], market: dict[str, int]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_A, PASSWORD_A)


@pytest.fixture
def client_b(new_client: Callable[..., TestClient], market: dict[str, int]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_B, PASSWORD_B)


def _create(client: TestClient, token: str, instrument_id: int, target: str) -> Any:
    return client.post(
        "/api/v1/price-alerts",
        json={"instrument_id": instrument_id, "target_price": target},
        headers=csrf_headers(token),
    )


# --- đánh giá: một lần, một thông báo, nguồn ----------------------------------------------------


def test_crossing_triggers_once_and_writes_one_notification_with_pending_email(
    db_session: Session, market: dict[str, int]
) -> None:
    user_id = _make_user(db_session, "eval.one@example.com")
    alert = _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
                   target="105", direction="cross_up")

    first = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                           prev=Decimal("100"), price=Decimal("110"), now=START)
    db_session.commit()

    assert first == [alert.id]
    db_session.refresh(alert)
    assert alert.status == "triggered"
    assert alert.triggered_price == Decimal("110")
    assert alert.triggered_at == START
    assert alert.email_status == "pending"
    notes = db_session.scalars(select(Notification).where(Notification.user_id == user_id)).all()
    assert len(notes) == 1
    assert notes[0].kind == "alert"
    assert notes[0].link == "#/bieu-do?s=BTCUSDT"
    assert "BTCUSDT" in notes[0].title and "105" in notes[0].title

    again = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                           prev=Decimal("110"), price=Decimal("112"), now=START)
    db_session.commit()

    assert again == []
    assert db_session.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user_id)) == 1


def test_a_price_that_jumps_over_the_target_triggers(db_session: Session, market: dict[str, int]) -> None:
    user_id = _make_user(db_session, "eval.gap@example.com")
    alert = _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
                   target="100", direction="cross_down")

    fired = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                           prev=Decimal("120"), price=Decimal("80"), now=START)
    db_session.commit()

    assert fired == [alert.id]


def test_two_sessions_crossing_at_the_same_time_write_one_notification(pg_schema: Any, market: dict[str, int]) -> None:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    setup = factory()
    user_id = _make_user(setup, "race.eval@example.com")
    alert = _alert(setup, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
                   target="105", direction="cross_up")
    alert_id = alert.id
    setup.close()

    barrier = threading.Barrier(2)
    results: list[list[int]] = []
    errors: list[BaseException] = []

    def worker() -> None:
        db = factory()
        try:
            barrier.wait(timeout=10)
            results.append(evaluate_price(db, instrument_id=market["BTCUSDT"], source="binance_spot",
                                          prev=Decimal("100"), price=Decimal("110"), now=START))
            db.commit()
        except BaseException as exc:  # noqa: BLE001 - đưa lỗi của luồng về luồng kiểm tra
            errors.append(exc)
        finally:
            db.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)

    assert errors == []
    assert sorted(len(ids) for ids in results) == [0, 1]
    check = factory()
    try:
        assert check.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user_id)) == 1
        row = check.get(PriceAlert, alert_id)
        assert row is not None and row.status == "triggered" and row.email_status == "pending"
    finally:
        check.close()


@pytest.mark.parametrize(("edited_target", "should_fire"), [("50000", False), ("103", True)])
def test_target_committed_by_another_session_after_the_read_is_decided_on_the_new_target(
    pg_schema: Any, market: dict[str, int], edited_target: str, should_fire: bool
) -> None:
    """Thứ tự cố định: phiên sửa commit đúng sau lần đọc ứng viên và trước khi cập nhật kích hoạt. Không dùng sleep."""
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    setup = factory()
    user_id = _make_user(setup, f"edit.{edited_target}@example.com")
    alert_id = _alert(setup, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
                      target="105", direction="cross_up").id
    setup.close()

    edited = {"done": False}

    def commit_edit_after_first_read(conn: Any, cursor: Any, statement: str, *_args: Any) -> None:
        if edited["done"] or "price_alerts" not in statement or not statement.lstrip().upper().startswith("SELECT"):
            return
        edited["done"] = True  # đặt trước để lượt SELECT của chính phiên sửa không gọi lại hook
        other = factory()
        try:
            row = other.get(PriceAlert, alert_id)
            assert row is not None
            row.target_price = Decimal(edited_target)
            row.direction = "cross_up"
            other.commit()
        finally:
            other.close()

    event.listen(engine, "after_cursor_execute", commit_edit_after_first_read)
    evaluator = factory()
    try:
        fired = evaluate_price(evaluator, instrument_id=market["BTCUSDT"], source="binance_spot",
                               prev=Decimal("100"), price=Decimal("110"), now=START)
        evaluator.commit()
    finally:
        event.remove(engine, "after_cursor_execute", commit_edit_after_first_read)
        evaluator.close()

    assert edited["done"] is True  # bằng chứng: lượt sửa đã commit giữa lượt đọc và lượt cập nhật
    check = factory()
    try:
        row = check.get(PriceAlert, alert_id)
        assert row is not None
        notes = check.scalars(select(Notification).where(Notification.user_id == user_id)).all()
        if should_fire:
            assert fired == [alert_id]
            assert row.status == "triggered"
            assert row.target_price == Decimal(edited_target)
            assert row.triggered_price == Decimal("110")
            assert row.email_status == "pending"
            assert len(notes) == 1
            assert f"chạm {edited_target}" in notes[0].title
        else:
            assert fired == []
            assert row.status == "active"
            assert row.target_price == Decimal(edited_target)
            assert row.triggered_at is None
            assert row.triggered_price is None
            assert row.email_status is None
            assert notes == []
    finally:
        check.close()


def test_binance_and_simulated_alerts_on_one_instrument_fire_only_from_their_own_source(
    db_session: Session, market: dict[str, int]
) -> None:
    user_id = _make_user(db_session, "eval.source@example.com")
    binance = _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
                     target="105", direction="cross_up")
    simulated = _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="simulated",
                       target="105", direction="cross_up")

    fired_sim = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="simulated",
                               prev=Decimal("100"), price=Decimal("110"), now=START)
    db_session.commit()
    db_session.refresh(binance)
    assert fired_sim == [simulated.id]
    assert binance.status == "active"

    fired_futures = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_futures",
                                   prev=Decimal("100"), price=Decimal("110"), now=START)
    db_session.commit()
    assert fired_futures == []

    fired_spot = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                                prev=Decimal("100"), price=Decimal("110"), now=START)
    db_session.commit()
    assert fired_spot == [binance.id]


def test_cancelled_alert_never_triggers(db_session: Session, market: dict[str, int]) -> None:
    user_id = _make_user(db_session, "eval.cancel@example.com")
    _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
           target="105", direction="cross_up", status="cancelled")

    fired = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                           prev=Decimal("100"), price=Decimal("110"), now=START)

    assert fired == []


def test_concurrent_creates_never_exceed_the_active_limit(pg_schema: Any, market: dict[str, int]) -> None:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    setup = factory()
    user_id = _make_user(setup, "race.limit@example.com")
    for index in range(MAX_ACTIVE_PER_USER - 1):
        _alert(setup, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
               target=str(50_000 + index), direction="cross_up")
    setup.close()

    barrier = threading.Barrier(5)
    created: list[int] = []
    refused: list[str] = []
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        db = factory()
        try:
            barrier.wait(timeout=10)
            row = create_alert(db, user_id=user_id, instrument_id=market["BTCUSDT"],
                               target_price=Decimal(60_000 + index), now=START, stale_seconds=15)
            created.append(row.id)
        except ApiError as exc:
            refused.append(exc.code)
        except BaseException as exc:  # noqa: BLE001 - đưa lỗi của luồng về luồng kiểm tra
            errors.append(exc)
        finally:
            db.close()

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    assert len(created) == 1
    assert refused == ["alert_limit"] * 4
    check = factory()
    try:
        active = check.scalar(
            select(func.count()).select_from(PriceAlert).where(PriceAlert.user_id == user_id, PriceAlert.status == "active")
        )
        assert active == MAX_ACTIVE_PER_USER
    finally:
        check.close()


# --- API: xác thực, CSRF, nguồn, giá -------------------------------------------------------------


def test_create_requires_login(new_client: Callable[..., TestClient], market: dict[str, int]) -> None:
    response = new_client().post("/api/v1/price-alerts", json={"instrument_id": market["BTCUSDT"], "target_price": "50000"})

    assert response.status_code == 401
    assert_matches_contract("createPriceAlert", 401, response)


def test_create_requires_csrf(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, _token = client_a

    response = client.post("/api/v1/price-alerts", json={"instrument_id": market["BTCUSDT"], "target_price": "50000"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
    assert_matches_contract("createPriceAlert", 403, response)


def test_zero_target_is_a_validation_error(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, token = client_a

    response = _create(client, token, market["BTCUSDT"], "0")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert_matches_contract("createPriceAlert", 422, response)


def test_target_equal_to_the_quote_is_422(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, token = client_a

    response = _create(client, token, market["BTCUSDT"], "47000")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "target_equals_price"


@pytest.mark.parametrize("symbol", ["ETHUSDT", "XAUUSD"])
def test_no_quote_or_stale_binance_quote_is_422_price_unavailable(
    client_a: tuple[TestClient, str], market: dict[str, int], symbol: str
) -> None:
    client, token = client_a

    response = _create(client, token, market[symbol], "50000")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "price_unavailable"


def test_create_takes_source_and_direction_from_the_quote_not_the_client(
    client_a: tuple[TestClient, str], market: dict[str, int]
) -> None:
    client, token = client_a

    response = client.post(
        "/api/v1/price-alerts",
        json={"instrument_id": market["BTCUSDT"], "target_price": "50000", "source": "simulated",
              "email": "khac@example.com"},
        headers=csrf_headers(token),
    )

    assert response.status_code == 201, response.text
    assert_matches_contract("createPriceAlert", 201, response)
    body = response.json()
    assert body["source"] == "binance_spot"
    assert body["direction"] == "cross_up"  # 50000 đứng trên giá quote 47000
    assert body["target_price"] == "50000"
    assert body["status"] == "active"
    assert body["email_status"] is None


def test_simulated_instrument_in_live_mode_uses_its_simulated_quote(
    client_a: tuple[TestClient, str], market: dict[str, int]
) -> None:
    client, token = client_a

    response = _create(client, token, market["EURUSD"], "1.10")

    assert response.status_code == 201, response.text
    assert response.json()["source"] == "simulated"
    assert response.json()["direction"] == "cross_up"


def test_binance_instrument_in_simulated_mode_uses_the_simulated_quote(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    _feed(db_session, "simulated")
    _quote(db_session, market["BTCUSDT"], "47000", "simulated")

    response = _create(client, token, market["BTCUSDT"], "50000")

    assert response.status_code == 201, response.text
    assert response.json()["source"] == "simulated"


def test_binance_quote_left_as_simulated_in_live_mode_is_not_used(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    _quote(db_session, market["BTCUSDT"], "47000", "simulated")

    response = _create(client, token, market["BTCUSDT"], "50000")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "price_unavailable"


def test_create_accepts_a_binance_quote_while_it_is_still_live(
    client_a: tuple[TestClient, str], market: dict[str, int], clock: FakeClock
) -> None:
    """Quote Binance còn live khi tuổi không vượt 2/3 feed_stale_seconds (10 giây với cấu hình mặc định 15)."""
    client, token = client_a
    clock.advance(seconds=10)

    response = _create(client, token, market["BTCUSDT"], "50000")

    assert response.status_code == 201, response.text
    assert response.json()["source"] == "binance_spot"
    assert response.json()["direction"] == "cross_up"


@pytest.mark.parametrize("age_seconds", [11, 15, 16])
def test_create_refuses_a_binance_quote_that_is_not_live_and_stores_nothing(
    client_a: tuple[TestClient, str], market: dict[str, int], clock: FakeClock, db_session: Session, age_seconds: int
) -> None:
    """11 và 15 giây là stale theo SSE, 16 giây là down. Cả ba đều không còn hiệu lực để đặt cảnh báo."""
    client, token = client_a
    clock.advance(seconds=age_seconds)
    quote = db_session.get(LiveQuote, market["BTCUSDT"])
    assert quote is not None and quote.state == "live"  # DB vẫn ghi live: chỉ tuổi quote làm nó không còn hiệu lực

    response = _create(client, token, market["BTCUSDT"], "50000")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "price_unavailable"
    assert db_session.scalar(select(func.count()).select_from(PriceAlert)) == 0


@pytest.mark.parametrize("age_seconds", [11, 15, 16])
def test_patch_refuses_a_binance_quote_that_is_not_live_and_keeps_the_record(
    client_a: tuple[TestClient, str], market: dict[str, int], clock: FakeClock, db_session: Session, age_seconds: int
) -> None:
    client, token = client_a
    created = _create(client, token, market["BTCUSDT"], "50000").json()
    clock.advance(seconds=age_seconds)

    response = client.patch(
        f"/api/v1/price-alerts/{created['id']}",
        json={"target_price": "40000"},
        headers=csrf_headers(token),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "price_unavailable"
    row = db_session.get(PriceAlert, created["id"])
    assert row is not None
    db_session.refresh(row)
    assert (row.target_price, row.direction, row.source, row.status) == (
        Decimal("50000"), "cross_up", "binance_spot", "active",
    )


def test_simulated_quote_is_not_refused_for_its_age(
    client_a: tuple[TestClient, str], market: dict[str, int], clock: FakeClock
) -> None:
    """Quote mô phỏng không có tuổi hết hạn kiểu SSE; ca này giữ nguyên hành vi đó."""
    client, token = client_a
    clock.advance(seconds=600)

    response = _create(client, token, market["EURUSD"], "1.10")

    assert response.status_code == 201, response.text
    assert response.json()["source"] == "simulated"


# --- API: danh sách, sửa, hủy, chủ sở hữu, giới hạn --------------------------------------------


def test_list_is_owner_only_and_filters_by_status(
    client_a: tuple[TestClient, str], client_b: tuple[TestClient, str], market: dict[str, int]
) -> None:
    client_a_obj, token_a = client_a
    client_b_obj, _token_b = client_b
    assert _create(client_a_obj, token_a, market["BTCUSDT"], "50000").status_code == 201

    own = client_a_obj.get("/api/v1/price-alerts")
    assert own.status_code == 200
    assert_matches_contract("listPriceAlerts", 200, own)
    assert len(own.json()["items"]) == 1
    assert client_b_obj.get("/api/v1/price-alerts").json()["items"] == []
    assert client_a_obj.get("/api/v1/price-alerts", params={"status": "triggered"}).json()["items"] == []
    bad = client_a_obj.get("/api/v1/price-alerts", params={"status": "bogus"})
    assert bad.status_code == 422


def test_list_requires_login(new_client: Callable[..., TestClient]) -> None:
    response = new_client().get("/api/v1/price-alerts")

    assert response.status_code == 401
    assert_matches_contract("listPriceAlerts", 401, response)


def test_patch_recomputes_direction_and_keeps_the_source(
    client_a: tuple[TestClient, str], market: dict[str, int]
) -> None:
    client, token = client_a
    created = _create(client, token, market["BTCUSDT"], "50000").json()

    response = client.patch(
        f"/api/v1/price-alerts/{created['id']}",
        json={"target_price": "40000"},
        headers=csrf_headers(token),
    )

    assert response.status_code == 200, response.text
    assert_matches_contract("updatePriceAlert", 200, response)
    assert response.json()["direction"] == "cross_down"
    assert response.json()["source"] == "binance_spot"
    assert response.json()["target_price"] == "40000"


def test_patch_while_the_feed_runs_another_source_is_422_and_keeps_the_record(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    created = _create(client, token, market["BTCUSDT"], "50000").json()
    _feed(db_session, "simulated")
    _quote(db_session, market["BTCUSDT"], "47000", "simulated")

    response = client.patch(
        f"/api/v1/price-alerts/{created['id']}",
        json={"target_price": "40000"},
        headers=csrf_headers(token),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "price_unavailable"
    row = db_session.get(PriceAlert, created["id"])
    db_session.refresh(row)
    assert row.target_price == Decimal("50000")
    assert row.source == "binance_spot"


def test_another_users_alert_is_404_for_patch_and_delete(
    client_a: tuple[TestClient, str], client_b: tuple[TestClient, str], market: dict[str, int]
) -> None:
    client_a_obj, token_a = client_a
    client_b_obj, token_b = client_b
    created = _create(client_a_obj, token_a, market["BTCUSDT"], "50000").json()

    patched = client_b_obj.patch(
        f"/api/v1/price-alerts/{created['id']}", json={"target_price": "40000"}, headers=csrf_headers(token_b)
    )
    deleted = client_b_obj.delete(f"/api/v1/price-alerts/{created['id']}", headers=csrf_headers(token_b))

    assert patched.status_code == 404
    assert deleted.status_code == 404
    assert_matches_contract("cancelPriceAlert", 404, deleted)


def test_unknown_alert_id_is_404(client_a: tuple[TestClient, str]) -> None:
    client, token = client_a

    response = client.delete("/api/v1/price-alerts/999999", headers=csrf_headers(token))

    assert response.status_code == 404


def test_cancelled_alert_does_not_trigger_after_the_crossing(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    created = _create(client, token, market["BTCUSDT"], "50000").json()

    response = client.delete(f"/api/v1/price-alerts/{created['id']}", headers=csrf_headers(token))
    assert response.status_code == 204
    assert_matches_contract("cancelPriceAlert", 204, response)

    fired = evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                           prev=Decimal("47100"), price=Decimal("50100"), now=START)
    assert fired == []


def test_patch_or_delete_of_a_triggered_alert_is_409(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    created = _create(client, token, market["BTCUSDT"], "50000").json()
    evaluate_price(db_session, instrument_id=market["BTCUSDT"], source="binance_spot",
                   prev=Decimal("47100"), price=Decimal("50100"), now=START)
    db_session.commit()

    patched = client.patch(f"/api/v1/price-alerts/{created['id']}", json={"target_price": "60000"},
                           headers=csrf_headers(token))
    deleted = client.delete(f"/api/v1/price-alerts/{created['id']}", headers=csrf_headers(token))

    assert patched.status_code == 409
    assert deleted.status_code == 409
    assert_matches_contract("cancelPriceAlert", 409, deleted)


def test_create_is_refused_at_the_active_limit_with_409(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    user_id = _user_id(db_session, EMAIL_A)
    for index in range(MAX_ACTIVE_PER_USER):
        _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
               target=str(50_000 + index), direction="cross_up")

    response = _create(client, token, market["BTCUSDT"], "70000")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "alert_limit"
    assert_matches_contract("createPriceAlert", 409, response)


def test_log_lists_only_the_owners_triggered_alerts_newest_first(
    client_a: tuple[TestClient, str], client_b: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client_a_obj, _token_a = client_a
    _client_b, _token_b = client_b
    user_a = _user_id(db_session, EMAIL_A)
    user_b = _user_id(db_session, EMAIL_B)
    older = _alert(db_session, user_id=user_a, instrument_id=market["BTCUSDT"], source="binance_spot",
                   target="50000", direction="cross_up")
    newer = _alert(db_session, user_id=user_a, instrument_id=market["BTCUSDT"], source="binance_spot",
                   target="51000", direction="cross_up")
    _alert(db_session, user_id=user_a, instrument_id=market["BTCUSDT"], source="binance_spot",
           target="52000", direction="cross_up")
    other = _alert(db_session, user_id=user_b, instrument_id=market["BTCUSDT"], source="binance_spot",
                   target="53000", direction="cross_up")
    for row, offset, price in ((older, 0, "50010"), (newer, 60, "51010"), (other, 120, "53010")):
        row.status = "triggered"
        row.triggered_at = START + timedelta(seconds=offset)
        row.triggered_price = Decimal(price)
        row.email_status = "sent"
    db_session.commit()

    response = client_a_obj.get("/api/v1/price-alerts/log")

    assert response.status_code == 200, response.text
    assert_matches_contract("getAlertLog", 200, response)
    items = response.json()["items"]
    assert [item["id"] for item in items] == [newer.id, older.id]
    assert all(item["source"] == "binance_spot" for item in items)
    assert all(item["email_status"] == "sent" for item in items)


def test_log_requires_login(new_client: Callable[..., TestClient]) -> None:
    response = new_client().get("/api/v1/price-alerts/log")

    assert response.status_code == 401
    assert_matches_contract("getAlertLog", 401, response)


# --- migration 0016 ------------------------------------------------------------------------------


def test_downgrade_to_0015_drops_only_price_alerts_and_upgrade_restores_it(
    pg_schema: Any, market: dict[str, int], db_session: Session
) -> None:
    engine, _schema = pg_schema
    user_id = _make_user(db_session, "migration@example.com")
    _alert(db_session, user_id=user_id, instrument_id=market["BTCUSDT"], source="binance_spot",
           target="50000", direction="cross_up")

    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0015_live_quotes")
        conn.commit()

    names = set(inspect(engine).get_table_names())
    assert "price_alerts" not in names
    assert {"instruments", "live_quotes", "feed_status", "candles"} <= names
    assert db_session.scalar(select(func.count()).select_from(LiveQuote)) == 3  # ba quote của fixture market
    assert db_session.scalar(select(func.count()).select_from(Instrument)) == 16
    # Nhả transaction đọc (ACCESS SHARE trên instruments) trước khi 0022 chạy ALTER TABLE đòi ACCESS EXCLUSIVE.
    db_session.rollback()

    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.commit()

    assert "price_alerts" in set(inspect(engine).get_table_names())
    assert db_session.scalar(select(func.count()).select_from(PriceAlert)) == 0
