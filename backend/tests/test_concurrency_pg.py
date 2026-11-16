"""Kiểm tra đồng thời thật (QA-001, QA-002): khóa đăng nhập và đăng ký trùng email. Cần PostgreSQL.

Mỗi yêu cầu chạy trong một luồng riêng với TestClient riêng (cookie jar riêng), gửi cùng lúc tới cùng một cơ sở dữ liệu.
"""

from __future__ import annotations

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


@pytest.mark.parametrize("run", [1, 2, 3])
def test_parallel_wrong_passwords_lock_exactly_at_max_attempts(
    run: int,
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    email = f"khoa-song-song-{run}@example.com"
    setup = new_client()
    assert register(setup, email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201

    clients = [new_client() for _ in range(PARALLEL)]
    responses = _run_parallel(
        [lambda c=c: login(c, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for c in clients]
    )

    counted = _codes(responses)
    assert counted == Counter({(401, "invalid_credentials"): 5, (429, "too_many_attempts"): PARALLEL - 5}), counted
    assert not any(r.status_code >= 500 for r in responses)

    db_session.expire_all()
    failed, locked_until = _account(db_session, email)
    assert failed == 5
    assert locked_until is not None

    after = login(new_client(), email, PASSWORD_A, origin=TEST_ORIGIN)
    assert after.status_code == 429
    assert after.json()["error"]["code"] == "too_many_attempts"


def test_parallel_mixed_correct_and_wrong_never_returns_wrong_result(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    email = f"hon-hop-{uuid.uuid4().hex[:8]}@example.com"
    setup = new_client()
    assert register(setup, email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201

    clients = [new_client() for _ in range(PARALLEL)]
    passwords = [PASSWORD_A] + [WRONG_PASSWORD] * (PARALLEL - 1)
    responses = _run_parallel(
        [lambda c=c, p=p: login(c, email, p, origin=TEST_ORIGIN) for c, p in zip(clients, passwords, strict=True)]
    )

    correct_response = responses[0]
    assert correct_response.status_code in (200, 429), correct_response.text
    wrong_responses = responses[1:]
    assert all(r.status_code in (401, 429) for r in wrong_responses), _codes(wrong_responses)
    assert not any(r.status_code >= 500 for r in responses)


def test_parallel_registration_same_email_creates_exactly_one_account(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    email = f"dang-ky-song-song-{uuid.uuid4().hex[:8]}@example.com"
    clients = [new_client() for _ in range(REGISTER_PARALLEL)]
    responses = _run_parallel(
        [lambda c=c: register(c, email, PASSWORD_A, origin=TEST_ORIGIN) for c in clients]
    )

    counted = _codes(responses)
    assert counted == Counter({(201, None): 1, (409, "email_already_registered"): REGISTER_PARALLEL - 1}), counted
    assert not any(r.status_code >= 500 for r in responses)

    db_session.expire_all()
    users = db_session.execute(text("select count(*) from users where email = :e"), {"e": email}).scalar_one()
    assert users == 1
    registered_rows = db_session.execute(
        text("select count(*) from audit_logs where action = 'auth.registered' and entity_id in "
             "(select id::text from users where email = :e)"),
        {"e": email},
    ).scalar_one()
    assert registered_rows == 1


def test_parallel_requests_do_not_time_out_on_connection_pool(
    new_client: Callable[..., TestClient],
) -> None:
    """40 yêu cầu chờ khóa cùng lúc không được gây timeout hay 500 do hết kết nối."""
    email = f"pool-{uuid.uuid4().hex[:8]}@example.com"
    assert register(new_client(), email, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    clients = [new_client() for _ in range(PARALLEL)]
    responses = _run_parallel([lambda c=c: login(c, email, WRONG_PASSWORD, origin=TEST_ORIGIN) for c in clients])
    assert not any(r.status_code >= 500 for r in responses)
    assert all(r.status_code in (401, 429) for r in responses)
