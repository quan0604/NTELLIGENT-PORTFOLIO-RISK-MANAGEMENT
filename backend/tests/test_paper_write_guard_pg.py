"""V2B3 · Chặn ghi tay vào danh mục giấy đã gắn nhóm (403 `forbidden`) trên PostgreSQL.

Kiểm: POST giao dịch và commit nhập sao kê vào danh mục giấy trả 403 cho chủ và thành viên, và không để lại dòng,
sổ (sequence), số dư hay lô nhập nào thay đổi; người ngoài nhóm vẫn nhận 404; danh mục thật giữ hành vi B1.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.imports import seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, PASSWORD_B, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

GROUPS = "/api/v1/paper-groups"
EMAIL_OWNER = "paper.guard.owner@example.com"
EMAIL_JOIN = "paper.guard.join@example.com"
EMAIL_OUT = "paper.guard.out@example.com"
FIXTURE_CSV = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx4_import.csv"
DEPOSIT = {"type": "deposit", "trade_date": "2026-10-02", "amount": "500"}


@pytest.fixture
def owner(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL_OWNER, PASSWORD_A)


@pytest.fixture
def market(db_session: Session) -> int:
    seed_market_demo(db_session, now=START)
    seed_import_templates(db_session)
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " SELECT 'ABC', 'ABC demo', 'stock', 'VND', 'XSTC', true, 100"
            " WHERE NOT EXISTS (SELECT 1 FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC')"
        )
    )
    db_session.commit()
    return int(db_session.execute(text("SELECT id FROM import_templates WHERE code = 'IPRM_STANDARD'")).scalar_one())


def _group(client: TestClient, token: str) -> dict[str, Any]:
    response = client.post(
        GROUPS,
        json={
            "name": "Lớp chặn ghi",
            "start_cash": "100000000",
            "currency": "VND",
            "start_date": "2026-10-01",
            "end_date": "2026-12-31",
        },
        headers=csrf_headers(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _count(db: Session, pid: str) -> int:
    return int(db.execute(text("SELECT count(*) FROM transactions WHERE portfolio_id = :p"), {"p": UUID(pid)}).scalar_one())


def _sequence(db: Session, pid: str) -> int:
    return int(db.execute(text("SELECT last_sequence FROM portfolios WHERE id = :p"), {"p": UUID(pid)}).scalar_one())


def _upload(client: TestClient, token: str, pid: str, template_id: int) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": ("fx4_import.csv", FIXTURE_CSV.read_bytes(), "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(token),
    )


def test_owner_manual_write_to_paper_portfolio_is_refused_without_side_effects(
    owner: tuple[TestClient, str], db_session: Session
) -> None:
    client, token = owner
    pid = _group(client, token)["portfolio_id"]
    rows, sequence = _count(db_session, pid), _sequence(db_session, pid)
    holdings = client.get(f"/api/v1/portfolios/{pid}/holdings").json()

    response = client.post(
        f"/api/v1/portfolios/{pid}/transactions",
        json=DEPOSIT,
        headers={**csrf_headers(token), "Idempotency-Key": "paper-guard-1"},
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "forbidden"
    assert _count(db_session, pid) == rows == 1
    assert _sequence(db_session, pid) == sequence == 1
    assert client.get(f"/api/v1/portfolios/{pid}/holdings").json() == holdings


def test_member_manual_write_to_own_paper_portfolio_is_refused(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient], db_session: Session
) -> None:
    owner_client, owner_token = owner
    group = _group(owner_client, owner_token)
    joiner = new_client()
    joiner_token = register_and_login(joiner, EMAIL_JOIN, PASSWORD_B)
    joined = joiner.post(f"{GROUPS}/join", json={"join_code": group["join_code"]}, headers=csrf_headers(joiner_token))
    assert joined.status_code == 200, joined.text
    pid = joined.json()["portfolio_id"]
    rows = _count(db_session, pid)

    response = joiner.post(f"/api/v1/portfolios/{pid}/transactions", json=DEPOSIT, headers=csrf_headers(joiner_token))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert _count(db_session, pid) == rows == 1


def test_outsider_still_gets_404_before_the_paper_rule(
    owner: tuple[TestClient, str], new_client: Callable[..., TestClient]
) -> None:
    owner_client, owner_token = owner
    pid = _group(owner_client, owner_token)["portfolio_id"]
    outsider = new_client()
    outsider_token = register_and_login(outsider, EMAIL_OUT, PASSWORD_B)

    response = outsider.post(f"/api/v1/portfolios/{pid}/transactions", json=DEPOSIT, headers=csrf_headers(outsider_token))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_paper_commit_is_refused_and_batch_stays_preview(
    owner: tuple[TestClient, str], market: int, db_session: Session
) -> None:
    client, token = owner
    pid = _group(client, token)["portfolio_id"]
    upload = _upload(client, token, pid, market)
    assert upload.status_code == 202, upload.text
    batch_id = upload.json()["id"]
    rows = _count(db_session, pid)

    response = client.post(
        f"/api/v1/portfolios/{pid}/imports/{batch_id}/commit", json={"mode": "valid_only"}, headers=csrf_headers(token)
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "forbidden"
    batches = client.get(f"/api/v1/portfolios/{pid}/imports").json()["items"]
    assert [(b["id"], b["status"]) for b in batches] == [(batch_id, "preview")]
    assert _count(db_session, pid) == rows == 1


def test_real_portfolio_keeps_b1_behaviour_next_to_a_paper_group(
    owner: tuple[TestClient, str], market: int, db_session: Session
) -> None:
    client, token = owner
    _group(client, token)
    real = client.post("/api/v1/portfolios", json={"name": "Thật VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert real.status_code == 201, real.text
    real_id = real.json()["id"]

    deposit = client.post(
        f"/api/v1/portfolios/{real_id}/transactions", json={**DEPOSIT, "currency": "VND"}, headers=csrf_headers(token)
    )
    assert deposit.status_code == 201, deposit.text
    assert _count(db_session, real_id) == 1

    upload = _upload(client, token, real_id, market)
    assert upload.status_code == 202, upload.text
    commit = client.post(
        f"/api/v1/portfolios/{real_id}/imports/{upload.json()['id']}/commit",
        json={"mode": "valid_only"},
        headers=csrf_headers(token),
    )
    assert commit.status_code == 200, commit.text
    assert _count(db_session, real_id) > 1
