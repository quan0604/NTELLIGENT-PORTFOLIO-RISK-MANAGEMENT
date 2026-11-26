"""PortfolioCreate.kind trên PostgreSQL (hợp đồng real/paper, mặc định real).

Phạm vi phiếu: chỉ luồng tạo danh mục. Luồng tham gia nhóm giấy thuộc chặng riêng.
Ca: bỏ trống, real, paper, giá trị sai, null. Kiểm cả phản hồi và cột DB.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import PASSWORD_A
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "kind.portfolio@example.com"


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _db_kind(db: Session, pid: str) -> str:
    return str(db.execute(text("SELECT kind FROM portfolios WHERE id = :p"), {"p": pid}).scalar_one())


def test_omitted_kind_defaults_to_real_in_response_and_db(client_a: tuple[TestClient, str], db_session: Session) -> None:
    client, token = client_a
    response = client.post("/api/v1/portfolios", json={"name": "Không kind"}, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    pid = str(response.json()["id"])
    assert response.json()["kind"] == "real"
    assert _db_kind(db_session, pid) == "real"


@pytest.mark.parametrize("kind", ["real", "paper"])
def test_explicit_kind_is_stored_and_returned(client_a: tuple[TestClient, str], db_session: Session, kind: str) -> None:
    client, token = client_a
    response = client.post("/api/v1/portfolios", json={"name": f"Kind {kind}", "kind": kind}, headers=csrf_headers(token))
    assert response.status_code == 201, response.text
    pid = str(response.json()["id"])
    assert response.json()["kind"] == kind
    assert _db_kind(db_session, pid) == kind
    fetched = client.get(f"/api/v1/portfolios/{pid}")
    assert fetched.status_code == 200 and fetched.json()["kind"] == kind


@pytest.mark.parametrize("kind", ["demo", "PAPER", "", None])
def test_invalid_kind_is_422_and_writes_nothing(client_a: tuple[TestClient, str], db_session: Session, kind: object) -> None:
    client, token = client_a
    before = db_session.execute(text("SELECT count(*) FROM portfolios")).scalar_one()
    response = client.post("/api/v1/portfolios", json={"name": "Kind sai", "kind": kind}, headers=csrf_headers(token))
    assert response.status_code == 422, response.text
    fields = {detail["field"] for detail in response.json()["error"]["details"]}
    assert "kind" in fields
    after = db_session.execute(text("SELECT count(*) FROM portfolios")).scalar_one()
    assert after == before
