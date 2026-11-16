"""Hình dạng lỗi, request_id, nhật ký audit và rò rỉ bí mật. Cần PostgreSQL (DATABASE_URL_TEST)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import csrf_token_for
from app.db.session import get_db
from tests.conftest import PASSWORD_A, TEST_SECRET, FakeClock
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "an.nguyen@example.com"
ERROR_KEYS = {"code", "message", "details", "request_id"}


def _actions(db: Session) -> list[str]:
    rows = db.execute(text("select action from audit_logs order by id")).scalars()
    return list(rows)


def _audit_details_text(db: Session) -> str:
    rows = db.execute(text("select coalesce(details::text, '') from audit_logs")).scalars()
    return "\n".join(rows)


# ---------------------------------------------------------------- hình dạng lỗi và request_id


@pytest.mark.parametrize(
    ("method", "path", "kwargs", "status", "code"),
    [
        ("get", "/api/v1/auth/me", {}, 401, "unauthenticated"),
        ("post", "/api/v1/portfolios", {"json": {"name": "A"}}, 401, "unauthenticated"),
        ("get", "/api/v1/portfolios/00000000-0000-4000-8000-000000000000", {}, 401, "unauthenticated"),
        ("get", "/api/v1/khong-ton-tai", {}, 404, "not_found"),
    ],
)
def test_error_shape_and_request_id_match_header(
    new_client: Callable[..., TestClient], method: str, path: str, kwargs: dict, status: int, code: str
) -> None:
    client = new_client()
    response = getattr(client, method)(path, **kwargs)
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == ERROR_KEYS
    assert body["error"]["code"] == code
    assert body["error"]["request_id"] == response.headers["X-Request-ID"]
    assert body["error"]["request_id"].startswith("req_")
    assert len(body["error"]["request_id"]) == 16


def test_validation_error_has_field_details_and_request_id(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = client.post("/api/v1/auth/register", json={"email": "x", "password": "y", "bo_sung": 1})
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["message"] == "Dữ liệu không hợp lệ."
    assert body["request_id"] == response.headers["X-Request-ID"]
    fields = {(d["field"], d["code"]) for d in body["details"]}
    assert ("email", "invalid_format") in fields
    assert ("password", "too_short") in fields
    assert all(set(d) == {"field", "code", "message"} for d in body["details"])


def test_rate_limit_error_has_retry_after_in_body_and_header(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL, PASSWORD_A)
    for _ in range(5):
        login(client, EMAIL, "sai-lan-thu")
    response = login(client, EMAIL, PASSWORD_A)
    assert response.status_code == 429
    body = response.json()["error"]
    assert body["retry_after_seconds"] > 0
    assert response.headers["Retry-After"] == str(body["retry_after_seconds"])
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_request_id_is_unique_per_request(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    first = client.get("/api/v1/auth/me").headers["X-Request-ID"]
    second = client.get("/api/v1/auth/me").headers["X-Request-ID"]
    assert first != second


def test_success_responses_also_carry_request_id(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["X-Request-ID"].startswith("req_")


@pytest.fixture
def boom_client(make_app: Callable[..., object]) -> Iterator[TestClient]:
    app = make_app()

    def broken_db() -> Iterator[Session]:
        raise RuntimeError("boom-noi-bo-khong-duoc-lo")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken_db  # type: ignore[attr-defined]
    yield TestClient(app, base_url="https://testserver", raise_server_exceptions=False)  # type: ignore[arg-type]


def test_unexpected_error_is_generic_500_without_internal_details(
    boom_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = boom_client.get("/api/v1/portfolios")
    assert response.status_code == 500
    body = response.json()["error"]
    assert body["code"] == "internal_error"
    assert body["message"] == "Lỗi nội bộ. Vui lòng thử lại sau."
    assert body["details"] == []
    assert body["request_id"] == response.headers["X-Request-ID"]
    text_body = response.text
    assert "boom-noi-bo" not in text_body
    assert "Traceback" not in text_body
    assert "RuntimeError" not in text_body
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert body["request_id"] in logged
    assert "boom-noi-bo" not in logged  # chỉ ghi tên lớp lỗi


# ---------------------------------------------------------------- nhật ký audit (D17)


def test_registration_writes_exactly_one_audit_row(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client = new_client()
    response = register(client, EMAIL, PASSWORD_A)
    assert response.status_code == 201
    assert _actions(db_session) == ["auth.registered"]
    row = db_session.execute(
        text("select request_id, actor_user_id is not null from audit_logs")
    ).one()
    assert row[0] == response.headers["X-Request-ID"]
    assert row[1] is True


def test_each_d17_event_writes_one_row(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client = new_client()
    register(client, EMAIL, PASSWORD_A)
    assert _actions(db_session) == ["auth.registered"]

    failed = login(client, EMAIL, "sai-lan-thu")
    assert failed.status_code == 401
    assert _actions(db_session)[-1] == "auth.login_failed"

    ok = login(client, EMAIL, PASSWORD_A)
    token = ok.json()["csrf_token"]
    assert _actions(db_session)[-1] == "auth.login_succeeded"

    client.put(
        "/api/v1/profile/risk",
        json={
            "goal": "growth",
            "horizon_years": 5,
            "volatility_tolerance": "high",
            "loss_tolerance_pct": "30",
            "liquidity_need": "low",
            "investment_style": "active",
        },
        headers=csrf_headers(token),
    )
    assert _actions(db_session)[-1] == "risk_profile.saved"

    created = client.post("/api/v1/portfolios", json={"name": "Danh mục"}, headers=csrf_headers(token))
    assert created.status_code == 201
    assert _actions(db_session)[-1] == "portfolio.created"

    client.patch(f"/api/v1/portfolios/{created.json()['id']}", json={"name": "Đổi tên"}, headers=csrf_headers(token))
    assert _actions(db_session)[-1] == "portfolio.updated"

    assert client.post("/api/v1/auth/logout", headers=csrf_headers(token)).status_code == 204
    assert _actions(db_session)[-1] == "auth.logout"

    assert _actions(db_session) == [
        "auth.registered",
        "auth.login_failed",
        "auth.login_succeeded",
        "risk_profile.saved",
        "portfolio.created",
        "portfolio.updated",
        "auth.logout",
    ]


def test_lock_events_are_recorded_once_each(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client = new_client()
    register(client, EMAIL, PASSWORD_A)
    for _ in range(5):
        login(client, EMAIL, "sai-lan-thu")
    actions = _actions(db_session)
    assert actions.count("auth.login_failed") == 5
    assert actions.count("auth.login_locked") == 1  # đúng lúc khóa

    assert login(client, EMAIL, PASSWORD_A).status_code == 429
    actions = _actions(db_session)
    assert actions.count("auth.login_locked") == 2  # mỗi lần bị từ chối khi đang khóa thêm một dòng
    assert actions.count("auth.login_succeeded") == 0


def test_audit_rows_carry_no_secrets(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client_a = new_client()
    client_b = new_client()
    register(client_a, EMAIL, PASSWORD_A)
    login_a = login(client_a, EMAIL, PASSWORD_A)
    token = login_a.json()["csrf_token"]
    raw_cookie = client_a.cookies.get("ipr_session")
    client_a.post("/api/v1/portfolios", json={"name": "Không lộ"}, headers=csrf_headers(token))
    login(client_b, EMAIL, "sai-mat-khau-hoan-toan")

    details = _audit_details_text(db_session)
    everything = details + "\n" + "\n".join(
        str(row[0]) for row in db_session.execute(text("select coalesce(entity_id,'') from audit_logs"))
    )
    session_id = db_session.execute(text("select id from sessions order by created_at desc limit 1")).scalar_one()
    assert PASSWORD_A not in everything
    assert "$argon2" not in everything
    assert raw_cookie and raw_cookie not in everything
    assert token not in everything
    assert csrf_token_for(TEST_SECRET, str(session_id)) not in everything
    assert str(session_id) not in details  # details không chứa mã phiên


def test_response_bodies_carry_no_secrets(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client = new_client()
    registered = register(client, EMAIL, PASSWORD_A)
    logged_in = login(client, EMAIL, PASSWORD_A)
    raw_cookie = client.cookies.get("ipr_session")
    stored_hash = db_session.execute(text("select password_hash from users")).scalar_one()
    stored_token_hash = db_session.execute(text("select token_hash from sessions")).scalar_one()
    bodies = "\n".join(
        [
            registered.text,
            logged_in.text,
            login(client, EMAIL, "sai-mat-khau-hoan-toan").text,
            client.get("/api/v1/auth/me").text,
        ]
    )
    assert PASSWORD_A not in bodies
    assert stored_hash not in bodies
    assert "$argon2" not in bodies
    assert raw_cookie and raw_cookie not in bodies
    assert stored_token_hash not in bodies


def test_audit_detail_key_guard_rejects_forbidden_keys(db_session: Session) -> None:
    from app.services import audit

    with pytest.raises(ValueError):
        audit.record(
            db_session,
            action="auth.login_failed",
            now=FakeClock().now,
            details={"password": "khong-duoc-ghi"},
        )
    with pytest.raises(ValueError):
        audit.record(db_session, action="khong.khai.bao", now=FakeClock().now)
