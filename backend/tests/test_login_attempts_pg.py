"""Bộ đếm đăng nhập sai dùng chung cho ba loại tài khoản (T17-IMP-3).

- Tài khoản có thật đang hoạt động giữ users.failed_login_count/locked_until.
- Email chưa đăng ký và tài khoản bị vô hiệu hóa dùng bảng login_attempts (khóa HMAC của email).
- Ba loại phải cho cùng chuỗi 401 x 5 rồi 429, cùng thân lỗi và cùng retry_after_seconds.
"""

from __future__ import annotations

import json
import uuid
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import login_attempt_key
from app.db.models import LoginAttempt
from tests.conftest import PASSWORD_A, TEST_ORIGIN, TEST_SECRET
from tests.helpers import login, register

pytestmark = pytest.mark.postgres

WRONG_PASSWORD = "sai-mat-khau-t17-impl3"
LOCK_SECONDS = 15 * 60  # login_lock_minutes mặc định trong conftest.settings_factory
PARALLEL = 40
MAX_ATTEMPTS = 5
KINDS = ("active", "unknown", "inactive")


def _error_without_request_id(response: Any) -> dict[str, Any]:
    error = dict(response.json()["error"])
    error.pop("request_id", None)
    return error


def _prepare(kind: str, client: TestClient, email: str, db: Session) -> None:
    if kind in ("active", "inactive"):
        assert register(client, email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    if kind == "inactive":
        db.execute(text("update users set is_active = false where email = :e"), {"e": email})
        db.commit()


def _run_parallel(calls: list[Callable[[], Any]]) -> list[Any]:
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(call) for call in calls]
        return [future.result() for future in futures]


def test_three_account_kinds_lock_with_identical_responses(
    new_client: Callable[..., TestClient], db_session: Session, clock: Any
) -> None:
    cases: list[tuple[str, str, TestClient, dict[str, Any], dict[str, Any]]] = []
    for kind in KINDS:
        client = new_client()
        email = f"{kind}-{uuid.uuid4().hex[:8]}@example.com"
        _prepare(kind, client, email, db_session)

        unauthorized = [
            login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for _ in range(MAX_ATTEMPTS)
        ]
        assert [response.status_code for response in unauthorized] == [401] * MAX_ATTEMPTS
        bodies = [_error_without_request_id(response) for response in unauthorized]
        assert bodies == [bodies[0]] * MAX_ATTEMPTS, (kind, bodies)

        locked = login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN)
        assert locked.status_code == 429, (kind, locked.text)
        error = locked.json()["error"]
        assert error["code"] == "too_many_attempts"
        retry = error["retry_after_seconds"]
        assert LOCK_SECONDS - 1 <= retry <= LOCK_SECONDS, (kind, retry)
        assert locked.headers["Retry-After"] == str(retry), kind
        cases.append((kind, email, client, bodies[0], error))

    # Cùng thân 401 và cùng code/message 429 giữa ba loại; retry lệch tối đa 1 giây.
    assert len({json.dumps(case[3], sort_keys=True) for case in cases}) == 1
    assert len({(case[4]["code"], case[4]["message"]) for case in cases}) == 1
    retries = [case[4]["retry_after_seconds"] for case in cases]
    assert max(retries) - min(retries) <= 1

    # Qua thời gian khóa: lần kế tiếp trả 401 và bộ đếm bắt đầu lại từ 0.
    clock.advance(seconds=LOCK_SECONDS)
    for kind, email, client, _, _ in cases:
        statuses = [login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN).status_code for _ in range(MAX_ATTEMPTS)]
        assert statuses == [401] * MAX_ATTEMPTS, (kind, statuses)
        assert login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN).status_code == 429, kind


@pytest.mark.parametrize("run", [1, 2, 3, 4, 5])
def test_parallel_unknown_email_counts_exactly(
    run: int, new_client: Callable[..., TestClient], db_session: Session
) -> None:
    email = f"chua-dang-ky-{run}-{uuid.uuid4().hex[:8]}@example.com"
    clients = [new_client() for _ in range(PARALLEL)]
    responses = _run_parallel(
        [lambda client=client: login(client, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for client in clients]
    )

    counted = Counter(
        (
            response.status_code,
            response.json()["error"]["code"] if response.status_code >= 400 else None,
        )
        for response in responses
    )
    expected = Counter(
        {(401, "invalid_credentials"): MAX_ATTEMPTS, (429, "too_many_attempts"): PARALLEL - MAX_ATTEMPTS}
    )
    assert counted == expected, counted
    assert not any(response.status_code >= 500 for response in responses)

    db_session.expire_all()
    row = db_session.scalar(
        select(LoginAttempt).where(LoginAttempt.key_hash == login_attempt_key(TEST_SECRET, email))
    )
    assert row is not None
    assert row.failed_count == MAX_ATTEMPTS
    assert row.locked_until is not None


def test_email_never_appears_in_login_attempts_or_audit_logs(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    unknown_email = f"khong-duoc-luu-{uuid.uuid4().hex[:8]}@example.com"
    active_email = f"co-that-{uuid.uuid4().hex[:8]}@example.com"
    unknown_client = new_client()
    active_client = new_client()
    assert register(active_client, active_email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201

    for _ in range(MAX_ATTEMPTS + 1):
        assert login(unknown_client, unknown_email, WRONG_PASSWORD, origin=TEST_ORIGIN).status_code in (401, 429)
    for _ in range(MAX_ATTEMPTS + 1):
        assert login(active_client, active_email, WRONG_PASSWORD, origin=TEST_ORIGIN).status_code in (401, 429)

    db_session.expire_all()
    attempts_text = "\n".join(
        db_session.execute(text("select to_jsonb(t)::text from login_attempts t")).scalars().all()
    )
    audit_text = "\n".join(
        db_session.execute(text("select to_jsonb(t)::text from audit_logs t")).scalars().all()
    )
    assert unknown_email not in attempts_text
    assert unknown_email not in audit_text
    assert active_email not in attempts_text
    assert active_email not in audit_text

    # Đối chứng dương: email có thật vẫn nằm trong bảng users.
    assert (
        db_session.execute(text("select count(*) from users where email = :e"), {"e": active_email}).scalar_one()
        == 1
    )

    reasons = db_session.execute(
        text("select action, details->>'reason' from audit_logs where action like 'auth.login%' order by id")
    ).all()
    assert ("auth.login_failed", "unknown_email") in reasons
    assert ("auth.login_locked", "max_attempts_reached") in reasons
    assert ("auth.login_locked", "attempt_while_locked") in reasons
