"""V2B2 · E3 trên PostgreSQL: XLSX, kiểm loại tệp, giới hạn tải lên theo người dùng, phí/thuế từ tệp và
dọn dữ liệu xem trước. Dữ liệu mô phỏng.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.services.imports import MAX_ROWS, seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login
from tests.test_imports_pg import EXPECTED_ERRORS, FIXTURE_CSV

pytestmark = pytest.mark.postgres

EMAIL = "import.b2@example.com"
HEADER = "external_id,trade_date,type,symbol,exchange,quantity,price,amount,fee,tax,currency,note"


@pytest.fixture
def client_a(new_client: Callable[..., TestClient]) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


@pytest.fixture
def market(db_session: Session) -> dict[str, int]:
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
    rows = db_session.execute(text("SELECT code, id FROM import_templates WHERE owner_user_id IS NULL")).all()
    return {code: int(template_id) for code, template_id in rows}


def _vnd_portfolio(client_and_token: tuple[TestClient, str]) -> str:
    client, token = client_and_token
    created = client.post("/api/v1/portfolios", json={"name": "B2 VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _upload(client: TestClient, token: str, pid: str, template_id: int, content: bytes, name: str, mime: str) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": (name, content, mime)},
        data={"template_id": str(template_id)},
        headers=csrf_headers(token),
    )


def _commit(client: TestClient, token: str, pid: str, batch_id: str, mode: str) -> Any:
    return client.post(
        f"/api/v1/portfolios/{pid}/imports/{batch_id}/commit", json={"mode": mode}, headers=csrf_headers(token)
    )


def _xlsx_bytes(rows: list[list[Any]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _fixture_rows() -> list[list[Any]]:
    lines = FIXTURE_CSV.read_text(encoding="utf-8").splitlines()
    return [line.split(",") for line in lines]


def test_xlsx_fixture_gives_the_same_fx4_outcome(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = _xlsx_bytes(_fixture_rows())
    response = _upload(client, token, pid, market["IPRM_STANDARD_XLSX"], content, "fx4.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert response.status_code == 202, response.text
    batch = response.json()
    assert (batch["rows_total"], batch["rows_ok"], batch["rows_error"]) == (30, 25, 5)
    assert [(item["row"], item["code"]) for item in batch["errors"]] == EXPECTED_ERRORS


def test_xlsx_real_date_cells_are_read_with_the_template_format(
    client_a: tuple[TestClient, str], market: dict[str, int]
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    rows = _fixture_rows()
    dated = [rows[0]] + [[row[0], date.fromisoformat(row[1]), *row[2:]] for row in rows[1:]]
    content = _xlsx_bytes(dated)
    batch = _upload(client_a[0], token, pid, market["IPRM_STANDARD_XLSX"], content, "dates.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet").json()
    assert (batch["rows_ok"], batch["rows_error"]) == (25, 5)


def test_xlsx_formula_cell_is_rejected(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = _xlsx_bytes(
        [HEADER.split(","), ["F001", "2026-11-02", "deposit", None, None, None, None, 1000000, None, None, "VND", '=HYPERLINK("x")']]
    )
    batch = _upload(client, token, pid, market["IPRM_STANDARD_XLSX"], content, "f.xlsx", "application/octet-stream").json()
    assert batch["rows_error"] == 1
    assert batch["errors"][0]["code"] == "formula_like"


def test_xlsx_with_more_than_max_rows_is_rejected(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    rows = [HEADER.split(",")] + [[f"X{i}", "2026-11-02", "deposit", None, None, None, None, 1, None, None, "VND", None] for i in range(MAX_ROWS + 1)]
    response = _upload(client, token, pid, market["IPRM_STANDARD_XLSX"], _xlsx_bytes(rows), "big.xlsx", "application/octet-stream")
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["code"] == "too_many_rows"


@pytest.mark.parametrize(
    ("template_code", "content", "name"),
    [
        ("IPRM_STANDARD", None, "sai.csv"),  # sẽ điền là XLSX bên dưới
        ("IPRM_STANDARD_XLSX", FIXTURE_CSV.read_bytes(), "sai.xlsx"),
        ("IPRM_STANDARD", b"external_id,trade_date,type\nA,2026-11-02,deposit\x00\n", "nul.csv"),
        ("IPRM_STANDARD", b"%PDF-1.4\nnoi dung\n", "gia.csv"),
        ("IPRM_STANDARD_XLSX", b"PK\x03\x04khong-phai-xlsx", "hong.xlsx"),
    ],
)
def test_wrong_file_kind_is_rejected_with_422(
    client_a: tuple[TestClient, str], market: dict[str, int], template_code: str, content: bytes | None, name: str
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    if content is None:
        content = _xlsx_bytes(_fixture_rows())
    response = _upload(client, token, pid, market[template_code], content, name, "application/octet-stream")
    assert response.status_code == 422, response.text
    assert response.json()["error"]["details"][0]["code"] == "invalid_file_type"


def test_upload_rate_limit_returns_429_and_recovers_after_the_window(
    client_a: tuple[TestClient, str], market: dict[str, int], clock: Any
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = f"{HEADER}\nR1,2026-11-02,deposit,,,,,1000,,,VND,rate\n".encode("utf-8")
    for _ in range(20):
        assert _upload(client, token, pid, market["IPRM_STANDARD"], content, "r.csv", "text/csv").status_code == 202
    blocked = _upload(client, token, pid, market["IPRM_STANDARD"], content, "r.csv", "text/csv")
    assert blocked.status_code == 429, blocked.text
    body = blocked.json()["error"]
    assert body["code"] == "rate_limited"
    assert body["retry_after_seconds"] == 600
    assert blocked.headers["Retry-After"] == "600"
    clock.advance(seconds=600)
    assert _upload(client, token, pid, market["IPRM_STANDARD"], content, "r.csv", "text/csv").status_code == 202


def test_fee_from_file_is_kept_and_blank_fee_is_calculated(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = "\n".join(
        [
            HEADER,
            "D1,2026-11-02,deposit,,,,,500000000,,,VND,vốn",
            "B1,2026-11-02,buy,ABC,XSTC,100,10100,,5000,,VND,phí cung cấp",
            "B2,2026-11-02,buy,ABC,XSTC,100,10100,,,,VND,phí tính theo biểu",
        ]
    ).encode("utf-8")
    batch = _upload(client, token, pid, market["IPRM_STANDARD"], content, "fee.csv", "text/csv").json()
    assert (batch["rows_ok"], batch["rows_error"]) == (3, 0)
    result = _commit(client, token, pid, batch["id"], "valid_only")
    assert result.status_code == 200, result.text
    fees = [
        row[0]
        for row in db_session.execute(
            text("SELECT fee FROM transactions WHERE portfolio_id = :p AND type = 'buy' ORDER BY sequence"), {"p": pid}
        ).all()
    ]
    assert fees[0] == 5000
    assert fees[1] > 0


def test_fee_and_tax_rules_produce_row_errors(client_a: tuple[TestClient, str], market: dict[str, int]) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = "\n".join(
        [
            HEADER,
            "E1,2026-11-02,buy,ABC,XSTC,100,10100,,-1,,VND,phí âm",
            "E2,2026-11-02,buy,ABC,XSTC,100,10100,,,500,VND,thuế trên lệnh mua",
            "E3,2026-11-02,deposit,,,,,1000000,300,,VND,phí trên tiền mặt",
            "E4,2026-11-02,deposit,,,,,1000000,,50,VND,thuế trên tiền mặt",
        ]
    ).encode("utf-8")
    batch = _upload(client, token, pid, market["IPRM_STANDARD"], content, "e.csv", "text/csv").json()
    codes = {item["row"]: item["code"] for item in batch["errors"]}
    assert codes == {1: "invalid_fee", 2: "tax_not_allowed", 3: "fee_not_allowed", 4: "tax_not_allowed"}


def test_committed_batch_drops_staged_rows(client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    batch = _upload(client, token, pid, market["IPRM_STANDARD"], FIXTURE_CSV.read_bytes(), "fx4.csv", "text/csv").json()
    assert _commit(client, token, pid, batch["id"], "valid_only").status_code == 200
    staged = db_session.execute(
        text("SELECT staged_rows, file_name FROM import_batches WHERE id = :b"), {"b": batch["id"]}
    ).one()
    assert staged.staged_rows is None
    assert staged.file_name == "fx4.csv"


def test_seed_markets_cli_loads_templates_and_benchmarks_and_is_idempotent(
    pg_schema: tuple[Any, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, "session_factory_for", lambda _url: factory)
    monkeypatch.setattr(cli, "get_settings", lambda: SimpleNamespace(require_database_url=lambda: "postgresql://x"))
    assert cli.seed_markets(now_override=START) == 0
    assert cli.seed_markets(now_override=START) == 0
    with factory() as db:
        templates = db.execute(text("SELECT count(*) FROM import_templates WHERE owner_user_id IS NULL")).scalar_one()
        benchmarks = db.execute(text("SELECT count(*) FROM benchmarks")).scalar_one()
    assert templates == 4
    assert benchmarks == 3


def test_rate_limit_counts_only_user_own_batches(
    client_a: tuple[TestClient, str], market: dict[str, int], new_client: Callable[..., TestClient]
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    content = f"{HEADER}\nR2,2026-11-02,deposit,,,,,1000,,,VND,rate\n".encode("utf-8")
    for _ in range(20):
        assert _upload(client, token, pid, market["IPRM_STANDARD"], content, "r.csv", "text/csv").status_code == 202
    other = new_client()
    other_token = register_and_login(other, "import.b2.other@example.com", PASSWORD_A)
    other_pid = _vnd_portfolio((other, other_token))
    response = _upload(other, other_token, other_pid, market["IPRM_STANDARD"], content, "r.csv", "text/csv")
    assert response.status_code == 202, response.text


FEE_TAX_ROWS = [
    ["external_id", "trade_date", "type", "symbol", "exchange", "quantity", "price", "amount", "fee", "tax", "currency", "note"],
    ["P1", "2026-11-02", "deposit", None, None, None, None, 500000000, None, None, "VND", "vốn"],
    ["P2", "2026-11-02", "buy", "ABC", "XSTC", 100, 10100, None, 5000, None, "VND", "phí tường minh"],
    ["P3", "2026-11-02", "buy", "ABC", "XSTC", 100, 10100, None, 0, None, "VND", "phí bằng 0"],
    ["P4", "2026-11-02", "buy", "ABC", "XSTC", 100, 10100, None, None, None, "VND", "phí bỏ trống"],
    ["P5", "2026-11-02", "sell", "ABC", "XSTC", 100, 10200, None, 3000, 1000, "VND", "phí và thuế tường minh"],
    ["P6", "2026-11-02", "sell", "ABC", "XSTC", 100, 10200, None, 0, 0, "VND", "phí và thuế bằng 0"],
    ["P7", "2026-11-02", "sell", "ABC", "XSTC", 100, 10200, None, None, None, "VND", "phí và thuế bỏ trống"],
]


def _csv_fee_tax(rows: list[list[Any]]) -> bytes:
    lines = [",".join("" if cell is None else str(cell) for cell in row) for row in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


@pytest.mark.parametrize("kind", ["csv", "xlsx"])
def test_explicit_zero_and_blank_fee_tax_are_stored_as_specified(
    client_a: tuple[TestClient, str], market: dict[str, int], db_session: Session, kind: str
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    if kind == "csv":
        content, name, mime = _csv_fee_tax(FEE_TAX_ROWS), "fee.csv", "text/csv"
        template_id = market["IPRM_STANDARD"]
    else:
        content = _xlsx_bytes(FEE_TAX_ROWS)
        name, mime = "fee.xlsx", "application/octet-stream"
        template_id = market["IPRM_STANDARD_XLSX"]
    batch = _upload(client, token, pid, template_id, content, name, mime).json()
    assert (batch["rows_ok"], batch["rows_error"]) == (7, 0), batch["errors"]
    result = _commit(client, token, pid, batch["id"], "valid_only")
    assert result.status_code == 200, result.text
    rows = db_session.execute(
        text(
            "SELECT type, fee, tax FROM transactions WHERE portfolio_id = :p"
            " AND type IN ('buy', 'sell') ORDER BY sequence"
        ),
        {"p": pid},
    ).all()
    buys = [(fee, tax) for kind_, fee, tax in rows if kind_ == "buy"]
    sells = [(fee, tax) for kind_, fee, tax in rows if kind_ == "sell"]
    # Mua: phí tường minh giữ nguyên, bằng 0 là 0, bỏ trống thì engine tính; thuế mua luôn 0.
    assert buys[0] == (Decimal("5000"), Decimal("0"))
    assert buys[1] == (Decimal("0"), Decimal("0"))
    assert buys[2][0] > 0 and buys[2][1] == 0
    # Bán: phí và thuế tường minh giữ nguyên, bằng 0 là 0, bỏ trống thì engine tính cả hai.
    assert sells[0] == (Decimal("3000"), Decimal("1000"))
    assert sells[1] == (Decimal("0"), Decimal("0"))
    assert sells[2][0] > 0 and sells[2][1] > 0
