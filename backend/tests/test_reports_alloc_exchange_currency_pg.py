"""E2-A trên PostgreSQL: hai mục "Phân bổ theo sàn" và "Phân bổ theo tiền tệ" trong báo cáo PDF/XLSX.

Mỗi ô số của hai mục có mã trường trong sổ (allocation.exchange[...] và allocation.currency[...]). Với mỗi ô, đáp án
là API allocation cùng kỳ và cùng as_of (ngày chốt), rồi so với dòng PDF có cùng nhãn và với ô XLSX đúng vị trí đã ghi.
Hai danh mục như trong test_tv2_allocation_exchange_currency_pg: VND đa tiền (đường v2) và USD thường (đường v1).
Dữ liệu mô phỏng, giá và tỷ giá không đổi trong ba ngày 02–04/11/2026.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from datetime import date
from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.version import API_VERSION
from app.db.models import Portfolio
from app.services import reports as report_service
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login
from tests.test_reports_pg import _api, _create_done, _find_pdf_line, _pdf_pages, _same_number, drain  # noqa: F401

pytestmark = pytest.mark.postgres

EMAIL = "e2a.report@example.com"
D1, D2, D3 = "2026-11-02", "2026-11-03", "2026-11-04"
DAYS = (D1, D2, D3)
FIELD = re.compile(r"allocation\.(exchange|currency)\[([A-Z0-9]+)\]\.(value|weight)")


@pytest.fixture
def world(db_session: Session) -> Session:
    for calendar in ("XNYS", "XSTC", "HSTC"):
        for day in DAYS:
            db_session.execute(
                text(
                    "INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES (:c, :d, false)"
                    " ON CONFLICT DO NOTHING"
                ),
                {"c": calendar, "d": date.fromisoformat(day)},
            )
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
            " ('ABC', 'Demo ABC', 'stock', 'VND', 'XSTC', true, 1, 'Công nghệ'),"
            " ('DEF', 'Demo DEF', 'stock', 'VND', 'HSTC', true, 1, NULL),"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1, 'Tài chính'),"
            " ('AAA', 'Demo AAA', 'stock', 'USD', 'XNYS', true, 1, 'Công nghệ'),"
            " ('BBB', 'Demo BBB', 'etf', 'USD', 'ARCX', true, 1, NULL)"
        )
    )
    for symbol, close in (("ABC", "10000"), ("DEF", "1000"), ("XYZ", "100"), ("AAA", "100"), ("BBB", "50")):
        for day in DAYS:
            db_session.execute(
                text(
                    "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated)"
                    " SELECT id, :d, :c, 'fixture', true FROM assets WHERE symbol = :s"
                ),
                {"d": date.fromisoformat(day), "c": close, "s": symbol},
            )
    for day in DAYS:
        db_session.execute(
            text("INSERT INTO fx_rates (base, quote, rate_date, rate, source, is_simulated) VALUES ('USD', 'VND', :d, 25400, 'fixture', true)"),
            {"d": date.fromisoformat(day)},
        )
    db_session.commit()
    return db_session


@pytest.fixture
def report_dir(tmp_path: Any) -> Any:
    return tmp_path / "reports"


@pytest.fixture
def owner(new_client: Callable[..., TestClient], world: Session, report_dir: Any) -> tuple[TestClient, str]:
    client = new_client(report_dir=str(report_dir))
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def _asset_id(world: Session, symbol: str) -> str:
    return str(world.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())


def _post(owner: tuple[TestClient, str], pid: str, body: dict[str, Any]) -> None:
    client, token = owner
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _new(owner: tuple[TestClient, str], name: str, base: str) -> str:
    client, token = owner
    created = client.post("/api/v1/portfolios", json={"name": name, "base_currency": base}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


@pytest.fixture
def vnd_portfolio(owner: tuple[TestClient, str], world: Session) -> str:
    """Đa tiền tệ (đường v2): ABC (XSTC), DEF (HSTC), XYZ (XNYS, USD)."""
    pid = _new(owner, "E2A báo cáo VND", "VND")
    _post(owner, pid, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "200000000"})
    _post(owner, pid, {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD",
                       "amount": "25400000", "fx_rate": "25400"})
    _post(owner, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "ABC"), "quantity": "100", "price": "10000"})
    _post(owner, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "DEF"), "quantity": "100", "price": "1000"})
    _post(owner, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "XYZ"), "quantity": "5", "price": "100"})
    return pid


@pytest.fixture
def usd_portfolio(owner: tuple[TestClient, str], world: Session) -> str:
    """USD thường (đường v1): AAA (XNYS) và BBB (ARCX)."""
    pid = _new(owner, "E2A báo cáo USD", "USD")
    _post(owner, pid, {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"})
    _post(owner, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "AAA"), "quantity": "10", "price": "100"})
    _post(owner, pid, {"type": "buy", "trade_date": D1, "asset_id": _asset_id(world, "BBB"), "quantity": "5", "price": "50"})
    return pid


@pytest.mark.parametrize("fixture_name", ["vnd_portfolio", "usd_portfolio"])
def test_exchange_and_currency_sections_reconcile_api_pdf_xlsx(
    request: pytest.FixtureRequest,
    owner: tuple[TestClient, str],
    world: Session,
    drain: Callable[..., Any],
    fixture_name: str,
) -> None:
    client, token = owner
    pid = request.getfixturevalue(fixture_name)
    pdf_job = _create_done(client, token, pid, "pdf", drain, period_end=D3)
    xlsx_job = _create_done(client, token, pid, "xlsx", drain, period_end=D3)
    assert pdf_job["status"] == "done" and xlsx_job["status"] == "done"

    pdf_bytes = client.get(f"/api/v1/portfolios/{pid}/reports/{pdf_job['id']}/file").content
    xlsx_bytes = client.get(f"/api/v1/portfolios/{pid}/reports/{xlsx_job['id']}/file").content

    # Sổ số liệu dựng lại từ đúng đầu vào của tác vụ (cùng kỳ, cùng now).
    doc = report_service.build_document(
        world, portfolio=world.get(Portfolio, uuid.UUID(pid)), period_kind="custom",
        period_start=date.fromisoformat(D1), period_end=date.fromisoformat(D3), fmt="xlsx", now=START,
        iprm_version=API_VERSION,
    )
    report_service.render_xlsx(doc)
    titles = [table.title for table in doc.tables]
    assert "Phân bổ theo sàn" in titles and "Phân bổ theo tiền tệ" in titles

    entries = [entry for entry in doc.ledger if FIELD.fullmatch(entry.field)]
    api = {dim: _api(client, pid, "allocation", dimension=dim, as_of=D3) for dim in ("exchange", "currency")}
    # Mỗi mục có một ô giá trị và một ô tỷ trọng cho mỗi nhóm: không thiếu ô nào.
    assert len(entries) == 2 * (len(api["exchange"]["items"]) + len(api["currency"]["items"]))

    pages = _pdf_pages(pdf_bytes)
    assert any("Phân bổ theo sàn" in page for page in pages)
    assert any("Phân bổ theo tiền tệ" in page for page in pages)
    book = load_workbook(BytesIO(xlsx_bytes), data_only=True)
    assert "Phân bổ theo sàn" in book.sheetnames and "Phân bổ theo tiền tệ" in book.sheetnames

    failures: list[str] = []
    for entry in entries:
        dim, key, kind = FIELD.fullmatch(entry.field).groups()
        item = next(i for i in api[dim]["items"] if i["label"] == key)
        api_value = item["value"] if kind == "value" else item["weight"]["value"]
        api_ok = api_value is not None and _same_number(entry.value, api_value)
        pdf_ok = _find_pdf_line(pages, key, entry.value) is not None
        xlsx_value = book[entry.sheet][entry.cell].value
        xlsx_ok = isinstance(xlsx_value, (int, float)) and _same_number(entry.value, xlsx_value)
        if not (api_ok and pdf_ok and xlsx_ok):
            failures.append(entry.field)
    assert not failures, f"ô không khớp: {failures}"
