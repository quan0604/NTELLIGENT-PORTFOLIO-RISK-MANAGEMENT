"""V2B4 · E6 trên PostgreSQL: vòng đời báo cáo, worker build-reports, quyền sở hữu, CSRF, tệp PDF/XLSX và FX-3.

FX-3 đối chiếu từng trường: mỗi ô số trong báo cáo có mã trường (sổ `ReportDoc.ledger`). Với mỗi ô, giá trị được so với
đầu ra API cùng kỳ và cùng `as_of` (đáp án lấy từ API), rồi so với ô XLSX tại đúng vị trí đã ghi và với dòng PDF có cùng
nhãn/định danh hàng. Tệp tải về có `file_sha256` khớp bản ghi; PDF còn khớp byte với bản dựng lại từ cùng bố cục.
Bảng đối chiếu ghi ra `IPRM_FX3_OUT` nếu biến môi trường được đặt.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.version import API_VERSION
from app.db.models import FxRate, Portfolio, PriceHistory
from app.services import reports as report_service
from app.worker import run_b4_job
from tests.conftest import PASSWORD_A, PASSWORD_B, START, TEST_ORIGIN, FakeClock
from tests.helpers import csrf_headers, login, register_and_login

pytestmark = pytest.mark.postgres

EMAIL = "e6.owner@example.com"
OTHER = "e6.other@example.com"
PORTFOLIOS = "/api/v1/portfolios"
D1, D2, D8 = "2026-11-02", "2026-11-03", "2026-11-11"
AS_OF = "2026-11-11"


@pytest.fixture
def world(db_session: Session) -> Session:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1, 'Công nghệ')"
        )
    )
    asset_id = int(db_session.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    prices = [(D1, "100"), (D2, "110"), ("2026-11-04", "110"), ("2026-11-05", "110"), ("2026-11-06", "110"),
              ("2026-11-09", "110"), ("2026-11-10", "110"), (D8, "120")]
    for day, close in prices:
        db_session.add(PriceHistory(asset_id=asset_id, session_date=date.fromisoformat(day), close=Decimal(close),
                                    source="fixture", is_simulated=True))
    # Tỷ giá USD/VND cho mọi ngày của kỳ, để NAV ngày chốt không thiếu FX (ngày đầu 25400, các ngày sau 25900).
    for day in ("2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10", D8):
        rate = "25400" if day == D1 else "25900"
        db_session.add(FxRate(base="USD", quote="VND", rate_date=date.fromisoformat(day), rate=Decimal(rate)))
    db_session.commit()
    return db_session


@pytest.fixture
def report_dir(tmp_path: Any) -> Any:
    return tmp_path / "reports"


@pytest.fixture
def owner(new_client: Callable[..., TestClient], world: Session, report_dir: Any) -> tuple[TestClient, str]:
    client = new_client(report_dir=str(report_dir))
    return client, register_and_login(client, EMAIL, PASSWORD_A)


@pytest.fixture
def drain(world: Session, report_dir: Any) -> Callable[..., dict[str, Any]]:
    """Chạy worker build-reports (process_queued) trên cùng schema và thư mục báo cáo của API."""

    def run(path: Any = None) -> dict[str, Any]:
        return report_service.process_queued(
            world.get_bind(), report_dir=str(path or report_dir), now=START, iprm_version=API_VERSION
        )

    return run


def _post(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


@pytest.fixture
def vnd_portfolio(owner: tuple[TestClient, str], world: Session) -> str:
    """Danh mục VND (đường v2, đa tiền tệ) có tiền, quy đổi USD và một vị thế XYZ."""
    client, token = owner
    created = client.post(PORTFOLIOS, json={"name": "E6 VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "254000000"})
    _post(client, pid, token, {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD",
                               "amount": "254000000", "fx_rate": "25400"})
    _post(client, pid, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"})
    return pid


@pytest.fixture
def usd_portfolio(owner: tuple[TestClient, str], world: Session) -> str:
    """Danh mục USD (đường v1) có tiền gửi và một vị thế XYZ."""
    client, token = owner
    created = client.post(PORTFOLIOS, json={"name": "E6 USD", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    _post(client, pid, token, {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"})
    _post(client, pid, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"})
    return pid


def _create(client: TestClient, token: str, pid: str, fmt: str, **extra: Any) -> Any:
    body = {"period_kind": "custom", "period_start": D1, "period_end": D8, "format": fmt}
    body.update(extra)
    return client.post(f"/api/v1/portfolios/{pid}/reports", json=body, headers=csrf_headers(token))


def _create_done(client: TestClient, token: str, pid: str, fmt: str, drain: Callable[..., Any], **extra: Any) -> dict[str, Any]:
    """POST chỉ xếp hàng (202 queued). Worker chạy rồi GET mới thấy done."""
    response = _create(client, token, pid, fmt, **extra)
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued"
    drain()
    status = client.get(f"/api/v1/portfolios/{pid}/reports/{response.json()['id']}")
    assert status.status_code == 200, status.text
    return dict(status.json())


def test_create_is_queued_until_worker_builds_matching_sha256(
    owner: tuple[TestClient, str], vnd_portfolio: str, drain: Callable[..., Any]
) -> None:
    client, token = owner
    response = _create(client, token, vnd_portfolio, "pdf")
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued"
    pending = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{response.json()['id']}").json()
    assert pending["status"] == "queued", "API không được tự chạy tác vụ nền"

    summary = drain()
    assert summary["processed"] == 1 and summary["done"] == 1 and summary["failed"] == 0

    job = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{response.json()['id']}").json()
    assert job["status"] == "done", job
    assert len(job["file_sha256"]) == 64
    assert job["iprm_version"] == API_VERSION

    file = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job['id']}/file")
    assert file.status_code == 200, file.text
    assert file.headers["content-type"] == "application/pdf"
    assert file.headers["cache-control"] == "no-store"
    assert file.content.startswith(b"%PDF")
    assert hashlib.sha256(file.content).hexdigest() == job["file_sha256"]


def test_worker_rerun_with_nothing_queued_is_a_noop(
    owner: tuple[TestClient, str], vnd_portfolio: str, drain: Callable[..., Any]
) -> None:
    client, token = owner
    _create_done(client, token, vnd_portfolio, "pdf", drain)
    again = drain()
    assert again == {"processed": 0, "done": 0, "failed": 0, "job_ids": []}


def test_worker_build_reports_job_run_row_and_idempotent_second_run(
    owner: tuple[TestClient, str],
    vnd_portfolio: str,
    world: Session,
    report_dir: Any,
    settings_factory: Callable[..., Any],
) -> None:
    client, token = owner
    created = _create(client, token, vnd_portfolio, "pdf")
    assert created.status_code == 202
    settings = settings_factory(report_dir=str(report_dir))
    first = run_b4_job(world, job="build-reports", now=START, settings=settings)
    assert first["status"] == "success" and first["detail"]["done"] == 1
    second = run_b4_job(world, job="build-reports", now=START, settings=settings)
    assert second["status"] == "success" and second["detail"]["processed"] == 0
    assert second["run_id"] is None
    # Lượt có việc ghi đúng một dòng; lượt rỗng (lần 2) không ghi dòng nào.
    rows = world.execute(text("SELECT job, status FROM job_runs WHERE job = 'build-reports' ORDER BY id")).all()
    assert [tuple(row) for row in rows] == [("build-reports", "success")]
    job = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{created.json()['id']}").json()
    assert job["status"] == "done"


def test_idle_build_reports_runs_write_no_job_run_rows(
    world: Session, report_dir: Any, settings_factory: Callable[..., Any]
) -> None:
    # Worker build-reports chạy mỗi 10 giây: hàng đợi rỗng không được làm phình job_runs.
    settings = settings_factory(report_dir=str(report_dir))
    for _ in range(5):
        result = run_b4_job(world, job="build-reports", now=START, settings=settings)
        assert result["status"] == "success" and result["detail"]["processed"] == 0
        assert result["run_id"] is None
    count = world.execute(text("SELECT count(*) FROM job_runs WHERE job = 'build-reports'")).scalar_one()
    assert count == 0


def test_xlsx_download_and_list(owner: tuple[TestClient, str], usd_portfolio: str, drain: Callable[..., Any]) -> None:
    client, token = owner
    job = _create_done(client, token, usd_portfolio, "xlsx", drain)
    assert job["status"] == "done"
    file = client.get(f"/api/v1/portfolios/{usd_portfolio}/reports/{job['id']}/file")
    assert file.status_code == 200
    assert file.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert hashlib.sha256(file.content).hexdigest() == job["file_sha256"]
    listed = client.get(f"/api/v1/portfolios/{usd_portfolio}/reports").json()
    assert [row["id"] for row in listed["items"]] == [job["id"]]


def test_ownership_returns_404_before_body_validation(
    new_client: Callable[..., TestClient], owner: tuple[TestClient, str], vnd_portfolio: str
) -> None:
    client, _ = owner
    other = new_client()
    other_token = register_and_login(other, OTHER, PASSWORD_B)
    bad_body = {"period_kind": "month", "period_start": D1, "period_end": D8, "format": "pdf"}
    response = other.post(f"/api/v1/portfolios/{vnd_portfolio}/reports", json=bad_body, headers=csrf_headers(other_token))
    assert response.status_code == 404, response.text
    job = _create(client, owner[1], vnd_portfolio, "pdf").json()
    for path in (f"reports/{job['id']}", f"reports/{job['id']}/file"):
        assert other.get(f"/api/v1/portfolios/{vnd_portfolio}/{path}").status_code == 404
    assert other.get(f"/api/v1/portfolios/{vnd_portfolio}/reports").status_code == 404


def test_auth_and_csrf(new_client: Callable[..., TestClient], owner: tuple[TestClient, str], vnd_portfolio: str) -> None:
    client, token = owner
    anonymous = new_client()
    body = {"period_kind": "custom", "period_start": D1, "period_end": D8, "format": "pdf"}
    assert anonymous.post(f"/api/v1/portfolios/{vnd_portfolio}/reports", json=body).status_code == 401
    no_csrf = client.post(f"/api/v1/portfolios/{vnd_portfolio}/reports", json=body)
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "csrf_failed"


@pytest.mark.parametrize(
    "body",
    [
        {"period_kind": "month", "period_start": D1, "period_end": D8, "format": "pdf"},
        {"period_kind": "quarter", "period_start": "2026-11-01", "period_end": "2026-11-30", "format": "pdf"},
        {"period_kind": "year", "period_start": "2026-01-01", "period_end": "2026-06-30", "format": "pdf"},
        {"period_kind": "custom", "period_start": D8, "period_end": D1, "format": "pdf"},
        {"period_kind": "weekly", "period_start": D1, "period_end": D8, "format": "pdf"},
        {"period_kind": "custom", "period_start": D1, "period_end": D8, "format": "docx"},
    ],
)
def test_invalid_period_or_format_is_422(owner: tuple[TestClient, str], vnd_portfolio: str, body: dict[str, Any]) -> None:
    client, token = owner
    response = client.post(f"/api/v1/portfolios/{vnd_portfolio}/reports", json=body, headers=csrf_headers(token))
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["details"], response.text


def test_include_ai_summary_requires_assistant_enabled(owner: tuple[TestClient, str], vnd_portfolio: str) -> None:
    client, token = owner
    response = _create(client, token, vnd_portfolio, "pdf", include_ai_summary=True)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "assistant_disabled"


def test_download_before_done_is_404_report_not_ready(
    owner: tuple[TestClient, str], vnd_portfolio: str, world: Session
) -> None:
    client, _token = owner
    portfolio = world.get(Portfolio, uuid.UUID(vnd_portfolio))
    job = report_service.create_job(
        world, portfolio=portfolio, created_by=portfolio.user_id, period_kind="custom",
        period_start=date.fromisoformat(D1), period_end=date.fromisoformat(D8), fmt="pdf",
        include_ai_summary=False, now=START,
    )
    response = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job.id}/file")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "report_not_ready"


def test_tampered_file_is_refused_with_integrity_error(
    owner: tuple[TestClient, str], vnd_portfolio: str, report_dir: Any, drain: Callable[..., Any]
) -> None:
    client, token = owner
    job = _create_done(client, token, vnd_portfolio, "pdf", drain)
    files = list(report_dir.rglob(f"{job['id']}.pdf"))
    assert len(files) == 1
    files[0].write_bytes(b"%PDF-tampered")
    response = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job['id']}/file")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "report_integrity_failed"


def test_build_failure_marks_job_failed_without_leaking_detail(
    new_client: Callable[..., TestClient], world: Session, vnd_portfolio: str, tmp_path: Any, drain: Callable[..., Any]
) -> None:
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("chặn", encoding="utf-8")
    client = new_client(report_dir=str(blocker))
    login_response = login(client, EMAIL, PASSWORD_A, origin=TEST_ORIGIN)
    assert login_response.status_code == 200, login_response.text
    token = str(login_response.json()["csrf_token"])
    response = _create(client, token, vnd_portfolio, "pdf")
    assert response.status_code == 202
    summary = drain(blocker)
    assert summary["failed"] == 1
    job = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{response.json()['id']}").json()
    assert job["status"] == "failed"
    assert job["error_code"] == "report_build_failed"
    assert job["file_sha256"] is None
    assert client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job['id']}/file").status_code == 404


# --- FX-3: đối chiếu từng trường ---------------------------------------------------------------------------------

_NUM_TOKEN = r"(?<![\w.,-]){}(?![\w.,])"


def _api(client: TestClient, pid: str, path: str, **params: Any) -> Any:
    response = client.get(f"/api/v1/portfolios/{pid}/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _api_value(client: TestClient, pid: str, field_id: str, cache: dict[str, Any], world: Session) -> str | None:
    """Đáp án của một trường lấy từ API cùng kỳ và cùng as_of (không gọi lại hàm đang kiểm)."""
    if "end" not in cache:
        cache["end"] = _api(client, pid, "valuation", as_of=AS_OF)
        cache["start"] = _api(client, pid, "valuation", as_of=D1)
        cache["perf"] = _api(client, pid, "performance", as_of=AS_OF)
        cache["risk"] = _api(client, pid, "risk", as_of=AS_OF)
        cache["alloc"] = {
            dim: _api(client, pid, "allocation", dimension=dim, as_of=AS_OF)
            for dim in ("symbol", "sector", "exchange", "currency")
        }
        # Dòng giao dịch lấy từ HTTP 200 thật, không qua hàm nội bộ (V2B4-IMP-2, FX-3).
        txn_resp = client.get(f"/api/v1/portfolios/{pid}/transactions", params={"limit": 500})
        assert txn_resp.status_code == 200, txn_resp.text
        txns = txn_resp.json()["items"]
        cache["txn_source"] = "GET /transactions"
        in_period = [t for t in txns if D1 <= str(t["trade_date"]) <= D8]
        cache["txns"] = sorted(in_period, key=lambda t: (str(t["trade_date"]), t["sequence"]))
    end, start, perf, risk = cache["end"], cache["start"], cache["perf"], cache["risk"]
    if field_id == "valuation.nav.end":
        return end["nav"]
    if field_id == "valuation.nav.start":
        return start["nav"] if start["data_status"] == "ok" else None
    if field_id == "valuation.cash.end":
        return end["cash"]
    if field_id == "valuation.cash_total_base.end":
        return end["cash_total_base"]
    balance = re.fullmatch(r"valuation\.cash_by_currency\[([A-Z]{3})\]\.end", field_id)
    if balance:
        return next(item["amount"] for item in end["cash_by_currency"] if item["currency"] == balance.group(1))
    if field_id == "valuation.positions_value.end":
        return end["positions_value"]
    if field_id == "valuation.realized_pnl.end":
        return end["realized_pnl"]
    if field_id == "valuation.realized_pnl.period":
        return f"{Decimal(end['realized_pnl']) - Decimal(start['realized_pnl']):.2f}"
    if field_id == "valuation.unrealized_pnl.end":
        return end["unrealized_pnl"]
    if field_id == "performance.twr.value":
        return perf["twr"]["value"]
    if field_id == "performance.net_cash_flow_total":
        return perf["net_cash_flow_total"]
    if field_id == "risk.volatility.value":
        return risk["metrics"]["volatility"]["value"]
    if field_id == "risk.sharpe.value":
        return risk["metrics"]["sharpe"]["value"]
    if field_id == "risk.max_drawdown.value":
        return risk["metrics"]["max_drawdown"]["value"]
    match = re.fullmatch(r"allocation\.(symbol|sector|exchange|currency)\[(.+)\]\.(value|weight)", field_id)
    if match:
        dim, key, kind = match.groups()
        item = next(i for i in cache["alloc"][dim]["items"] if i["label"] == key)
        return item["value"] if kind == "value" else item["weight"]["value"]
    match = re.fullmatch(r"transactions\[(\d+)\]\.(quantity|price|amount|fee|tax)", field_id)
    if match:
        index, column = int(match.group(1)), match.group(2)
        return cache["txns"][index][column]
    raise AssertionError(f"trường chưa có đáp án API: {field_id}")


def _pdf_pages(data: bytes) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages]


def _find_pdf_line(pages: list[str], ident: str, value: str) -> tuple[int, str] | None:
    for page_no, page in enumerate(pages, start=1):
        for line in page.splitlines():
            if ident in line and re.search(_NUM_TOKEN.format(re.escape(value)), line):
                return page_no, line
    return None


def _same_number(text_value: str, number: Any) -> bool:
    try:
        return Decimal(text_value) == Decimal(str(number))
    except (InvalidOperation, TypeError, ValueError):
        return False


@pytest.mark.parametrize("fixture_name", ["vnd_portfolio", "usd_portfolio"])
def test_fx3_every_numeric_field_reconciles_api_pdf_xlsx(
    request: pytest.FixtureRequest,
    owner: tuple[TestClient, str],
    world: Session,
    drain: Callable[..., Any],
    fixture_name: str,
) -> None:
    client, token = owner
    pid = request.getfixturevalue(fixture_name)
    pdf_job = _create_done(client, token, pid, "pdf", drain)
    xlsx_job = _create_done(client, token, pid, "xlsx", drain)
    assert pdf_job["status"] == "done" and xlsx_job["status"] == "done"

    pdf_bytes = client.get(f"/api/v1/portfolios/{pid}/reports/{pdf_job['id']}/file").content
    xlsx_bytes = client.get(f"/api/v1/portfolios/{pid}/reports/{xlsx_job['id']}/file").content
    assert hashlib.sha256(pdf_bytes).hexdigest() == pdf_job["file_sha256"]
    assert hashlib.sha256(xlsx_bytes).hexdigest() == xlsx_job["file_sha256"]

    # Bố cục và sổ số liệu: dựng lại từ đúng đầu vào của tác vụ (cùng ngày, cùng now). PDF phải khớp byte với tệp đã tải.
    portfolio = world.get(Portfolio, uuid.UUID(pid))
    doc = report_service.build_document(
        world, portfolio=portfolio, period_kind="custom", period_start=date.fromisoformat(D1),
        period_end=date.fromisoformat(D8), fmt="pdf", now=START, iprm_version=API_VERSION,
    )
    assert hashlib.sha256(report_service.render_pdf(doc)).hexdigest() == pdf_job["file_sha256"]
    report_service.render_xlsx(doc)  # điền vị trí ô vào sổ
    assert doc.ledger, "báo cáo phải có số liệu có mã trường"

    pages = _pdf_pages(pdf_bytes)
    book = load_workbook(BytesIO(xlsx_bytes), data_only=True)
    cache: dict[str, Any] = {}
    rows_out: list[dict[str, Any]] = []
    failures: list[str] = []
    for entry in doc.ledger:
        api_value = _api_value(client, pid, entry.field, cache, world)
        api_ok = api_value is not None and _same_number(entry.value, api_value)

        if entry.ref[0] == "section":
            ident = entry.label
        else:
            _, t, r, _c = entry.ref
            table = doc.tables[t]
            row = table.rows[r]
            ident = " ".join(cell for col, cell in enumerate(row) if table.fields[r][col] is None and cell)
        located = _find_pdf_line(pages, ident, entry.value)
        pdf_ok = located is not None

        sheet = book[entry.sheet]
        xlsx_value = sheet[entry.cell].value
        xlsx_ok = isinstance(xlsx_value, (int, float)) and _same_number(entry.value, xlsx_value)
        row_no = int(re.sub(r"[A-Z]+", "", entry.cell))
        label_cell = sheet.cell(row=row_no, column=1).value
        if entry.ref[0] == "section":
            label_ok = label_cell == entry.label
        else:
            label_ok = str(label_cell) == str(doc.tables[entry.ref[1]].rows[entry.ref[2]][0])

        status = api_ok and pdf_ok and xlsx_ok and label_ok
        if not status:
            failures.append(entry.field)
        rows_out.append(
            {
                "field": entry.field,
                "label": entry.label,
                "value": entry.value,
                "api_value": api_value,
                "api_source": cache.get("txn_source") if entry.field.startswith("transactions[") else "API phân tích cùng as_of",
                "api_match": api_ok,
                "pdf_page": located[0] if located else None,
                "pdf_line": located[1] if located else None,
                "pdf_match": pdf_ok,
                "xlsx_sheet": entry.sheet,
                "xlsx_cell": entry.cell,
                "xlsx_value": xlsx_value,
                "xlsx_match": xlsx_ok and label_ok,
                "match": status,
                "portfolio": fixture_name,
            }
        )

    out_path = os.environ.get("IPRM_FX3_OUT")
    if out_path:
        with open(out_path, "a", encoding="utf-8") as handle:
            for row in rows_out:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    # Sharpe và các chỉ số cần đủ quan sát: kỳ một tuần của fixture ghi "chưa đủ dữ liệu", nên không có ô số.
    # Danh mục đa tiền ghi tổng quy đổi (cash_total_base); danh mục USD v1 giữ trường cash.
    cash_field = "valuation.cash_total_base.end" if fixture_name == "vnd_portfolio" else "valuation.cash.end"
    required = {"valuation.nav.end", cash_field, "performance.twr.value", "allocation.symbol[XYZ].value"}
    assert required <= {e.field for e in doc.ledger}, "thiếu trường bắt buộc trong sổ"
    assert not failures, f"trường không khớp: {failures}"
    assert len(rows_out) >= 10


def test_render_is_deterministic_for_the_same_document() -> None:
    doc = report_service.ReportDoc(
        title="Báo cáo thử",
        meta=[("Danh mục", "Thử nghiệm")],
        sections=[report_service.ReportSection("Tổng quan", [("NAV cuối kỳ (USD)", "1003.00")])],
        tables=[report_service.ReportTable("Giao dịch", ["Ngày", "Loại"], [["2026-11-02", "buy"]])],
    )
    first = report_service.render_pdf(doc)
    second = report_service.render_pdf(doc)
    assert hashlib.sha256(first).hexdigest() == hashlib.sha256(second).hexdigest()
    assert "1003.00" in " ".join(_pdf_pages(first))


def test_report_with_ai_summary_embeds_guarded_section_and_counts_one_ai_call(
    owner: tuple[TestClient, str], vnd_portfolio: str, drain: Callable[..., Any]
) -> None:
    client, token = owner
    enable = client.patch("/api/v1/profile", json={"assistant_enabled": True}, headers=csrf_headers(token))
    assert enable.status_code == 200, enable.text
    job = _create_done(client, token, vnd_portfolio, "pdf", drain, include_ai_summary=True)
    assert job["status"] == "done", job
    text_out = " ".join(_pdf_pages(client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job['id']}/file").content))
    assert "Tóm tắt trợ lý AI" in text_out
    assert "Miễn trừ" in text_out
    usage = client.get("/api/v1/assistant/usage").json()
    assert usage["used"] == 1


# ---------- V2B4-Q03 · file_size: số byte khớp tệp tải về và file_sha256 ----------


@pytest.mark.parametrize(("fixture_name", "fmt"), [("vnd_portfolio", "pdf"), ("usd_portfolio", "xlsx")])
def test_file_size_equals_downloaded_bytes_on_create_list_and_detail(
    request: pytest.FixtureRequest, owner: tuple[TestClient, str], fixture_name: str, fmt: str, drain: Callable[..., Any]
) -> None:
    client, token = owner
    pid = request.getfixturevalue(fixture_name)
    job = _create_done(client, token, pid, fmt, drain)
    assert isinstance(job["file_size"], int) and job["file_size"] > 0, job

    data = client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}/file").content
    assert job["file_size"] == len(data)
    assert hashlib.sha256(data).hexdigest() == job["file_sha256"]

    detail = client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}").json()
    assert detail["file_size"] == len(data)
    listed = {row["id"]: row for row in client.get(f"/api/v1/portfolios/{pid}/reports").json()["items"]}
    assert listed[job["id"]]["file_size"] == len(data)


def test_file_size_is_null_until_the_file_exists(
    owner: tuple[TestClient, str], vnd_portfolio: str, drain: Callable[..., Any]
) -> None:
    client, token = owner
    queued = _create(client, token, vnd_portfolio, "pdf")
    assert queued.status_code == 202, queued.text
    assert queued.json()["file_size"] is None
    assert client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{queued.json()['id']}").json()["file_size"] is None


def test_file_size_is_null_when_stored_file_no_longer_matches_its_hash(
    owner: tuple[TestClient, str], vnd_portfolio: str, report_dir: Any, drain: Callable[..., Any]
) -> None:
    client, token = owner
    job = _create_done(client, token, vnd_portfolio, "pdf", drain)
    files = list(report_dir.rglob(f"{job['id']}.pdf"))
    assert len(files) == 1
    files[0].write_bytes(b"%PDF-tampered")
    detail = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job['id']}").json()
    assert detail["file_size"] is None
    assert detail["file_sha256"] == job["file_sha256"]


@pytest.mark.parametrize("complete_end", [False, True], ids=["missing-close-and-fx", "complete-month"])
def test_fx3_month_report_metadata_tracks_prices_used_in_period(
    owner: tuple[TestClient, str], vnd_portfolio: str, world: Session, report_dir: Any,
    clock: FakeClock, complete_end: bool,
) -> None:
    clock.now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    end = "2026-11-30"
    if complete_end:
        xyz = world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one()
        for day in (12, 13, 16, 17, 18, 19, 20, 23, 24, 25, 27, 30):
            session_date = date(2026, 11, day)
            world.add(PriceHistory(asset_id=xyz, session_date=session_date, close=Decimal("120"),
                                   source="fixture", is_simulated=True))
            world.add(FxRate(base="USD", quote="VND", rate_date=session_date, rate=Decimal("25900")))
    else:
        world.execute(text("DELETE FROM fx_rates WHERE rate_date > '2026-11-03'"))
    world.commit()

    client, _ = owner
    session = login(client, EMAIL, PASSWORD_A, origin=TEST_ORIGIN)
    assert session.status_code == 200, session.text
    token = session.json()["csrf_token"]
    path = f"{PORTFOLIOS}/{vnd_portfolio}"
    valuation_response = client.get(f"{path}/valuation", params={"as_of": end})
    performance_response = client.get(f"{path}/performance", params={"as_of": end, "period": "1M"})
    assert valuation_response.status_code == 200, valuation_response.text
    assert performance_response.status_code == 200, performance_response.text
    valuation = valuation_response.json()
    performance = performance_response.json()
    assert (performance["price_source"], performance["is_simulated"]) == ("fixture", True)
    if complete_end:
        assert valuation["nav"] == "284900000"
        assert performance["twr"]["value"] is not None
    else:
        assert valuation["data_status"] == "missing_fx"
        assert valuation["nav"] is None
        assert valuation["price_source"] is None and valuation["is_simulated"] is False
        assert performance["twr"]["value"] is None

    for fmt in ("pdf", "xlsx"):
        job = _create_done(
            client, token, vnd_portfolio, fmt,
            lambda: report_service.process_queued(
                world.get_bind(), report_dir=str(report_dir), now=clock.now, iprm_version=API_VERSION,
            ),
            period_kind="month", period_start="2026-11-01", period_end=end,
        )
        assert job["status"] == "done", job
        download = client.get(f"{path}/reports/{job['id']}/file")
        assert download.status_code == 200
        assert hashlib.sha256(download.content).hexdigest() == job["file_sha256"]
        if fmt == "pdf":
            report = " ".join(" ".join(_pdf_pages(download.content)).split())
            assert "Nguồn giá fixture" in report
            assert "Dữ liệu mô phỏng Có (dữ liệu mô phỏng)" in report
        else:
            with BytesIO(download.content) as data:
                book = load_workbook(data, data_only=True)
                rows = {row[0]: row[1] for row in book.worksheets[0].values if row[0]}
                assert rows["Nguồn giá"] == "fixture"
                assert rows["Dữ liệu mô phỏng"] == "Có (dữ liệu mô phỏng)"
                book.close()


def test_worker_recovers_running_job_left_by_stopped_worker(
    owner: tuple[TestClient, str], vnd_portfolio: str, world: Session, report_dir: Any, drain: Callable[..., Any]
) -> None:
    # F14: worker dừng sau khi ghi running nhưng trước khi xong; lượt worker kế tiếp
    # phải dựng lại job đó tới done và chủ tải được tệp khớp file_sha256.
    client, token = owner
    response = _create(client, token, vnd_portfolio, "xlsx")
    assert response.status_code == 202, response.text
    job_id = response.json()["id"]
    world.execute(text("UPDATE report_jobs SET status = 'running' WHERE id = :id"), {"id": job_id})
    world.commit()
    # Tệp dở dang của lượt chết không được che tệp đúng của lượt phục hồi.
    partial = report_dir / vnd_portfolio / f"{job_id}.xlsx"
    partial.parent.mkdir(parents=True, exist_ok=True)
    partial.write_bytes(b"partial-from-stopped-worker")

    summary = drain()
    assert summary["processed"] >= 1 and summary["done"] == 1 and summary["failed"] == 0, summary
    job = client.get(f"{PORTFOLIOS}/{vnd_portfolio}/reports/{job_id}").json()
    assert job["status"] == "done", job
    download = client.get(f"{PORTFOLIOS}/{vnd_portfolio}/reports/{job_id}/file")
    assert download.status_code == 200, download.text
    assert hashlib.sha256(download.content).hexdigest() == job["file_sha256"]


def test_second_worker_does_not_steal_actively_running_job(
    owner: tuple[TestClient, str], vnd_portfolio: str, world: Session, report_dir: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # F14: job đang được worker khác xử lý (render còn treo) không được bị worker thứ hai
    # dựng lại song song, đánh dấu failed hay ghi tệp đè.
    client, token = owner
    response = _create(client, token, vnd_portfolio, "pdf")
    assert response.status_code == 202, response.text
    job_id = uuid.UUID(response.json()["id"])
    entered = threading.Event()
    release = threading.Event()
    render_calls: list[int] = []
    real_render = report_service.render_pdf

    def blocking_render(doc: Any) -> bytes:
        render_calls.append(1)
        entered.set()
        assert release.wait(timeout=30)
        return real_render(doc)

    monkeypatch.setattr(report_service, "render_pdf", blocking_render)
    outcome: dict[str, Any] = {}

    def first_worker() -> None:
        outcome["attempted"] = report_service.run_job(
            job_id, bind=world.get_bind(), report_dir=str(report_dir), now=START, iprm_version=API_VERSION
        )

    thread = threading.Thread(target=first_worker, daemon=True)
    thread.start()
    try:
        assert entered.wait(timeout=30), "worker thứ nhất chưa vào render"
        summary = report_service.process_queued(
            world.get_bind(), report_dir=str(report_dir), now=START, iprm_version=API_VERSION
        )
        assert summary["processed"] == 0, summary
        assert summary["job_ids"] == [], summary
        world.expire_all()
        assert world.get(report_service.ReportJob, job_id).status == "running"
    finally:
        release.set()
        thread.join(timeout=30)
    assert not thread.is_alive()
    assert len(render_calls) == 1
    world.expire_all()
    finished = world.get(report_service.ReportJob, job_id)
    assert finished.status == "done"
    assert finished.file_sha256


def test_two_workers_concurrent_queued_job_is_built_once(
    owner: tuple[TestClient, str], vnd_portfolio: str, world: Session, report_dir: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # F14: hai lượt process_queued đồng thời trên cùng job queued chỉ dựng một lần.
    client, token = owner
    response = _create(client, token, vnd_portfolio, "xlsx")
    assert response.status_code == 202, response.text
    job_id = response.json()["id"]
    render_calls: list[int] = []
    real_render = report_service.render_xlsx

    def counting_render(doc: Any) -> bytes:
        render_calls.append(1)
        threading.Event().wait(timeout=0.3)
        return real_render(doc)

    monkeypatch.setattr(report_service, "render_xlsx", counting_render)
    summaries: list[dict[str, Any]] = []
    barrier = threading.Barrier(2)

    def worker() -> None:
        barrier.wait(timeout=10)
        summaries.append(
            report_service.process_queued(
                world.get_bind(), report_dir=str(report_dir), now=START, iprm_version=API_VERSION
            )
        )

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert all(not thread.is_alive() for thread in threads)
    assert sum(item["processed"] for item in summaries) == 1, summaries
    assert len(render_calls) == 1, render_calls
    job = client.get(f"{PORTFOLIOS}/{vnd_portfolio}/reports/{job_id}").json()
    assert job["status"] == "done", job
    download = client.get(f"{PORTFOLIOS}/{vnd_portfolio}/reports/{job_id}/file")
    assert download.status_code == 200
    assert hashlib.sha256(download.content).hexdigest() == job["file_sha256"]
