"""Thử trước khi mua (v3) trên PostgreSQL: POST /api/v1/portfolios/{id}/what-if.

Kiểm: số liệu trước và sau khớp sổ, phí khớp với khi mua thật, không ghi gì vào giao dịch, nhật ký, danh mục hay
phiên; các mã 401, 403, 404, 409, 422. Các ca sau ngưỡng làm mới theo dõi SQL: không INSERT, UPDATE hay DELETE nào.
Đối chứng: route cũ vẫn làm mới phiên khi qua ngưỡng.

Dữ liệu mô phỏng (fixture). Không gọi nhà cung cấp thật.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.models import Asset, AuditLog, Portfolio, PriceHistory, Transaction, UserSession
from app.market_data.synthetic import seed_market_history
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START, FakeClock
from tests.contract import assert_matches_contract
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "lan.what-if@example.com"
EMAIL_B = "minh.what-if@example.com"
DEPOSIT_DAY = "2026-10-13"
DEPOSIT_VND = "100000000"
PRICE = "30000"


@pytest.fixture
def world(db_session: Session) -> Session:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    return db_session


def _msa(db: Session) -> Asset:
    return db.scalars(select(Asset).where(Asset.symbol == "MSA")).one()


def _latest_session(db: Session) -> date:
    return db.scalar(select(func.max(PriceHistory.session_date)))


def _portfolio(client: TestClient, token: str) -> str:
    created = client.post(
        "/api/v1/portfolios", json={"name": "Thử trước", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _post_tx(client: TestClient, token: str, pid: str, body: dict[str, Any]) -> Any:
    return client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))


def preview(client: TestClient, token: str, pid: str, **body: Any) -> Any:
    return client.post(f"/api/v1/portfolios/{pid}/what-if", json=body, headers=csrf_headers(token))


def _state(db: Session, pid: str) -> dict[str, Any]:
    """Mọi thứ mà một lượt ghi có thể đổi: dòng giao dịch, sequence của danh mục, nhật ký và phiên đăng nhập."""
    portfolio_id = uuid.UUID(pid)
    return {
        "transactions": sorted(db.scalars(select(Transaction.id).where(Transaction.portfolio_id == portfolio_id))),
        "last_sequence": db.scalar(select(Portfolio.last_sequence).where(Portfolio.id == portfolio_id)),
        "audit_rows": db.scalar(select(func.count()).select_from(AuditLog)),
        "sessions": sorted(
            tuple(row)
            for row in db.execute(
                select(UserSession.id, UserSession.last_seen_at, UserSession.revoked_at, UserSession.expires_at)
            ).all()
        ),
    }


def _detail(response: Any, index: int = 0) -> dict[str, Any]:
    return response.json()["error"]["details"][index]


@pytest.fixture
def owner(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str, str]:
    """Một người dùng, danh mục VND chỉ có tiền mặt."""
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    pid = _portfolio(client, token)
    deposit = _post_tx(
        client, token, pid, {"type": "deposit", "trade_date": DEPOSIT_DAY, "currency": "VND", "amount": DEPOSIT_VND}
    )
    assert deposit.status_code == 201, deposit.text
    return client, token, pid


@pytest.fixture
def holder(owner: tuple[TestClient, str, str], world: Session) -> tuple[TestClient, str, str]:
    """Như owner, và đã mua 100 MSA bằng đường ghi thật ở phiên mới nhất có giá."""
    client, token, pid = owner
    buy = _post_tx(
        client,
        token,
        pid,
        {
            "type": "buy",
            "trade_date": _latest_session(world).isoformat(),
            "asset_id": str(_msa(world).id),
            "quantity": "100",
            "price": PRICE,
        },
    )
    assert buy.status_code == 201, buy.text
    return owner


# ----------------------------------------------------------------- số liệu và không ghi gì
def test_buy_preview_changes_weights_and_writes_nothing(owner, db_session):
    client, token, pid = owner
    before_state = _state(db_session, pid)
    response = preview(client, token, pid, asset_id=str(_msa(db_session).id), side="buy", quantity="100")
    assert response.status_code == 200, response.text
    assert_matches_contract("previewWhatIf", 200, response)
    body = response.json()
    assert body["symbol"] == "MSA" and body["currency"] == "VND"
    assert body["before"]["nav"] is not None and body["after"]["nav"] is not None
    assert Decimal(body["after"]["cash"]) < Decimal(body["before"]["cash"])
    assert Decimal(body["before"]["asset_weight"]) == 0 < Decimal(body["after"]["asset_weight"])
    assert Decimal(body["before"]["volatility"]) == 0 < Decimal(body["after"]["volatility"])
    assert _state(db_session, pid) == before_state


def test_buy_preview_fee_matches_the_real_buy(holder, db_session):
    client, token, pid = holder
    msa = _msa(db_session)
    trade_day = _latest_session(db_session)
    preview_response = preview(client, token, pid, asset_id=str(msa.id), side="buy", quantity="10", price=PRICE)
    assert preview_response.status_code == 200, preview_response.text
    body = preview_response.json()
    assert body["as_of"] == trade_day.isoformat() and body["trade_date"] == trade_day.isoformat()
    real = _post_tx(
        client,
        token,
        pid,
        {"type": "buy", "trade_date": trade_day.isoformat(), "asset_id": str(msa.id), "quantity": "10", "price": PRICE},
    )
    assert real.status_code == 201, real.text
    assert real.json()["fee"] == body["estimated_fee"]
    assert real.json()["tax"] == body["estimated_tax"]


def test_sell_preview_on_a_holding_lowers_asset_weight(holder, db_session):
    client, token, pid = holder
    before_state = _state(db_session, pid)
    response = preview(client, token, pid, asset_id=str(_msa(db_session).id), side="sell", quantity="40", price=PRICE)
    assert response.status_code == 200, response.text
    assert_matches_contract("previewWhatIf", 200, response)
    body = response.json()
    assert Decimal(body["before"]["volatility"]) > 0
    assert Decimal(body["after"]["asset_weight"]) < Decimal(body["before"]["asset_weight"])
    assert Decimal(body["after"]["cash"]) > Decimal(body["before"]["cash"])
    assert _state(db_session, pid) == before_state


# ----------------------------------------------------------------- lỗi và quyền truy cập
def test_buy_more_than_cash_is_409(owner, db_session):
    client, token, pid = owner
    before_state = _state(db_session, pid)
    response = preview(client, token, pid, asset_id=str(_msa(db_session).id), side="buy", quantity="1000000")
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "insufficient_cash"
    assert _detail(response)["field"] == "quantity"
    assert _state(db_session, pid) == before_state


def test_sell_more_than_held_is_409(holder, db_session):
    client, token, pid = holder
    before_state = _state(db_session, pid)
    response = preview(client, token, pid, asset_id=str(_msa(db_session).id), side="sell", quantity="150", price=PRICE)
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "insufficient_quantity"
    assert _detail(response)["field"] == "quantity"
    assert _state(db_session, pid) == before_state


def test_zero_quantity_is_422(owner, db_session):
    client, token, pid = owner
    assert preview(client, token, pid, asset_id=str(_msa(db_session).id), side="buy", quantity="0").status_code == 422


def test_bad_side_and_too_many_decimals_are_422(owner, db_session):
    client, token, pid = owner
    msa_id = str(_msa(db_session).id)
    assert preview(client, token, pid, asset_id=msa_id, side="hold", quantity="1").status_code == 422
    assert preview(client, token, pid, asset_id=msa_id, side="buy", quantity="1.1234567").status_code == 422


def test_unknown_asset_is_422(owner):
    client, token, pid = owner
    response = preview(client, token, pid, asset_id="999999999", side="buy", quantity="1")
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "unknown_asset"


def test_asset_without_price_history_is_422(owner, db_session):
    client, token, pid = owner
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES ('ZZZ', 'Mã không có giá', 'stock', 'VND', :exchange, true, 1)"
        ),
        {"exchange": _msa(db_session).exchange},
    )
    db_session.commit()
    zzz_id = str(db_session.scalar(select(Asset.id).where(Asset.symbol == "ZZZ")))
    without_price = preview(client, token, pid, asset_id=zzz_id, side="buy", quantity="1")
    assert without_price.status_code == 422, without_price.text
    assert _detail(without_price)["code"] == "price_unavailable"
    with_price = preview(client, token, pid, asset_id=zzz_id, side="buy", quantity="1", price=PRICE)
    assert with_price.status_code == 422, with_price.text
    assert _detail(with_price)["code"] == "price_unavailable"


def test_other_user_gets_404(owner, new_client, db_session):
    client, _, pid = owner
    other = new_client()
    token = register_and_login(other, EMAIL_B, PASSWORD_A)
    assert preview(other, token, pid, asset_id=str(_msa(db_session).id), side="buy", quantity="100").status_code == 404


def test_missing_csrf_is_403(owner, db_session):
    client, _, pid = owner
    body = {"asset_id": str(_msa(db_session).id), "side": "buy", "quantity": "100"}
    assert client.post(f"/api/v1/portfolios/{pid}/what-if", json=body).status_code == 403


def test_no_session_is_401(owner, new_client, db_session):
    _, _, pid = owner
    anonymous = new_client()
    body = {"asset_id": str(_msa(db_session).id), "side": "buy", "quantity": "100"}
    response = anonymous.post(f"/api/v1/portfolios/{pid}/what-if", json=body)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


# ----------------------------------------------------------------- phiên và điều kiện chỉ đọc
@contextmanager
def _trace_sql(engine: Engine) -> Iterator[list[str]]:
    """Ghi lại mọi câu SQL chạy trên engine trong khối `with`. Dùng để chứng minh request không INSERT/UPDATE/DELETE."""
    statements: list[str] = []

    def on_execute(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        statements.append(statement.strip())

    event.listen(engine, "before_cursor_execute", on_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", on_execute)


def _writes(statements: list[str]) -> list[str]:
    return [statement for statement in statements if statement.upper().startswith(("INSERT", "UPDATE", "DELETE"))]


def test_preview_past_touch_interval_writes_nothing(owner, db_session, clock: FakeClock, pg_schema):
    """Hồi quy (Task 11, lượt sửa 1): phiên còn hợp lệ nhưng đã qua ngưỡng làm mới (1 phút).

    Xem trước là chỉ đọc: không INSERT, UPDATE hay DELETE nào; last_seen_at, giao dịch, sequence, nhật ký và
    mọi trường phiên khác giữ nguyên. Request hợp lệ vẫn trả 200.
    """
    client, token, pid = owner
    engine, _ = pg_schema
    msa_id = str(_msa(db_session).id)
    before_state = _state(db_session, pid)
    clock.advance(minutes=2)
    with _trace_sql(engine) as statements:
        response = preview(client, token, pid, asset_id=msa_id, side="buy", quantity="100")
    assert response.status_code == 200, response.text
    assert_matches_contract("previewWhatIf", 200, response)
    assert statements, "không ghi nhận câu SQL nào: trình theo dõi hỏng"
    assert _writes(statements) == []
    assert _state(db_session, pid) == before_state


def test_rejected_csrf_past_touch_interval_writes_nothing(owner, db_session, clock: FakeClock, pg_schema):
    """Thiếu CSRF bị 403 sau khi qua ngưỡng làm mới: vẫn không ghi gì."""
    client, _, pid = owner
    engine, _ = pg_schema
    body = {"asset_id": str(_msa(db_session).id), "side": "buy", "quantity": "100"}
    before_state = _state(db_session, pid)
    clock.advance(minutes=2)
    with _trace_sql(engine) as statements:
        response = client.post(f"/api/v1/portfolios/{pid}/what-if", json=body)
    assert response.status_code == 403, response.text
    assert _writes(statements) == []
    assert _state(db_session, pid) == before_state


def test_other_users_portfolio_past_touch_interval_writes_nothing(owner, new_client, db_session, clock: FakeClock, pg_schema):
    """Danh mục của người khác bị 404 sau khi qua ngưỡng làm mới: không ghi gì, kể cả phiên của người gọi."""
    _, _, pid = owner
    engine, _ = pg_schema
    other = new_client()
    token = register_and_login(other, EMAIL_B, PASSWORD_A)
    msa_id = str(_msa(db_session).id)
    before_state = _state(db_session, pid)
    clock.advance(minutes=2)
    with _trace_sql(engine) as statements:
        response = preview(other, token, pid, asset_id=msa_id, side="buy", quantity="100")
    assert response.status_code == 404, response.text
    assert _writes(statements) == []
    assert _state(db_session, pid) == before_state


def test_what_if_alone_does_not_extend_idle_timeout(owner, db_session, clock: FakeClock):
    """Chỉ dùng What-if không kéo dài thời hạn nhàn rỗi: last_seen_at vẫn là lúc đăng nhập nên 31 phút là hết hạn."""
    client, token, pid = owner
    msa_id = str(_msa(db_session).id)
    clock.advance(minutes=20)
    assert preview(client, token, pid, asset_id=msa_id, side="buy", quantity="100").status_code == 200
    clock.advance(minutes=11)
    response = preview(client, token, pid, asset_id=msa_id, side="buy", quantity="100")
    assert response.status_code == 401, response.text
    assert response.json()["error"]["code"] == "session_expired"


def test_existing_route_past_touch_interval_still_refreshes_session(owner, db_session, clock: FakeClock):
    """Đối chứng: route cũ dùng CurrentAuth (danh mục theo chủ sở hữu) vẫn làm mới last_seen_at khi qua ngưỡng."""
    client, token, pid = owner
    clock.advance(minutes=2)
    response = client.get(f"/api/v1/portfolios/{pid}/transactions", headers=csrf_headers(token))
    assert response.status_code == 200, response.text
    last_seen = db_session.execute(text("select last_seen_at from sessions")).scalar_one()
    assert last_seen == START + timedelta(minutes=2)


def test_existing_route_keeps_idle_timeout_alive(owner, db_session, clock: FakeClock):
    """Đối chứng thời hạn nhàn rỗi: route cũ làm mới phiên ở +20 phút nên đến +31 phút vẫn còn hiệu lực."""
    client, token, pid = owner
    clock.advance(minutes=20)
    assert client.get(f"/api/v1/portfolios/{pid}/transactions", headers=csrf_headers(token)).status_code == 200
    clock.advance(minutes=11)
    assert client.get(f"/api/v1/portfolios/{pid}/transactions", headers=csrf_headers(token)).status_code == 200
