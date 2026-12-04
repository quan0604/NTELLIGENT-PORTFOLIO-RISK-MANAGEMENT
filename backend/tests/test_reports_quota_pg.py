"""6b: giới hạn tạo báo cáo 20 lần / 10 phút mỗi người dùng. Cần PostgreSQL (DATABASE_URL_TEST).

Quy tắc: chỉ lần qua được kiểm thân mới đếm (422 không tính); lần 429 không ghi và không kéo dài cửa sổ;
mỗi người dùng một hạn mức riêng; các yêu cầu song song không vượt được hạn mức.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.reports import REPORT_RATE_LIMIT
from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

PORTFOLIOS = "/api/v1/portfolios"
OPENAPI = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "openapi.yaml"
D1, D8 = "2026-11-02", "2026-11-11"
VALID = {"period_kind": "custom", "period_start": D1, "period_end": D8, "format": "pdf"}
BAD_FORMAT = {**VALID, "format": "docx"}
WINDOW_SECONDS = 600


def _login(new_client: Callable[..., TestClient], email: str) -> tuple[TestClient, str, str]:
    client = new_client()
    token = register_and_login(client, email, PASSWORD_A)
    created = client.post(PORTFOLIOS, json={"name": "Quota báo cáo", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return client, token, str(created.json()["id"])


def _post(client: TestClient, token: str, pid: str, body: dict[str, Any] | None = None) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/reports", json=VALID if body is None else body, headers=csrf_headers(token)
    )


def _attempts_of(db: Session, email: str) -> int:
    db.rollback()
    return int(
        db.execute(
            text(
                "select count(*) from audit_logs al join users u on u.id = al.actor_user_id "
                "where u.email = :e and al.action = 'report.create_attempt'"
            ),
            {"e": email},
        ).scalar_one()
    )


def _jobs_of(db: Session, email: str) -> int:
    db.rollback()
    return int(
        db.execute(
            text("select count(*) from report_jobs rj join users u on u.id = rj.created_by where u.email = :e"),
            {"e": email},
        ).scalar_one()
    )


def test_twenty_creates_pass_then_429_with_retry_after(new_client: Callable[..., TestClient], db_session: Session) -> None:
    email = "quota.report@example.com"
    client, token, pid = _login(new_client, email)
    for _ in range(REPORT_RATE_LIMIT):
        assert _post(client, token, pid).status_code == 202

    blocked = _post(client, token, pid)
    assert blocked.status_code == 429, blocked.text
    error = blocked.json()["error"]
    assert error["code"] == "rate_limited"
    assert error["retry_after_seconds"] >= 1
    assert blocked.headers["Retry-After"] == str(error["retry_after_seconds"])
    # Lần 429 bị rollback: không thêm dòng audit và không thêm báo cáo.
    assert _attempts_of(db_session, email) == REPORT_RATE_LIMIT
    assert _jobs_of(db_session, email) == REPORT_RATE_LIMIT


def test_invalid_bodies_do_not_count_toward_the_limit(new_client: Callable[..., TestClient], db_session: Session) -> None:
    email = "quota.report.422@example.com"
    client, token, pid = _login(new_client, email)
    for _ in range(REPORT_RATE_LIMIT + 5):
        assert _post(client, token, pid, BAD_FORMAT).status_code == 422
    assert _attempts_of(db_session, email) == 0
    for _ in range(REPORT_RATE_LIMIT):
        assert _post(client, token, pid).status_code == 202
    assert _attempts_of(db_session, email) == REPORT_RATE_LIMIT


def test_other_user_is_not_blocked_by_my_quota(new_client: Callable[..., TestClient]) -> None:
    client_a, token_a, pid_a = _login(new_client, "quota.report.a@example.com")
    for _ in range(REPORT_RATE_LIMIT):
        assert _post(client_a, token_a, pid_a).status_code == 202
    assert _post(client_a, token_a, pid_a).status_code == 429

    client_b, token_b, pid_b = _login(new_client, "quota.report.b@example.com")
    assert _post(client_b, token_b, pid_b).status_code == 202


def test_sliding_window_frees_one_slot_at_a_time(new_client: Callable[..., TestClient], clock: Any) -> None:
    client, token, pid = _login(new_client, "quota.report.window@example.com")
    for _ in range(10):
        assert _post(client, token, pid).status_code == 202
    clock.advance(seconds=300)
    for _ in range(10):
        assert _post(client, token, pid).status_code == 202
    blocked = _post(client, token, pid)
    assert blocked.status_code == 429
    # Lần đầu tiên (t0) hết hạn lúc t0 + 600 s, tức là sau 300 s nữa.
    assert blocked.json()["error"]["retry_after_seconds"] == WINDOW_SECONDS - 300
    clock.advance(seconds=WINDOW_SECONDS - 301)
    assert _post(client, token, pid).status_code == 429
    clock.advance(seconds=1)
    assert _post(client, token, pid).status_code == 202


def test_concurrent_creates_never_exceed_the_limit(
    new_client: Callable[..., TestClient], db_session: Session
) -> None:
    email = "quota.report.concurrent@example.com"
    client, token, pid = _login(new_client, email)
    parallel = REPORT_RATE_LIMIT + 5
    barrier = threading.Barrier(parallel)
    statuses: list[int] = [0] * parallel
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            barrier.wait()
            statuses[index] = _post(client, token, pid).status_code
        except BaseException as exc:  # báo lỗi về luồng chính
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(parallel)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert not errors, errors
    assert sorted(statuses) == [202] * REPORT_RATE_LIMIT + [429] * 5
    assert _attempts_of(db_session, email) == REPORT_RATE_LIMIT
    assert _jobs_of(db_session, email) == REPORT_RATE_LIMIT


def test_openapi_documents_429_with_retry_after_for_create_report() -> None:
    spec = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))
    response = spec["paths"]["/api/v1/portfolios/{portfolio_id}/reports"]["post"]["responses"]["429"]
    assert "Retry-After" in response["headers"]
