"""V2B2 · E3 trên PostgreSQL: quota tải lên theo người dùng.

Kiểm: tệp 413/422 không tính vào quota, người dùng khác không bị ảnh hưởng, cửa sổ trượt hết hạn đúng lúc, yêu cầu
đồng thời không vượt quá 20 lô, và payload 429 khớp định nghĩa trong docs/hop-dong/openapi.yaml. Dữ liệu mô phỏng.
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

from app.services.imports import IMPORT_RATE_LIMIT, seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

OPENAPI = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "openapi.yaml"
HEADER = "external_id,trade_date,type,symbol,exchange,quantity,price,amount,fee,tax,currency,note"
VALID = f"{HEADER}\nQ1,2026-11-02,deposit,,,,,1000,,,VND,quota\n".encode("utf-8")
WINDOW_SECONDS = 600


@pytest.fixture
def templates(db_session: Session) -> dict[str, int]:
    seed_market_demo(db_session, now=START)
    seed_import_templates(db_session)
    rows = db_session.execute(text("SELECT code, id FROM import_templates WHERE owner_user_id IS NULL")).all()
    return {code: int(template_id) for code, template_id in rows}


def _login(new_client: Callable[..., TestClient], email: str) -> tuple[TestClient, str, str]:
    client = new_client()
    token = register_and_login(client, email, PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "Quota", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return client, token, str(created.json()["id"])


def _upload(client: TestClient, token: str, pid: str, template_id: int, content: bytes) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": ("quota.csv", content, "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(token),
    )


def _batches_of(db: Session, user_email: str) -> int:
    return int(
        db.execute(
            text("SELECT count(*) FROM import_batches b JOIN users u ON u.id = b.created_by WHERE u.email = :e"),
            {"e": user_email},
        ).scalar_one()
    )


def _attempts_of(db: Session, user_email: str) -> int:
    return int(
        db.execute(
            text(
                "SELECT count(*) FROM audit_logs a JOIN users u ON u.id = a.actor_user_id"
                " WHERE u.email = :e AND a.action = 'import.upload_attempt'"
            ),
            {"e": user_email},
        ).scalar_one()
    )


def test_rejected_files_count_toward_the_quota(
    new_client: Callable[..., TestClient], templates: dict[str, int], db_session: Session
) -> None:
    email = "quota.errors@example.com"
    client, token, pid = _login(new_client, email)
    for _ in range(18):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    too_big = f"{HEADER}\n".encode("utf-8") + b"x" * (2 * 1024 * 1024)
    big = _upload(client, token, pid, templates["IPRM_STANDARD"], too_big)
    assert big.status_code == 413
    assert big.json()["error"]["code"] == "file_too_large"
    assert _attempts_of(db_session, email) == 19
    wrong = _upload(client, token, pid, templates["IPRM_STANDARD"], b"%PDF-1.4 noi dung")
    assert wrong.status_code == 422
    assert wrong.json()["error"]["details"][0]["code"] == "invalid_file_type"
    assert _attempts_of(db_session, email) == IMPORT_RATE_LIMIT
    # Hai lượt đã dùng cho 413 và 422: lần tải lên tiếp theo bị 429 dù tệp hợp lệ.
    blocked = _upload(client, token, pid, templates["IPRM_STANDARD"], VALID)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert _batches_of(db_session, email) == 18
    assert _attempts_of(db_session, email) == IMPORT_RATE_LIMIT


def test_unknown_template_422_counts_as_an_attempt(
    new_client: Callable[..., TestClient], templates: dict[str, int], db_session: Session
) -> None:
    email = "quota.template@example.com"
    client, token, pid = _login(new_client, email)
    response = _upload(client, token, pid, 999999, VALID)
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "unknown_template"
    assert _attempts_of(db_session, email) == 1
    assert _batches_of(db_session, email) == 0


def test_at_the_limit_quota_is_checked_before_the_file(
    new_client: Callable[..., TestClient], templates: dict[str, int], db_session: Session
) -> None:
    email = "quota.order@example.com"
    client, token, pid = _login(new_client, email)
    for _ in range(IMPORT_RATE_LIMIT):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    too_big = f"{HEADER}\n".encode("utf-8") + b"x" * (2 * 1024 * 1024)
    # Ở ngưỡng, quota được kiểm trước khi kiểm kích thước và nội dung tệp.
    assert _upload(client, token, pid, templates["IPRM_STANDARD"], too_big).status_code == 429
    wrong = _upload(client, token, pid, templates["IPRM_STANDARD"], b"%PDF-1.4 noi dung")
    assert wrong.status_code == 429
    assert wrong.json()["error"]["code"] == "rate_limited"
    # Yêu cầu bị 429 không được ghi và không kéo dài cửa sổ.
    assert _attempts_of(db_session, email) == IMPORT_RATE_LIMIT


def test_other_user_is_not_blocked_by_my_quota(
    new_client: Callable[..., TestClient], templates: dict[str, int], db_session: Session
) -> None:
    client, token, pid = _login(new_client, "quota.first@example.com")
    for _ in range(IMPORT_RATE_LIMIT):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 429
    other, other_token, other_pid = _login(new_client, "quota.second@example.com")
    assert _upload(other, other_token, other_pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    # Người dùng khác gửi tới danh mục không thuộc mình: 404 trước quota, không tính lần nào.
    not_mine = _upload(other, other_token, pid, templates["IPRM_STANDARD"], VALID)
    assert not_mine.status_code == 404
    assert _attempts_of(db_session, "quota.second@example.com") == 1


def test_sliding_window_frees_one_slot_at_a_time(
    new_client: Callable[..., TestClient], templates: dict[str, int], clock: Any
) -> None:
    client, token, pid = _login(new_client, "quota.window@example.com")
    for _ in range(10):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    clock.advance(seconds=300)
    for _ in range(10):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    blocked = _upload(client, token, pid, templates["IPRM_STANDARD"], VALID)
    assert blocked.status_code == 429
    # Lô đầu tiên (t0) hết hạn lúc t0 + 600 s, tức là sau 300 s nữa.
    assert blocked.json()["error"]["retry_after_seconds"] == 300
    clock.advance(seconds=299)
    assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 429
    clock.advance(seconds=1)
    # Đúng một ô trống: lô thứ 21 được nhận, sau đó đầy lại tới 20 và bị chặn.
    assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    for _ in range(IMPORT_RATE_LIMIT - 11):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 429


def test_concurrent_uploads_never_exceed_the_limit(
    new_client: Callable[..., TestClient], templates: dict[str, int], db_session: Session
) -> None:
    email = "quota.concurrent@example.com"
    client, token, pid = _login(new_client, email)
    parallel = IMPORT_RATE_LIMIT + 5
    barrier = threading.Barrier(parallel)
    statuses: list[int] = [0] * parallel
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            barrier.wait()
            statuses[index] = _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code
        except BaseException as exc:  # báo lỗi về luồng chính
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(parallel)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert not errors, errors
    assert sorted(statuses) == [202] * IMPORT_RATE_LIMIT + [429] * 5
    assert _batches_of(db_session, email) == IMPORT_RATE_LIMIT
    assert _attempts_of(db_session, email) == IMPORT_RATE_LIMIT


def test_concurrent_rejected_files_still_respect_the_limit(
    new_client: Callable[..., TestClient], templates: dict[str, int], db_session: Session
) -> None:
    # 413 và 422 đều được tính: 25 yêu cầu song song gồm 10 tệp lỗi và 15 tệp hợp lệ thì đúng 20 lượt được tới kiểm tra.
    email = "quota.mixed@example.com"
    client, token, pid = _login(new_client, email)
    bad = b"%PDF-1.4 noi dung"
    contents = [bad] * 10 + [VALID] * 15
    barrier = threading.Barrier(len(contents))
    statuses: list[int] = [0] * len(contents)
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            barrier.wait()
            statuses[index] = _upload(client, token, pid, templates["IPRM_STANDARD"], contents[index]).status_code
        except BaseException as exc:  # báo lỗi về luồng chính
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(len(contents))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert not errors, errors
    # Thứ tự tới không cố định nên chỉ kiểm số lượng: đúng 20 yêu cầu được kiểm tra (202 hoặc 422), 5 bị 429.
    assert statuses.count(429) == 5
    assert statuses.count(202) + statuses.count(422) == IMPORT_RATE_LIMIT
    assert set(statuses) <= {202, 422, 429}
    assert _batches_of(db_session, email) == statuses.count(202)
    assert _attempts_of(db_session, email) == IMPORT_RATE_LIMIT


def test_429_payload_matches_the_openapi_definition(
    new_client: Callable[..., TestClient], templates: dict[str, int]
) -> None:
    client, token, pid = _login(new_client, "quota.contract@example.com")
    for _ in range(IMPORT_RATE_LIMIT):
        assert _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).status_code == 202
    blocked = _upload(client, token, pid, templates["IPRM_STANDARD"], VALID)
    assert blocked.status_code == 429

    spec = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))
    declared = spec["paths"]["/api/v1/portfolios/{portfolio_id}/imports"]["post"]["responses"]["429"]
    assert "Retry-After" in declared["headers"]
    error_schema = spec["components"]["schemas"]["Error"]["properties"]["error"]
    body = blocked.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error_schema["required"]) <= set(error)
    assert set(error) <= set(error_schema["properties"])
    assert error["code"] == "rate_limited"
    assert isinstance(error["retry_after_seconds"], int) and error["retry_after_seconds"] >= 1
    assert blocked.headers["Retry-After"] == str(error["retry_after_seconds"])
    assert error["details"] == []
    example = declared["content"]["application/json"]["example"]["error"]
    assert set(example) == set(error)
