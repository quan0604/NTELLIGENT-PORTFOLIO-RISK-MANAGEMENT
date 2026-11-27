"""V2B3 · E5 trên PostgreSQL: quy tắc cảnh báo, sự kiện, thông báo trong app. Không có đánh giá quy tắc (T31).

Kiểm: CRUD và kiểm phạm vi theo loại, giới hạn 20 quy tắc, người ngoài nhận 404, CSRF với thao tác ghi,
đánh dấu đã đọc idempotent và số thông báo chưa đọc.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import AlertEvent, AlertRule, Notification
from app.services.alerts import MAX_ALERT_RULES
from tests.conftest import PASSWORD_A, PASSWORD_B, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "alerts.e5.a@example.com"
EMAIL_B = "alerts.e5.b@example.com"
RULES = "/api/v1/alert-rules"


@pytest.fixture
def user_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_A, PASSWORD_A)


@pytest.fixture
def user_b(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_B, PASSWORD_B)


def _portfolio(client: TestClient, token: str, name: str) -> str:
    response = client.post(
        "/api/v1/portfolios", json={"name": name, "base_currency": "USD"}, headers=csrf_headers(token)
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _asset(db: Session, symbol: str) -> int:
    asset_id = int(
        db.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                " VALUES (:s, :s, 'stock', 'USD', 'XNYS', true, 1) RETURNING id"
            ),
            {"s": symbol},
        ).scalar_one()
    )
    db.commit()
    return asset_id


def _create(client: TestClient, token: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(RULES, json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    return response.json()


def _plain_rule(client: TestClient, token: str) -> dict[str, Any]:
    """Quy tắc người dùng thường có phạm vi danh mục (sync_failed chỉ admin đặt)."""
    portfolio_id = _portfolio(client, token, f"Danh mục {uuid.uuid4().hex[:8]}")
    return _create(client, token, {"kind": "missing_price", "threshold": "0", "channels": ["in_app"], "portfolio_id": portfolio_id})


def test_rule_create_list_update_delete(user_a: tuple[TestClient, str]) -> None:
    client, token = user_a
    portfolio_id = _portfolio(client, token, "Danh mục cảnh báo")
    rule = _create(
        client,
        token,
        {"kind": "weight_above", "threshold": "30", "channels": ["in_app", "email"], "portfolio_id": portfolio_id},
    )
    assert rule["threshold"] == "30.00"
    assert rule["cooldown_hours"] == 24
    assert rule["enabled"] is True
    assert rule["channels"] == ["in_app", "email"]

    listed = client.get(RULES).json()["items"]
    assert [item["id"] for item in listed] == [rule["id"]]

    patched = client.patch(
        f"{RULES}/{rule['id']}",
        json={"threshold": "25.5", "channels": ["email"], "enabled": False, "cooldown_hours": 48},
        headers=csrf_headers(token),
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["threshold"] == "25.50"
    assert patched.json()["channels"] == ["email"]
    assert patched.json()["enabled"] is False
    assert patched.json()["cooldown_hours"] == 48

    deleted = client.delete(f"{RULES}/{rule['id']}", headers=csrf_headers(token))
    assert deleted.status_code == 204
    assert client.get(RULES).json()["items"] == []


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"kind": "weight_above", "threshold": "30", "channels": ["in_app"]}, "scope_required"),
        ({"kind": "price_change", "threshold": "5", "channels": ["in_app"], "portfolio_id": "PORT"}, "scope_required"),
        ({"kind": "price_drop", "threshold": "5", "channels": ["in_app"]}, "unsupported_kind"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "0", "channels": ["sms"]}, "unsupported_channel"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "0", "channels": []}, "required"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "abc", "channels": ["in_app"]}, "invalid_number"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "-1", "channels": ["in_app"]}, "out_of_range"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "1.123456789", "channels": ["in_app"]}, "too_many_decimals"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "0", "channels": ["in_app"], "cooldown_hours": 0}, "out_of_range"),
        ({"kind": "missing_price", "portfolio_id": "PORT", "threshold": "0", "channels": ["in_app"], "window_days": 0}, "out_of_range"),
        ({"kind": "weight_above", "threshold": "120", "channels": ["in_app"], "portfolio_id": "PORT"}, "out_of_range"),
    ],
)
def test_rule_validation_returns_field_errors(
    user_a: tuple[TestClient, str], db_session: Session, body: dict[str, Any], code: str
) -> None:
    client, token = user_a
    portfolio_id = _portfolio(client, token, "Danh mục kiểm lỗi")
    payload = {key: (portfolio_id if value == "PORT" else value) for key, value in body.items()}
    response = client.post(RULES, json=payload, headers=csrf_headers(token))
    assert response.status_code == 422, response.text
    details = response.json()["error"]["details"]
    assert any(item.get("code") == code for item in details), response.text


def test_sync_failed_rule_is_admin_only_and_takes_no_scope(
    user_a: tuple[TestClient, str], new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client, token = user_a
    body = {"kind": "sync_failed", "threshold": "0", "channels": ["in_app"]}
    denied = client.post(RULES, json=body, headers=csrf_headers(token))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"
    assert client.get(RULES).json()["items"] == []

    admin = new_client()
    admin_token = register_and_login(admin, "alerts.e5.admin@example.com", PASSWORD_B)
    db_session.execute(text("UPDATE users SET role = 'admin' WHERE email = :e"), {"e": "alerts.e5.admin@example.com"})
    db_session.commit()
    created = _create(admin, admin_token, body)
    assert created["kind"] == "sync_failed"
    assert created["portfolio_id"] is None and created["asset_id"] is None

    own_portfolio = _portfolio(admin, admin_token, "Admin có danh mục")
    scoped = admin.post(RULES, json={**body, "portfolio_id": own_portfolio}, headers=csrf_headers(admin_token))
    assert scoped.status_code == 422
    assert scoped.json()["error"]["details"][0]["code"] == "scope_not_allowed"


def test_extra_field_and_missing_csrf_are_rejected(user_a: tuple[TestClient, str]) -> None:
    client, token = user_a
    extra = client.post(
        RULES, json={"kind": "sync_failed", "threshold": "0", "channels": ["in_app"], "hack": 1}, headers=csrf_headers(token)
    )
    assert extra.status_code == 422
    no_csrf = client.post(RULES, json={"kind": "sync_failed", "threshold": "0", "channels": ["in_app"]})
    assert no_csrf.status_code == 403


def test_rule_limit_is_enforced(user_a: tuple[TestClient, str]) -> None:
    client, token = user_a
    pid = _portfolio(client, token, "Giới hạn")
    for _ in range(MAX_ALERT_RULES):
        _create(client, token, {"kind": "missing_price", "portfolio_id": pid, "threshold": "0", "channels": ["in_app"]})
    response = client.post(
        RULES,
        json={"kind": "missing_price", "portfolio_id": pid, "threshold": "0", "channels": ["in_app"]},
        headers=csrf_headers(token),
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "limit_reached"


def test_other_user_gets_404_for_portfolio_rule_events_and_writes(
    user_a: tuple[TestClient, str], user_b: tuple[TestClient, str], db_session: Session
) -> None:
    client_a, token_a = user_a
    client_b, token_b = user_b
    portfolio_a = _portfolio(client_a, token_a, "Của A")
    rule = _create(
        client_a,
        token_a,
        {"kind": "weight_above", "threshold": "30", "channels": ["in_app"], "portfolio_id": portfolio_a},
    )

    foreign_portfolio = client_b.post(
        RULES,
        json={"kind": "weight_above", "threshold": "30", "channels": ["in_app"], "portfolio_id": portfolio_a},
        headers=csrf_headers(token_b),
    )
    assert foreign_portfolio.status_code == 404

    assert client_b.patch(f"{RULES}/{rule['id']}", json={"enabled": False}, headers=csrf_headers(token_b)).status_code == 404
    assert client_b.delete(f"{RULES}/{rule['id']}", headers=csrf_headers(token_b)).status_code == 404
    assert client_b.get(f"{RULES}/{rule['id']}/events").status_code == 404
    assert client_b.get(RULES).json()["items"] == []
    assert client_b.get(f"{RULES}/not-a-number/events").status_code == 404


def test_events_are_listed_newest_first_with_contract_fields(user_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = user_a
    rule = _plain_rule(client, token)
    rule_id = int(rule["id"])
    db_session.add_all(
        [
            AlertEvent(
                rule_id=rule_id,
                session_date=datetime(2026, 11, 3, tzinfo=UTC).date(),
                observed_value=None,
                status="fired",
                delivery="in_app",
                dedupe_key=f"{rule_id}:2026-11-03",
                created_at=datetime(2026, 11, 3, 21, 0, tzinfo=UTC),
            ),
            AlertEvent(
                rule_id=rule_id,
                session_date=datetime(2026, 11, 4, tzinfo=UTC).date(),
                observed_value=None,
                status="suppressed",
                delivery=None,
                dedupe_key=f"{rule_id}:2026-11-04",
                created_at=datetime(2026, 11, 4, 21, 0, tzinfo=UTC),
            ),
        ]
    )
    db_session.commit()
    items = client.get(f"{RULES}/{rule_id}/events").json()["items"]
    assert [item["session_date"] for item in items] == ["2026-11-04", "2026-11-03"]
    assert items[0]["status"] == "suppressed"
    assert items[1]["delivery"] == "in_app"
    assert items[1]["threshold"] == "0.00"
    assert items[1]["dedupe_key"] == f"{rule_id}:2026-11-03"


def test_notifications_unread_count_and_idempotent_mark_read(
    user_a: tuple[TestClient, str], user_b: tuple[TestClient, str], db_session: Session
) -> None:
    client_a, token_a = user_a
    client_b, token_b = user_b
    user_a_id = db_session.execute(text("SELECT id FROM users WHERE email = :e"), {"e": EMAIL_A}).scalar_one()
    db_session.add_all(
        [
            Notification(user_id=user_a_id, kind="alert", title="Một", body="Nội dung 1", link="/alerts", created_at=START),
            Notification(user_id=user_a_id, kind="alert", title="Hai", body="Nội dung 2", created_at=START),
        ]
    )
    db_session.commit()
    listed = client_a.get("/api/v1/notifications").json()
    assert listed["unread_count"] == 2
    first_id = listed["items"][-1]["id"]

    once = client_a.post(f"/api/v1/notifications/{first_id}/read", headers=csrf_headers(token_a))
    assert once.status_code == 200, once.text
    read_at = once.json()["read_at"]
    assert read_at is not None
    again = client_a.post(f"/api/v1/notifications/{first_id}/read", headers=csrf_headers(token_a))
    assert again.json()["read_at"] == read_at
    assert client_a.get("/api/v1/notifications").json()["unread_count"] == 1

    assert client_b.post(f"/api/v1/notifications/{first_id}/read", headers=csrf_headers(token_b)).status_code == 404
    assert client_b.get("/api/v1/notifications").json() == {"items": [], "unread_count": 0}
    assert client_a.post(f"/api/v1/notifications/{first_id}/read").status_code == 403


def test_rule_creation_writes_audit_entry_without_personal_data(
    user_a: tuple[TestClient, str], db_session: Session
) -> None:
    client, token = user_a
    rule = _plain_rule(client, token)
    row = db_session.execute(
        text("SELECT action, entity_id, details::text FROM audit_logs WHERE action = 'alert_rule.created'")
    ).one()
    assert row.entity_id == rule["id"]
    assert EMAIL_A not in row.details
    assert re.fullmatch(r"\d+", rule["id"])
    assert db_session.get(AlertRule, int(rule["id"])) is not None


def test_price_change_needs_an_existing_active_asset(user_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = user_a
    asset_id = _asset(db_session, "AAPL")
    rule = _create(client, token, {"kind": "price_change", "threshold": "5", "channels": ["in_app"], "asset_id": str(asset_id)})
    assert rule["asset_id"] == str(asset_id)
    assert rule["portfolio_id"] is None
    missing = client.post(
        RULES,
        json={"kind": "price_change", "threshold": "5", "channels": ["in_app"], "asset_id": str(asset_id + 999)},
        headers=csrf_headers(token),
    )
    assert missing.status_code == 404
