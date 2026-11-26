"""V2B2 · FX-4 qua API trên PostgreSQL: tải lên, xem trước, xác nhận và nhập lại. Dữ liệu mô phỏng.

Tệp `docs/tv3/v2/fixtures/fx4_import.csv` gồm 30 dòng: 25 hợp lệ và 5 lỗi (ngày nghỉ, mã không có, bán vượt số
lượng, số âm, trùng mã giao dịch). Đáp án: 25 ghi được, 5 lỗi đúng lý do, nhập lại cho 0 dòng mới, tiền cuối
500068580 VND, số lượng cuối 0.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.imports import MAX_FILE_BYTES, seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "import.fx4@example.com"
FIXTURE_CSV = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx4_import.csv"
EXPECTED_ERRORS = [
    (26, "non_trading_session"),
    (27, "unknown_symbol"),
    (28, "insufficient_quantity"),
    (29, "invalid_quantity"),
    (30, "duplicate_external_id"),
]


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


@pytest.fixture
def market(db_session: Session) -> int:
    """Lịch VN, biểu phí demo, mã ABC trên XSTC và mẫu nhập hệ thống. Trả về template_id của IPRM_STANDARD."""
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


def _vnd_portfolio(client_and_token: tuple[TestClient, str]) -> str:
    client, token = client_and_token
    created = client.post("/api/v1/portfolios", json={"name": "FX-4 VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _upload(client: TestClient, token: str, pid: str, template_id: int, content: bytes, name: str = "fx4_import.csv") -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": (name, content, "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(token),
    )


def _commit(client: TestClient, token: str, pid: str, batch_id: str, mode: str) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports/{batch_id}/commit", json={"mode": mode}, headers=csrf_headers(token)
    )


def _count(db: Session, pid: str) -> int:
    return int(db.execute(text("SELECT count(*) FROM transactions WHERE portfolio_id = :p"), {"p": pid}).scalar_one())


def test_templates_are_listed_with_system_entries(client_a: tuple[TestClient, str], market: int) -> None:
    client, _token = client_a
    items = client.get("/api/v1/import-templates").json()["items"]
    codes = {item["code"] for item in items}
    assert {"IPRM_STANDARD", "SIM_BROKER_A", "SIM_BROKER_B"} <= codes
    assert all(item["owner_user_id"] is None for item in items if item["code"] in codes)
    kinds = {item["code"]: item["file_kind"] for item in items}
    assert kinds["IPRM_STANDARD"] == "csv" and kinds["IPRM_STANDARD_XLSX"] == "xlsx"


def test_fx4_preview_reports_25_ok_and_5_errors_without_writing(
    client_a: tuple[TestClient, str], market: int, db_session: Session
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    response = _upload(client, token, pid, market, FIXTURE_CSV.read_bytes())
    assert response.status_code == 202, response.text
    batch = response.json()
    assert batch["status"] == "preview"
    assert (batch["rows_total"], batch["rows_ok"], batch["rows_error"]) == (30, 25, 5)
    assert [(item["row"], item["code"]) for item in batch["errors"]] == EXPECTED_ERRORS
    assert batch["file_name"] == "fx4_import.csv"
    assert _count(db_session, pid) == 0


def test_fx4_all_or_nothing_writes_nothing(client_a: tuple[TestClient, str], market: int, db_session: Session) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    batch = _upload(client, token, pid, market, FIXTURE_CSV.read_bytes()).json()
    result = _commit(client, token, pid, batch["id"], "all_or_nothing")
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["status"] == "failed"
    assert body["created"] == 0
    assert _count(db_session, pid) == 0


def test_fx4_valid_only_creates_25_and_final_cash_matches(
    client_a: tuple[TestClient, str], market: int, db_session: Session
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    batch = _upload(client, token, pid, market, FIXTURE_CSV.read_bytes()).json()
    result = _commit(client, token, pid, batch["id"], "valid_only")
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["status"] == "committed"
    assert body["created"] == 25 and body["existing"] == 0
    assert body["reimport_new"] == 0
    assert body["final_cash"] == "500068580"
    assert [(item["row"], item["code"]) for item in body["errors"]] == EXPECTED_ERRORS
    assert _count(db_session, pid) == 25
    sources = db_session.execute(text("SELECT DISTINCT source FROM transactions WHERE portfolio_id = :p"), {"p": pid}).scalars().all()
    assert sources == ["import"]
    holdings = client.get(f"/api/v1/portfolios/{pid}/holdings").json()
    assert holdings["positions"] == []


def test_fx4_reimport_adds_nothing(client_a: tuple[TestClient, str], market: int, db_session: Session) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    first = _upload(client, token, pid, market, FIXTURE_CSV.read_bytes()).json()
    assert _commit(client, token, pid, first["id"], "valid_only").status_code == 200
    second = _upload(client, token, pid, market, FIXTURE_CSV.read_bytes()).json()
    assert second["rows_ok"] == 25
    result = _commit(client, token, pid, second["id"], "valid_only").json()
    assert result["created"] == 0
    assert result["existing"] == 25
    assert result["reimport_new"] == 0
    assert result["final_cash"] == "500068580"
    assert _count(db_session, pid) == 25


def test_committed_batch_cannot_be_committed_twice(client_a: tuple[TestClient, str], market: int) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    batch = _upload(client, token, pid, market, FIXTURE_CSV.read_bytes()).json()
    assert _commit(client, token, pid, batch["id"], "valid_only").status_code == 200
    again = _commit(client, token, pid, batch["id"], "valid_only")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_committed"


def test_other_users_portfolio_is_not_found(
    client_a: tuple[TestClient, str], market: int, new_client: Callable[..., TestClient]
) -> None:
    pid = _vnd_portfolio(client_a)
    other = new_client()
    other_token = register_and_login(other, "import.other@example.com", PASSWORD_A)
    assert _upload(other, other_token, pid, market, FIXTURE_CSV.read_bytes()).status_code == 404


def test_oversize_file_is_rejected_with_413(client_a: tuple[TestClient, str], market: int) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    too_big = b"trade_date,type\n" + b"x" * (MAX_FILE_BYTES + 1)
    response = _upload(client, token, pid, market, too_big)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_formula_cells_are_rejected(client_a: tuple[TestClient, str], market: int) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = (
        "external_id,trade_date,type,symbol,exchange,quantity,price,amount,fee,tax,currency,note\n"
        "F001,2026-11-02,deposit,,,,,1000000,,,VND,=HYPERLINK(\"x\")\n"
    ).encode("utf-8")
    batch = _upload(client, token, pid, market, content).json()
    assert batch["rows_error"] == 1
    assert batch["errors"][0]["code"] == "formula_like"


def test_missing_required_column_is_rejected(client_a: tuple[TestClient, str], market: int) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    response = _upload(client, token, pid, market, b"external_id,amount\nD1,100\n")
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "missing_column"


def test_unknown_template_is_rejected(client_a: tuple[TestClient, str], market: int) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    response = client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": ("a.csv", b"trade_date,type\n", "text/csv")},
        data={"template_id": "999999"},
        headers=csrf_headers(token),
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "unknown_template"
