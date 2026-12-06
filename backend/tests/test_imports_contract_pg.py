"""V2B2 · E3 trên PostgreSQL: payload thật của nhập sao kê khớp docs/hop-dong/openapi.yaml.

Mỗi phản hồi được kiểm bằng JSON Schema lấy từ components của openapi.yaml: lỗi HTTP theo `Error`, lỗi từng dòng
theo `ImportRowError` (không phải lỗi HTTP), lô theo `ImportBatch`, kết quả ghi theo `ImportCommitResult`. Dữ liệu
mô phỏng.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.imports import PARSE_CODES, seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

OPENAPI = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "openapi.yaml"
HEADER = "external_id,trade_date,type,symbol,exchange,quantity,price,amount,fee,tax,currency,note"
VALID = f"{HEADER}\nQ1,2026-11-02,deposit,,,,,1000,,,VND,contract\n".encode("utf-8")
# Lệnh mua không có mã: lỗi dòng `missing_symbol` (mã trong PARSE_CODES).
ROW_ERROR = f"{HEADER}\nQ2,2026-11-02,buy,,,1,100,,,,VND,contract\n".encode("utf-8")
# Dòng lỗi phí âm: `invalid_fee`.
FEE_ERROR = f"{HEADER}\nQ3,2026-11-02,buy,FPT,HOSE,1,100,,-5,,VND,contract\n".encode("utf-8")
# Mã dòng mà FX-4 và engine có thể trả (xem description của ImportRowError).
CONTRACT_ROW_CODES = (
    "unknown_symbol",
    "ambiguous_symbol",
    "currency_mismatch",
    "missing_fx",
    "insufficient_cash",
    "insufficient_quantity",
    "non_trading_session",
    "out_of_range",
)


FX4_FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx4_import.csv"
FX4_ROW_ERRORS = [
    (26, "non_trading_session"),
    (27, "unknown_symbol"),
    (28, "insufficient_quantity"),
    (29, "invalid_quantity"),
    (30, "duplicate_external_id"),
]
# T39 FX-4: lỗi của dòng có mã mang external_id; khóa không có ở lỗi dòng không có mã.
FX4_ROW_EXTERNAL_IDS = {26: "E026", 27: "E027", 28: "E028", 29: "E029", 30: "D001"}


@pytest.fixture
def fx4_market(db_session: Session) -> int:
    """Lịch VN, mã ABC trên XSTC và mẫu IPRM_STANDARD, như bộ FX-4 trong test_imports_pg. Trả template_id."""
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


def _login_vnd(new_client: Callable[..., TestClient], email: str) -> tuple[TestClient, str, str]:
    client = new_client()
    token = register_and_login(client, email, PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "FX-4 VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return client, token, str(created.json()["id"])


def _upload_fixture(client: TestClient, token: str, pid: str, template_id: int) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": ("fx4_import.csv", FX4_FIXTURE.read_bytes(), "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(token),
    )


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    return yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))


@pytest.fixture
def templates(db_session: Session) -> dict[str, int]:
    seed_market_demo(db_session, now=START)
    seed_import_templates(db_session)
    rows = db_session.execute(text("SELECT code, id FROM import_templates WHERE owner_user_id IS NULL")).all()
    return {code: int(template_id) for code, template_id in rows}


def _validate(spec: dict[str, Any], schema_name: str, payload: object) -> None:
    """Kiểm payload theo components/schemas/<schema_name> của openapi.yaml. Báo mọi lỗi cùng lúc."""
    root = {"$ref": f"#/components/schemas/{schema_name}", "components": spec["components"]}
    errors = sorted(Draft202012Validator(root).iter_errors(payload), key=lambda item: list(item.path))
    assert not errors, [f"{'/'.join(map(str, e.path))}: {e.message}" for e in errors]


def _login(new_client: Callable[..., TestClient], email: str) -> tuple[TestClient, str, str]:
    client = new_client()
    token = register_and_login(client, email, PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "Contract", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return client, token, str(created.json()["id"])


def _upload(client: TestClient, token: str, pid: str, template_id: int, content: bytes, name: str = "t.csv") -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": (name, content, "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(token),
    )


def test_422_invalid_file_type_matches_error_schema(
    new_client: Callable[..., TestClient], templates: dict[str, int], spec: dict[str, Any]
) -> None:
    client, token, pid = _login(new_client, "contract.filetype@example.com")
    response = _upload(client, token, pid, templates["IPRM_STANDARD"], b"%PDF-1.4 noi dung")
    assert response.status_code == 422
    body = response.json()
    _validate(spec, "Error", body)
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"][0]["field"] == "file"
    assert body["error"]["details"][0]["code"] == "invalid_file_type"


def test_422_unknown_template_matches_error_schema(
    new_client: Callable[..., TestClient], spec: dict[str, Any]
) -> None:
    client, token, pid = _login(new_client, "contract.template@example.com")
    response = _upload(client, token, pid, 999999, VALID)
    assert response.status_code == 422
    _validate(spec, "Error", response.json())
    assert response.json()["error"]["details"][0]["code"] == "unknown_template"
    assert response.json()["error"]["details"][0]["field"] == "template_id"


def test_413_app_payload_matches_error_schema(
    new_client: Callable[..., TestClient], templates: dict[str, int], spec: dict[str, Any]
) -> None:
    client, token, pid = _login(new_client, "contract.app413@example.com")
    too_big = f"{HEADER}\n".encode("utf-8") + b"x" * (2 * 1024 * 1024)
    response = _upload(client, token, pid, templates["IPRM_STANDARD"], too_big)
    assert response.status_code == 413
    body = response.json()
    _validate(spec, "Error", body)
    assert body["error"]["code"] == "file_too_large"
    assert body["error"]["details"] == []
    # Đúng ngưỡng 2 MiB: tệp có đúng 2 MiB vẫn qua bước kích thước (có thể bị 422 vì không có dòng dữ liệu).
    at_limit = f"{HEADER}\n".encode("utf-8") + b"x" * (2 * 1024 * 1024 - len(f"{HEADER}\n".encode("utf-8")))
    assert _upload(client, token, pid, templates["IPRM_STANDARD"], at_limit).status_code != 413


def test_202_row_errors_match_import_batch_and_row_error_schema(
    new_client: Callable[..., TestClient], templates: dict[str, int], spec: dict[str, Any]
) -> None:
    client, token, pid = _login(new_client, "contract.rows@example.com")
    response = _upload(client, token, pid, templates["IPRM_STANDARD"], ROW_ERROR + FEE_ERROR.split(b"\n", 1)[1])
    assert response.status_code == 202, response.text
    body = response.json()
    _validate(spec, "ImportBatch", body)
    codes = [item["code"] for item in body["errors"]]
    assert codes == ["missing_symbol", "invalid_fee"]
    for item in body["errors"]:
        _validate(spec, "ImportRowError", item)
        assert item["code"] in PARSE_CODES
        assert set(item) >= {"row", "field", "code", "message"}


def test_commit_all_or_nothing_row_errors_are_200_failed_not_http_errors(
    new_client: Callable[..., TestClient], templates: dict[str, int], spec: dict[str, Any]
) -> None:
    client, token, pid = _login(new_client, "contract.commit@example.com")
    batch = _upload(client, token, pid, templates["IPRM_STANDARD"], ROW_ERROR).json()
    response = client.post(
        f"/api/v1/portfolios/{pid}/imports/{batch['id']}/commit",
        json={"mode": "all_or_nothing"},
        headers=csrf_headers(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    _validate(spec, "ImportCommitResult", body)
    assert body["status"] == "failed"
    assert body["created"] == 0
    _validate(spec, "ImportRowError", body["errors"][0])


def test_409_already_committed_matches_error_schema(
    new_client: Callable[..., TestClient], templates: dict[str, int], spec: dict[str, Any]
) -> None:
    client, token, pid = _login(new_client, "contract.committed@example.com")
    batch = _upload(client, token, pid, templates["IPRM_STANDARD"], VALID).json()
    path = f"/api/v1/portfolios/{pid}/imports/{batch['id']}/commit"
    first = client.post(path, json={"mode": "valid_only"}, headers=csrf_headers(token))
    assert first.status_code == 200, first.text
    again = client.post(path, json={"mode": "valid_only"}, headers=csrf_headers(token))
    assert again.status_code == 409
    body = again.json()
    _validate(spec, "Error", body)
    assert body["error"]["code"] == "already_committed"


def test_row_error_codes_are_listed_in_the_contract(spec: dict[str, Any]) -> None:
    # Mọi mã dòng runtime có thể trả phải được liệt kê trong mô tả ImportRowError.code.
    description = spec["components"]["schemas"]["ImportRowError"]["properties"]["code"]["description"]
    for code in sorted(PARSE_CODES) + list(CONTRACT_ROW_CODES):
        assert f"`{code}`" in description, code
    error_code_text = spec["components"]["schemas"]["Error"]["properties"]["error"]["properties"]["code"]["description"]
    for code in ("file_too_large", "already_committed", "payload_too_large", "rate_limited"):
        assert f"`{code}`" in error_code_text or code in error_code_text, code
    detail_text = spec["components"]["schemas"]["ErrorDetail"]["properties"]["code"]["description"]
    assert "invalid_file_type" in detail_text and "unknown_template" in detail_text


MAU = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau" / "v2.json"


def _mau_example(name: str) -> dict[str, Any]:
    """Ví dụ có tên `name` trong mau/v2.json. Lỗi nếu không có."""
    import json

    matches = [item for item in json.loads(MAU.read_text(encoding="utf-8"))["examples"] if item["name"] == name]
    assert len(matches) == 1, name
    return matches[0]


def test_fx4_preview_payload_matches_the_contract_example(
    new_client: Callable[..., TestClient], fx4_market: int, spec: dict[str, Any]
) -> None:
    # FX-4 thật: 30 dòng, 25 hợp lệ, 5 lỗi đúng dòng. Ví dụ mau phải khớp từng lỗi dòng và từng dòng mẫu.
    client, token, pid = _login_vnd(new_client, "contract.fx4@example.com")
    response = _upload_fixture(client, token, pid, fx4_market)
    assert response.status_code == 202, response.text
    body = response.json()
    _validate(spec, "ImportBatch", body)
    example = _mau_example("uploadImport · FX-4")["response"]
    assert (body["rows_total"], body["rows_ok"], body["rows_error"]) == (30, 25, 5)
    assert [(item["row"], item["code"]) for item in body["errors"]] == FX4_ROW_ERRORS
    assert body["errors"] == example["errors"]
    assert body["sample"] == example["sample"]
    for item in body["errors"]:
        _validate(spec, "ImportRowError", item)
    assert {item["row"]: item.get("external_id") for item in body["errors"]} == FX4_ROW_EXTERNAL_IDS
    assert (example["rows_total"], example["rows_ok"], example["rows_error"]) == (30, 25, 5)


def test_fx4_reimport_example_matches_the_runtime_rows(
    new_client: Callable[..., TestClient], fx4_market: int, spec: dict[str, Any]
) -> None:
    client, token, pid = _login_vnd(new_client, "contract.fx4.reimport@example.com")
    body = _upload_fixture(client, token, pid, fx4_market).json()
    example = _mau_example("uploadImport · FX-4 nhập lại")["response"]
    assert body["errors"] == example["errors"]
    assert body["sample"] == example["sample"]
