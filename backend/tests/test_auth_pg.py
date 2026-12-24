"""Đăng ký, đăng nhập, khóa tạm, phiên và CSRF. Cần PostgreSQL (DATABASE_URL_TEST)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import csrf_token_for
from app.services.auth import SESSION_TOUCH_INTERVAL
from tests.conftest import PASSWORD_A, PASSWORD_B, TEST_ORIGIN, TEST_SECRET, FakeClock
from tests.helpers import csrf_headers, login, register, register_and_login

pytestmark = pytest.mark.postgres

EMAIL_A = "an.nguyen@example.com"
EMAIL_B = "binh.tran@example.com"


def _cookie_value(client: TestClient) -> str | None:
    return client.cookies.get("ipr_session")


# ---------------------------------------------------------------- đăng ký


def test_register_creates_account_without_session_cookie(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = register(client, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN)
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"user", "verification_required"}
    assert body["verification_required"] is False
    assert body["user"]["email"] == EMAIL_A
    assert body["user"]["display_name"] == "an.nguyen"  # phần trước @ khi không nhập tên
    assert body["user"]["role"] == "user"
    assert "set-cookie" not in response.headers
    assert _cookie_value(client) is None


def test_register_duplicate_email_is_409(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    assert register(client, EMAIL_A, PASSWORD_A).status_code == 201
    response = register(client, EMAIL_A, PASSWORD_B)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"


def test_register_email_is_case_insensitive_unique(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    first = register(client, "A@x.com", PASSWORD_A)
    assert first.status_code == 201
    assert first.json()["user"]["email"] == "a@x.com"
    second = register(client, "a@x.com", PASSWORD_B)
    assert second.status_code == 409


def test_register_weak_password_and_bad_email_are_422_with_fields(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "khong-phai-email", "password": "ngan", "display_name": "An"},
    )
    assert response.status_code == 422
    details = {(d["field"], d["code"]) for d in response.json()["error"]["details"]}
    assert ("email", "invalid_format") in details
    assert ("password", "too_short") in details


def test_register_password_same_as_email_is_422(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = register(client, "an.nguyen@example.com", "an.nguyen@example.com")
    assert response.status_code == 422
    details = {(d["field"], d["code"]) for d in response.json()["error"]["details"]}
    assert ("password", "same_as_email") in details


def test_register_stores_argon2id_hash(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    stored = db_session.execute(text("select password_hash from users where email = :e"), {"e": EMAIL_A}).scalar_one()
    assert stored.startswith("$argon2id$")
    assert PASSWORD_A not in stored


# ---------------------------------------------------------------- đăng nhập


def test_login_sets_httponly_cookie_and_returns_csrf(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    response = login(client, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN)
    assert response.status_code == 200
    cookie_header = response.headers["set-cookie"]
    assert cookie_header.startswith("ipr_session=")
    for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/", "Max-Age=604800"):
        assert attribute in cookie_header, cookie_header
    body = response.json()
    assert body["user"]["email"] == EMAIL_A
    assert body["csrf_token"]
    assert body["session_expires_at"].endswith("Z")
    assert _cookie_value(client)


def test_wrong_password_and_unknown_email_return_same_401(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    wrong_password = login(client, EMAIL_A, "sai-mat-khau-hoan-toan")
    unknown_email = login(client, "khong.co@example.com", "sai-mat-khau-hoan-toan")
    assert wrong_password.status_code == unknown_email.status_code == 401
    a, b = wrong_password.json()["error"], unknown_email.json()["error"]
    assert a["code"] == b["code"] == "invalid_credentials"
    assert a["message"] == b["message"]
    assert a["details"] == b["details"] == []


def test_five_wrong_attempts_lock_the_account_even_for_correct_password(
    new_client: Callable[..., TestClient], clock: FakeClock
) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    for _ in range(5):
        assert login(client, EMAIL_A, "sai-lan-thu").status_code == 401
    locked = login(client, EMAIL_A, PASSWORD_A)
    assert locked.status_code == 429
    error = locked.json()["error"]
    assert error["code"] == "too_many_attempts"
    assert error["retry_after_seconds"] == 15 * 60
    assert locked.headers["Retry-After"] == str(15 * 60)


def test_login_works_again_after_lock_expires(new_client: Callable[..., TestClient], clock: FakeClock) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    for _ in range(5):
        login(client, EMAIL_A, "sai-lan-thu")
    assert login(client, EMAIL_A, PASSWORD_A).status_code == 429
    clock.advance(minutes=15, seconds=1)
    assert login(client, EMAIL_A, PASSWORD_A).status_code == 200


def test_successful_login_resets_failure_counter(new_client: Callable[..., TestClient], db_session: Session) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    for _ in range(4):
        login(client, EMAIL_A, "sai-lan-thu")
    assert login(client, EMAIL_A, PASSWORD_A).status_code == 200
    count = db_session.execute(text("select failed_login_count from users where email = :e"), {"e": EMAIL_A}).scalar_one()
    assert count == 0
    # Sau khi reset, thêm 4 lần sai nữa vẫn chưa khóa.
    for _ in range(4):
        assert login(client, EMAIL_A, "sai-lan-thu").status_code == 401
    assert login(client, EMAIL_A, PASSWORD_A).status_code == 200


def test_unknown_email_uses_login_attempts_counter_without_creating_a_user(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    """Email chưa đăng ký dùng bộ đếm login_attempts; vẫn không tạo tài khoản."""
    client = new_client()
    email = "ma.khong.ton.tai@example.com"
    for _ in range(5):
        assert login(client, email, "sai-mat-khau-hoan-toan").status_code == 401
    assert login(client, email, "sai-mat-khau-hoan-toan").status_code == 429
    rows = db_session.execute(text("select count(*) from users")).scalar_one()
    assert rows == 0
    counted = db_session.execute(text("select failed_count, locked_until from login_attempts")).one()
    assert counted[0] == 5
    assert counted[1] is not None


# ---------------------------------------------------------------- phiên và CSRF


def test_no_cookie_is_401_unauthenticated(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


def test_me_returns_same_csrf_token_as_login(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    login_csrf = login(client, EMAIL_A, PASSWORD_A).json()["csrf_token"]
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["csrf_token"] == login_csrf


def test_idle_timeout_expires_session(new_client: Callable[..., TestClient], clock: FakeClock) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    login(client, EMAIL_A, PASSWORD_A)
    clock.advance(minutes=31)
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "session_expired"


def test_activity_keeps_session_alive_within_idle_window(new_client: Callable[..., TestClient], clock: FakeClock) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    login(client, EMAIL_A, PASSWORD_A)
    for _ in range(4):
        clock.advance(minutes=20)
        assert client.get("/api/v1/auth/me").status_code == 200


def test_absolute_timeout_expires_session_even_when_active(
    new_client: Callable[..., TestClient], clock: FakeClock
) -> None:
    # Tắt hạn không hoạt động để chỉ kiểm tra hạn tuyệt đối 168 giờ.
    client = new_client(session_idle_minutes=10_000_000)
    register(client, EMAIL_A, PASSWORD_A)
    login(client, EMAIL_A, PASSWORD_A)
    clock.advance(hours=167, minutes=59)
    assert client.get("/api/v1/auth/me").status_code == 200
    clock.advance(minutes=2)
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "session_expired"


def test_logout_revokes_session_and_old_cookie_is_rejected(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    token = login(client, EMAIL_A, PASSWORD_A).json()["csrf_token"]
    old_cookie = _cookie_value(client)
    assert old_cookie
    logout = client.post("/api/v1/auth/logout", headers=csrf_headers(token))
    assert logout.status_code == 204
    assert "ipr_session" in logout.headers.get("set-cookie", "")  # cookie bị xóa
    # Gửi lại đúng cookie cũ (client đã xóa cookie sau khi nhận Set-Cookie xóa của đăng xuất).
    reused = client.get("/api/v1/auth/me", headers={"Cookie": f"ipr_session={old_cookie}"})
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "session_expired"


def test_write_without_csrf_header_is_403(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    login(client, EMAIL_A, PASSWORD_A)
    response = client.post("/api/v1/portfolios", json={"name": "Thiếu CSRF"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
    logout = client.post("/api/v1/auth/logout")
    assert logout.status_code == 403
    assert logout.json()["error"]["code"] == "csrf_failed"


def test_write_with_wrong_csrf_is_403_for_post_put_patch(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    login(client, EMAIL_A, PASSWORD_A)
    bad = csrf_headers("token-sai-khong-khop")
    assert client.post("/api/v1/portfolios", json={"name": "A"}, headers=bad).status_code == 403
    assert client.put("/api/v1/profile/risk", json={}, headers=bad).status_code == 403
    assert client.patch("/api/v1/portfolios/00000000-0000-4000-8000-000000000000", json={"name": "B"}, headers=bad).status_code == 403


def test_csrf_token_of_session_a_does_not_work_for_session_b(new_client: Callable[..., TestClient]) -> None:
    client_a = new_client()
    client_b = new_client()
    register(client_a, EMAIL_A, PASSWORD_A)
    register(client_b, EMAIL_B, PASSWORD_B)
    token_a = login(client_a, EMAIL_A, PASSWORD_A).json()["csrf_token"]
    login(client_b, EMAIL_B, PASSWORD_B)
    response = client_b.post("/api/v1/portfolios", json={"name": "Của B"}, headers=csrf_headers(token_a))
    assert response.status_code == 403


def test_csrf_token_is_hmac_of_session_id_not_stored_in_db(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    token = login(client, EMAIL_A, PASSWORD_A).json()["csrf_token"]
    session_id = db_session.execute(text("select id from sessions order by created_at desc limit 1")).scalar_one()
    assert token == csrf_token_for(TEST_SECRET, str(session_id))
    columns = {
        row[0]
        for row in db_session.execute(
            text("select column_name from information_schema.columns where table_name = 'sessions'")
        )
    }
    assert "csrf_token_hash" not in columns
    assert "csrf_token" not in columns


def test_session_last_seen_updates_at_most_once_per_minute(
    new_client: Callable[..., TestClient], clock: FakeClock, db_session: Session
) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    login(client, EMAIL_A, PASSWORD_A)
    first = db_session.execute(text("select last_seen_at from sessions")).scalar_one()
    client.get("/api/v1/auth/me")  # cùng thời điểm, chưa đủ 1 phút
    same = db_session.execute(text("select last_seen_at from sessions")).scalar_one()
    assert same == first
    clock.advance(seconds=SESSION_TOUCH_INTERVAL.total_seconds())
    client.get("/api/v1/auth/me")
    later = db_session.execute(text("select last_seen_at from sessions")).scalar_one()
    assert later > first


# ---------------------------------------------------------------- Origin (đăng ký, đăng nhập)


@pytest.mark.parametrize("origin", ["https://evil.example.com", "http://127.0.0.1:9999"])
def test_foreign_origin_is_rejected_on_register_and_login(new_client: Callable[..., TestClient], origin: str) -> None:
    client = new_client()
    register(client, EMAIL_A, PASSWORD_A)
    reg = register(client, EMAIL_B, PASSWORD_B, origin=origin)
    assert reg.status_code == 403
    assert reg.json()["error"]["code"] == "csrf_failed"
    log = login(client, EMAIL_A, PASSWORD_A, origin=origin)
    assert log.status_code == 403
    assert log.json()["error"]["code"] == "csrf_failed"


def test_missing_origin_is_allowed_on_register_and_login(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    assert register(client, EMAIL_A, PASSWORD_A).status_code == 201
    assert login(client, EMAIL_A, PASSWORD_A).status_code == 200


def test_allowed_origin_is_accepted(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    assert register(client, EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201


def test_register_and_login_helper_round_trip(new_client: Callable[..., TestClient]) -> None:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    assert token


# ---------------------------------------------------------------- tài khoản bị vô hiệu hóa (QA-003)


def test_inactive_account_runs_one_password_verify_before_401(
    new_client: Callable[..., TestClient], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core import security as security_module

    assert register(new_client(), EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    db_session.execute(text("update users set is_active = false where email = :e"), {"e": EMAIL_A})
    db_session.commit()

    calls: list[str] = []
    real_verify = security_module.verify_password

    def counting_verify(stored_hash: str, password: str) -> bool:
        calls.append(stored_hash)
        return real_verify(stored_hash, password)

    monkeypatch.setattr(security_module, "verify_password", counting_verify)
    response = login(new_client(), EMAIL_A, PASSWORD_A, origin=TEST_ORIGIN)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert len(calls) == 1


def test_foreign_origin_403_matches_contract_for_register_and_login(new_client: Callable[..., TestClient]) -> None:
    from tests.contract import assert_matches_contract

    client = new_client()
    register_response = register(client, EMAIL_A, PASSWORD_A, origin="https://trang-la.example.com")
    assert register_response.status_code == 403
    assert register_response.json()["error"]["code"] == "csrf_failed"
    assert_matches_contract("registerUser", 403, register_response)

    login_response = login(client, EMAIL_A, PASSWORD_A, origin="https://trang-la.example.com")
    assert login_response.status_code == 403
    assert_matches_contract("loginUser", 403, login_response)
