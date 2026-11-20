"""T14 trên PostgreSQL: GET /admin/users và GET /admin/audit-logs.

Kiểm phân trang, bộ lọc, sắp xếp, quyền (401/403), CSRF cho route ghi, và việc không lộ `password_hash`, mã phiên,
`ip_address` hay `details`. Dữ liệu dựng thẳng vào bảng bằng ORM, không qua route ghi.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import AuditLog, User
from app.services import audit
from tests.conftest import PASSWORD_A, PASSWORD_B, FakeClock
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "admin.a@example.com"
EMAIL_B = "user.b@example.com"
EMAIL_C = "carol.c@example.com"
ADMIN = "admin"
USER = "user"


class AdminWorld:
    def __init__(self, new_client: Callable[..., TestClient], db: Session, clock: FakeClock) -> None:
        self.db = db
        self.clock = clock
        self.admin_client = new_client(session_idle_minutes=10**7, session_absolute_hours=10**6)
        self.admin_token = register_and_login(self.admin_client, EMAIL_A, PASSWORD_A)
        self._set_role(EMAIL_A, ADMIN)
        self.user_client = new_client(session_idle_minutes=10**7, session_absolute_hours=10**6)
        self.user_token = register_and_login(self.user_client, EMAIL_B, PASSWORD_B)
        self._set_role(EMAIL_B, USER)
        # created_at cố định để thứ tự "mới nhất trước" không phụ thuộc đồng hồ thật của máy chạy.
        self._set_created_at(EMAIL_A, datetime(2026, 10, 8, 8, 0, tzinfo=UTC))
        self._set_created_at(EMAIL_B, datetime(2026, 10, 9, 8, 0, tzinfo=UTC))

    def _set_created_at(self, email: str, created_at: datetime) -> None:
        user = self.db.execute(select(User).where(User.email == email)).scalar_one()
        user.created_at = created_at
        self.db.commit()

    def _set_role(self, email: str, role: str) -> None:
        user = self.db.execute(select(User).where(User.email == email)).scalar_one()
        user.role = role
        self.db.commit()

    def user(self, email: str) -> User:
        return self.db.execute(select(User).where(User.email == email)).scalar_one()

    def add_user(
        self, email: str, *, display_name: str, created_at: datetime, is_active: bool = True, role: str = USER
    ) -> None:
        password = PASSWORD_B
        register(self.admin_client, email, password)
        user = self.user(email)
        user.display_name = display_name
        user.created_at = created_at
        user.is_active = is_active
        user.role = role
        self.db.commit()

    def audit(self, action: str, *, occurred_at: datetime, actor: User | None = None, entity_type: str | None = "user") -> None:
        audit.record(
            self.db,
            action=action,
            now=occurred_at,
            actor_user_id=actor.id if actor is not None else None,
            entity_type=entity_type,
            entity_id=str(actor.id) if actor is not None else None,
            ip_address="127.0.0.1",
            request_id="req_test",
            details={"ip": "127.0.0.1"},
        )
        self.db.commit()

    def get(self, path: str, *, client: TestClient | None = None) -> Any:
        return (client or self.admin_client).get(path)


def test_admin_routes_require_login(new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock) -> None:
    world = AdminWorld(new_client, db_session, clock)
    anonymous = new_client()
    for path in ("/api/v1/admin/users", "/api/v1/admin/audit-logs"):
        response = anonymous.get(path)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthenticated"
    world.admin_client.get("/api/v1/admin/users")


def test_normal_user_gets_403_everywhere(new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock) -> None:
    world = AdminWorld(new_client, db_session, clock)
    for path in ("/api/v1/admin/users", "/api/v1/admin/audit-logs", "/api/v1/admin/price-sync-runs"):
        response = world.user_client.get(path)
        assert response.status_code == 403, path
        assert response.json()["error"]["code"] == "forbidden"
    response = world.user_client.get("/api/v1/admin/users?role=admin")
    assert response.status_code == 403


def test_write_route_requires_csrf_even_for_admin(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = AdminWorld(new_client, db_session, clock)
    without = world.admin_client.post("/api/v1/admin/price-sync", json={})
    assert without.status_code == 403
    assert without.json()["error"]["code"] == "csrf_failed"
    normal = world.user_client.post(
        "/api/v1/admin/price-sync", json={}, headers=csrf_headers(world.user_token)
    )
    assert normal.status_code == 403
    assert normal.json()["error"]["code"] == "forbidden"


def test_list_users_pagination_filters_and_order(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = AdminWorld(new_client, db_session, clock)
    base = datetime(2026, 10, 10, 8, 0, tzinfo=UTC)
    world.add_user(EMAIL_C, display_name="Carol Trần", created_at=base + timedelta(days=2), role=ADMIN)
    world.add_user("an.nguyen@example.com", display_name="An Nguyễn", created_at=base + timedelta(days=1))
    world.add_user("binh.tran@example.com", display_name="Bình Trần", created_at=base, is_active=False)

    body = world.get("/api/v1/admin/users?limit=2&offset=1").json()
    assert body["total"] == 5
    assert body["limit"] == 2
    assert body["offset"] == 1
    emails = [item["email"] for item in body["items"]]
    assert emails == ["an.nguyen@example.com", "binh.tran@example.com"]

    first = world.get("/api/v1/admin/users?limit=100").json()["items"][0]
    assert first["email"] == EMAIL_C
    assert set(first) == {
        "id",
        "email",
        "display_name",
        "role",
        "is_active",
        "created_at",
        "last_login_at",
        "locked_until",
    }

    by_name = world.get("/api/v1/admin/users?q=trần").json()
    assert by_name["total"] == 2
    assert {item["display_name"] for item in by_name["items"]} == {"Carol Trần", "Bình Trần"}
    assert world.get("/api/v1/admin/users?q=TRẦN").json()["total"] == by_name["total"]

    assert world.get("/api/v1/admin/users?q=%25").json()["total"] == 0
    assert world.get("/api/v1/admin/users?q=_").json()["total"] == 0

    assert world.get("/api/v1/admin/users?role=admin").json()["total"] == 2
    assert world.get("/api/v1/admin/users?role=user").json()["total"] == 3
    assert world.get("/api/v1/admin/users?is_active=false").json()["total"] == 1
    assert world.get("/api/v1/admin/users?role=user&is_active=false").json()["total"] == 1


def test_list_users_does_not_leak_secrets_and_validation(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = AdminWorld(new_client, db_session, clock)
    response = world.get("/api/v1/admin/users")
    assert response.status_code == 200
    text = response.text.lower()
    assert "password" not in text
    assert "password_hash" not in text
    assert "token" not in text
    assert "session" not in text
    assert "email" in text  # đối chứng dương: chuỗi có thật trong phản hồi

    for query, field, code in (
        ("limit=0", "limit", "out_of_range"),
        ("limit=101", "limit", "out_of_range"),
        ("offset=-1", "offset", "out_of_range"),
        ("role=root", "role", "invalid_choice"),
        ("is_active=yes", "is_active", "invalid_format"),
        ("q=" + "a" * 101, "q", "out_of_range"),
    ):
        response = world.get(f"/api/v1/admin/users?{query}")
        assert response.status_code == 422, query
        (detail,) = response.json()["error"]["details"]
        assert (detail["field"], detail["code"]) == (field, code), query


def test_list_audit_logs_filters_order_and_shape(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = AdminWorld(new_client, db_session, clock)
    # Đăng ký và đăng nhập ở World đã ghi nhật ký thật; xóa để chỉ còn ba dòng của ca này.
    db_session.execute(delete(AuditLog))
    db_session.commit()
    admin = world.user(EMAIL_A)
    user_b = world.user(EMAIL_B)
    world.audit("auth.login_succeeded", occurred_at=datetime(2026, 10, 15, 22, 5, tzinfo=UTC), actor=admin)
    world.audit("auth.login_failed", occurred_at=datetime(2026, 10, 16, 7, 55, tzinfo=UTC))
    world.audit("transaction.created", occurred_at=datetime(2026, 10, 17, 1, 0, tzinfo=UTC), actor=user_b, entity_type="transaction")

    body = world.get("/api/v1/admin/audit-logs").json()
    assert body["total"] == 3
    assert body["limit"] == 50
    assert body["offset"] == 0
    assert [item["action"] for item in body["items"]] == [
        "transaction.created",
        "auth.login_failed",
        "auth.login_succeeded",
    ]
    item = next(row for row in body["items"] if row["action"] == "auth.login_succeeded")
    assert set(item) == {
        "id",
        "occurred_at",
        "actor_user_id",
        "actor_email",
        "action",
        "entity_type",
        "entity_id",
        "request_id",
    }
    assert item["actor_email"] == EMAIL_A
    assert item["occurred_at"] == "2026-10-15T22:05:00Z"
    failed = next(row for row in body["items"] if row["action"] == "auth.login_failed")
    assert failed["actor_user_id"] is None and failed["actor_email"] is None

    assert world.get("/api/v1/admin/audit-logs?action=auth.login_failed").json()["total"] == 1
    assert world.get(f"/api/v1/admin/audit-logs?actor_user_id={admin.id}").json()["total"] == 1
    assert world.get(f"/api/v1/admin/audit-logs?actor_user_id={user_b.id}").json()["total"] == 1
    assert world.get(f"/api/v1/admin/audit-logs?actor_user_id={uuid.uuid4()}").json()["total"] == 0
    assert world.get("/api/v1/admin/audit-logs?entity_type=transaction").json()["total"] == 1
    assert world.get("/api/v1/admin/audit-logs?occurred_from=2026-10-16&occurred_to=2026-10-16").json()["total"] == 1
    assert world.get("/api/v1/admin/audit-logs?occurred_from=2026-10-15&occurred_to=2026-10-16").json()["total"] == 2
    assert world.get("/api/v1/admin/audit-logs?limit=1&offset=2").json()["items"][0]["action"] == "auth.login_succeeded"

    text = world.get("/api/v1/admin/audit-logs").text.lower()
    assert "ip_address" not in text
    assert "details" not in text
    assert "password" not in text
    assert "occurred_at" in text  # đối chứng dương


def test_list_audit_logs_validation(
    new_client: Callable[..., TestClient], db_session: Session, clock: FakeClock
) -> None:
    world = AdminWorld(new_client, db_session, clock)
    for query, field, code in (
        ("limit=0", "limit", "out_of_range"),
        ("limit=201", "limit", "out_of_range"),
        ("offset=-1", "offset", "out_of_range"),
        ("occurred_from=2026-10-16&occurred_to=2026-10-15", "occurred_to", "out_of_range"),
        ("occurred_from=2026/10/15", "occurred_from", "invalid_format"),
        ("occurred_to=2026-13-01", "occurred_to", "invalid_format"),
    ):
        response = world.get(f"/api/v1/admin/audit-logs?{query}")
        assert response.status_code == 422, query
        (detail,) = response.json()["error"]["details"]
        assert (detail["field"], detail["code"]) == (field, code), query
