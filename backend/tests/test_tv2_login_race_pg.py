"""V2S-C · F1: đăng nhập không cấp phiên khi tài khoản đổi trong lúc băm. Cần PostgreSQL (DATABASE_URL_TEST).

Thứ tự trong login(): đọc người dùng, rollback, băm (verify_password), rồi SELECT ... FOR UPDATE.
Giữa hai bước đó, một yêu cầu khác có thể vô hiệu hóa tài khoản hoặc đổi mật khẩu. Các ca dưới đây
mô phỏng đúng khoảng giữa đó bằng cách bọc verify_password và ghi DB từ phiên riêng.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.services import auth as auth_service
from tests.conftest import PASSWORD_A, PASSWORD_B, TEST_ORIGIN
from tests.helpers import login, register

pytestmark = pytest.mark.postgres

EMAIL = "f1.race@example.com"


def _patch_verify_with_race(monkeypatch: pytest.MonkeyPatch, race: Callable[[], None]) -> None:
    """Chạy verify thật, rồi thực hiện một thay đổi từ yêu cầu khác trước khi trả kết quả."""
    real_verify = auth_service.verify_password

    def racing_verify(stored_hash: str, password: str) -> bool:
        ok = real_verify(stored_hash, password)
        race()
        return ok

    monkeypatch.setattr(auth_service, "verify_password", racing_verify)


def _session_count(db: Session) -> int:
    db.rollback()
    return int(db.execute(text("select count(*) from sessions")).scalar_one())


def _last_login_failed_reason(db: Session) -> str | None:
    db.rollback()
    return db.execute(
        text(
            "select details->>'reason' from audit_logs where action = 'auth.login_failed' "
            "order by id desc limit 1"
        )
    ).scalar_one_or_none()


def test_control_unchanged_account_still_logs_in(new_client: Callable[..., TestClient], db_session: Session,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    assert register(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    _patch_verify_with_race(monkeypatch, lambda: None)
    response = login(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN)
    assert response.status_code == 200
    assert _session_count(db_session) == 1


def test_deactivated_during_hashing_is_401_without_session(
    new_client: Callable[..., TestClient], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert register(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    db_session.rollback()

    def deactivate() -> None:
        db_session.execute(text("update users set is_active = false where email = :e"), {"e": EMAIL})
        db_session.commit()

    _patch_verify_with_race(monkeypatch, deactivate)
    response = login(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert _session_count(db_session) == 0
    assert _last_login_failed_reason(db_session) == "inactive"


def test_password_changed_during_hashing_is_401_without_session(
    new_client: Callable[..., TestClient], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert register(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    db_session.rollback()
    new_hash = hash_password(PASSWORD_B)

    def change_password() -> None:
        db_session.execute(
            text("update users set password_hash = :h where email = :e"), {"h": new_hash, "e": EMAIL}
        )
        db_session.commit()

    _patch_verify_with_race(monkeypatch, change_password)
    response = login(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert _session_count(db_session) == 0
    assert _last_login_failed_reason(db_session) == "credentials_changed"
