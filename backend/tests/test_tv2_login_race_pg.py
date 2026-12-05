"""V2S-C · F1: đăng nhập không cấp phiên khi tài khoản đổi trong lúc băm. Cần PostgreSQL (DATABASE_URL_TEST).

Thứ tự trong login(): đọc người dùng, rollback, băm (verify_password), rồi SELECT ... FOR UPDATE.
Giữa hai bước đó, một yêu cầu khác có thể vô hiệu hóa tài khoản hoặc đổi mật khẩu. Các ca dưới đây
mô phỏng đúng khoảng giữa đó bằng cách bọc verify_password và ghi DB từ phiên riêng.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import Future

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


WAIT_SECONDS = 20.0


def _start(call: Callable[[], object]) -> Future:
    """Chạy trên luồng daemon để một yêu cầu bị treo không giữ tiến trình pytest."""
    future: Future = Future()

    def run() -> None:
        try:
            future.set_result(call())
        except BaseException as exc:  # báo lỗi về luồng chính
            future.set_exception(exc)

    threading.Thread(target=run, daemon=True).start()
    return future


def _wait_for_blocked_backend(db: Session) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        db.rollback()
        waiting = db.execute(
            text(
                "select count(*) from pg_stat_activity "
                "where datname = current_database() and wait_event_type = 'Lock'"
            )
        ).scalar_one()
        db.rollback()
        if waiting:
            return
        time.sleep(0.05)
    raise AssertionError("không thấy yêu cầu nào chờ khóa")


def _set_active(db: Session, active: bool) -> None:
    db.execute(text("update users set is_active = :a where email = :e"), {"a": active, "e": EMAIL})
    db.commit()


@pytest.mark.parametrize(
    ("prior_failures", "expected_statuses", "expected_count", "expected_locked_audits"),
    [(0, (401, 401), 2, []), (4, (401, 429), 5, ["attempt_while_locked", "max_attempts_reached"])],
    ids=["duoi-nguong", "cham-nguong"],
)
def test_deactivation_race_between_both_inactive_paths_does_not_deadlock(
    new_client: Callable[..., TestClient],
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    prior_failures: int,
    expected_statuses: tuple[int, int],
    expected_count: int,
    expected_locked_audits: list[str],
) -> None:
    """A đọc thấy tài khoản còn hoạt động rồi băm; trong lúc đó tài khoản bị vô hiệu hóa và B đi nhánh
    vô hiệu hóa từ đầu. Hai đường phải lấy khóa cùng thứ tự, không đường nào bị PostgreSQL hủy vì deadlock.

    Hai chỗ băm: hai yêu cầu chạy song song như trên hai tiến trình web.
    """
    assert register(new_client(), EMAIL, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    if prior_failures:
        _set_active(db_session, False)
        for _ in range(prior_failures):
            failed = login(new_client(login_hash_concurrency=2), EMAIL, PASSWORD_A, origin=TEST_ORIGIN)
            assert failed.status_code == 401
        _set_active(db_session, True)
    db_session.execute(text("delete from audit_logs"))
    db_session.commit()

    a_hashing, a_release, b_holds_counter, b_release = (threading.Event() for _ in range(4))
    real_verify = auth_service.verify_password
    real_record = auth_service.audit.record

    def paused_verify(stored_hash: str, password: str) -> bool:
        ok = real_verify(stored_hash, password)
        a_hashing.set()
        assert a_release.wait(WAIT_SECONDS)
        return ok

    def paused_record(db: Session, **kwargs: object) -> None:
        if kwargs["action"] == "auth.login_failed" and not b_holds_counter.is_set():
            b_holds_counter.set()
            assert b_release.wait(WAIT_SECONDS)
        real_record(db, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(auth_service, "verify_password", paused_verify)
    monkeypatch.setattr(auth_service.audit, "record", paused_record)
    client_a = new_client(login_hash_concurrency=2)
    client_b = new_client(login_hash_concurrency=2)

    try:
        request_a = _start(lambda: login(client_a, EMAIL, PASSWORD_A, origin=TEST_ORIGIN))
        assert a_hashing.wait(WAIT_SECONDS)
        _set_active(db_session, False)
        request_b = _start(lambda: login(client_b, EMAIL, PASSWORD_A, origin=TEST_ORIGIN))
        assert b_holds_counter.wait(WAIT_SECONDS)
        a_release.set()
        _wait_for_blocked_backend(db_session)
    finally:
        a_release.set()
        b_release.set()
    response_b = request_b.result(timeout=WAIT_SECONDS)
    response_a = request_a.result(timeout=WAIT_SECONDS)

    assert (response_b.status_code, response_a.status_code) == expected_statuses
    assert _session_count(db_session) == 0
    assert db_session.execute(text("select failed_count from login_attempts")).scalar_one() == expected_count
    assert db_session.execute(text("select failed_login_count from users")).scalar_one() == 0
    audits = db_session.execute(
        text("select action, details->>'reason' from audit_logs order by 1, 2")
    ).all()
    failed_reasons = [reason for action, reason in audits if action == "auth.login_failed"]
    assert failed_reasons == ["inactive"] * (1 if prior_failures else 2)
    assert [reason for action, reason in audits if action == "auth.login_locked"] == expected_locked_audits
