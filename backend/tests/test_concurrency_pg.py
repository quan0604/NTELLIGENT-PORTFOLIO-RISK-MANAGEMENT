"""Kiểm tra đồng thời thật (QA-001, QA-002, và củng cố sau QA vòng 2 / G6). Cần PostgreSQL.

Mỗi yêu cầu chạy trong một luồng riêng với TestClient riêng (cookie jar riêng), gửi cùng lúc tới cùng một
cơ sở dữ liệu. Các ca đối chiếu phản hồi HTTP với nhật ký kiểm toán (audit_logs) và với users, nên một
yêu cầu bị mất hoặc ghi đè bộ đếm sẽ làm ca đỏ.
"""

from __future__ import annotations

import time
import uuid
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_A, TEST_ORIGIN
from tests.helpers import login, register

pytestmark = pytest.mark.postgres

PARALLEL = 40
REGISTER_PARALLEL = 20
MAX_ATTEMPTS = 5  # LOGIN_MAX_ATTEMPTS trong conftest.settings_factory
POOL_DEADLINE_SECONDS = 30
WRONG_PASSWORD = "sai-mat-khau-thu-nghiem"


def _run_parallel(calls: list[Callable[[], Any]]) -> list[Any]:
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(call) for call in calls]
        return [future.result() for future in futures]


def _codes(responses: list[Any]) -> Counter[tuple[int, str | None]]:
    counted: Counter[tuple[int, str | None]] = Counter()
    for response in responses:
        code = None
        if response.status_code >= 400:
            code = response.json()["error"]["code"]
        counted[(response.status_code, code)] += 1
    return counted


def _account(db: Session, email: str) -> tuple[int, object]:
    row = db.execute(
        text("select failed_login_count, locked_until from users where email = :email"), {"email": email}
    ).one()
    return int(row[0]), row[1]


def _ledger(db: Session, email: str) -> list[tuple[str, str | None]]:
    """Nhật ký đăng nhập của một tài khoản, theo thứ tự ghi (audit_logs.id tăng dần)."""
    rows = db.execute(
        text(
            "select a.action, a.details->>'reason' from audit_logs a join users u on u.id = a.actor_user_id"
            " where u.email = :e and a.action like 'auth.login%' order by a.id"
        ),
        {"e": email},
    ).all()
    return [(str(r[0]), r[1]) for r in rows]


def _failures_since_last_success(ledger: list[tuple[str, str | None]]) -> int:
    count = 0
    for action, reason in ledger:
        if action == "auth.login_succeeded":
            count = 0
        elif action == "auth.login_failed" and reason == "wrong_password":
            count += 1
    return count


@pytest.mark.parametrize("run", [1, 2, 3])
def test_parallel_wrong_passwords_lock_exactly_at_max_attempts(
    run: int,
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    email = f"khoa-song-song-{run}@example.com"
    assert register(new_client(), email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201

    clients = [new_client() for _ in range(PARALLEL)]
    responses = _run_parallel([lambda c=c: login(c, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for c in clients])

    counted = _codes(responses)
    expected = Counter({(401, "invalid_credentials"): MAX_ATTEMPTS, (429, "too_many_attempts"): PARALLEL - MAX_ATTEMPTS})
    assert counted == expected, counted
    assert not any(r.status_code >= 500 for r in responses)

    db_session.expire_all()
    failed, locked_until = _account(db_session, email)
    assert failed == MAX_ATTEMPTS
    assert locked_until is not None

    after = login(new_client(), email, PASSWORD_A, origin=TEST_ORIGIN)
    assert after.status_code == 429
    assert after.json()["error"]["code"] == "too_many_attempts"


def test_parallel_mixed_correct_and_wrong_is_consistent_with_ledger(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    """1 yêu cầu đúng và 39 sai song song trên tài khoản chưa khóa.

    Khẳng định: không 5xx; chỉ yêu cầu đúng (vị trí 0) được 200; số 401 khớp số lần sai ghi trong nhật ký;
    số 429 khớp số lần bị chặn ghi trong nhật ký; bộ đếm và locked_until khớp nhật ký.
    Nếu yêu cầu đúng bị chặn (429) thì đúng MAX_ATTEMPTS lần 401 đã xảy ra trước đó.
    Nếu yêu cầu đúng thành công, bộ đếm được đặt lại nên có thể có tối đa 2*MAX-1 lần 401 trong tổng.
    """
    email = f"hon-hop-{uuid.uuid4().hex[:8]}@example.com"
    assert register(new_client(), email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201

    clients = [new_client() for _ in range(PARALLEL)]
    passwords = [PASSWORD_A] + [WRONG_PASSWORD] * (PARALLEL - 1)
    responses = _run_parallel(
        [lambda c=c, p=p: login(c, email, p, origin=TEST_ORIGIN) for c, p in zip(clients, passwords, strict=True)]
    )

    assert not any(r.status_code >= 500 for r in responses), _codes(responses)
    correct_status = responses[0].status_code
    assert correct_status in (200, 429), responses[0].text
    assert all(r.status_code in (401, 429) for r in responses[1:]), _codes(responses[1:])

    n401 = sum(1 for r in responses if r.status_code == 401)
    n429 = sum(1 for r in responses if r.status_code == 429)
    if correct_status == 429:
        assert n401 == MAX_ATTEMPTS, _codes(responses)
    else:
        assert n401 <= 2 * MAX_ATTEMPTS - 1, _codes(responses)

    db_session.expire_all()
    ledger = _ledger(db_session, email)
    wrong_logged = sum(1 for a, r in ledger if a == "auth.login_failed" and r == "wrong_password")
    locked_logged = sum(1 for a, r in ledger if a == "auth.login_locked" and r == "attempt_while_locked")
    succeeded_logged = sum(1 for a, _ in ledger if a == "auth.login_succeeded")

    assert wrong_logged == n401
    assert locked_logged == n429
    assert succeeded_logged == (1 if correct_status == 200 else 0)

    failed, locked_until = _account(db_session, email)
    assert failed == _failures_since_last_success(ledger)
    assert (locked_until is not None) == (failed >= MAX_ATTEMPTS)


def test_parallel_registration_same_email_creates_exactly_one_account(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    email = f"dang-ky-song-song-{uuid.uuid4().hex[:8]}@example.com"
    clients = [new_client() for _ in range(REGISTER_PARALLEL)]
    responses = _run_parallel([lambda c=c: register(c, email, PASSWORD_A, origin=TEST_ORIGIN) for c in clients])

    counted = _codes(responses)
    assert counted == Counter({(201, None): 1, (409, "email_already_registered"): REGISTER_PARALLEL - 1}), counted
    assert not any(r.status_code >= 500 for r in responses)

    db_session.expire_all()
    users = db_session.execute(text("select count(*) from users where email = :e"), {"e": email}).scalar_one()
    assert users == 1
    registered_rows = db_session.execute(
        text(
            "select count(*) from audit_logs where action = 'auth.registered' and entity_id in "
            "(select id::text from users where email = :e)"
        ),
        {"e": email},
    ).scalar_one()
    assert registered_rows == 1


def test_parallel_requests_wait_for_lock_without_pool_timeout_and_counter_is_exact(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    """40 yêu cầu sai chờ khóa cùng lúc: không 5xx, không timeout, và bộ đếm dừng đúng ở MAX_ATTEMPTS."""
    email = f"pool-{uuid.uuid4().hex[:8]}@example.com"
    assert register(new_client(), email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    clients = [new_client() for _ in range(PARALLEL)]

    started = time.monotonic()
    responses = _run_parallel([lambda c=c: login(c, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for c in clients])
    elapsed = time.monotonic() - started

    assert elapsed < POOL_DEADLINE_SECONDS, elapsed
    assert not any(r.status_code >= 500 for r in responses)
    assert _codes(responses) == Counter(
        {(401, "invalid_credentials"): MAX_ATTEMPTS, (429, "too_many_attempts"): PARALLEL - MAX_ATTEMPTS}
    )
    db_session.expire_all()
    failed, locked_until = _account(db_session, email)
    assert failed == MAX_ATTEMPTS
    assert locked_until is not None

