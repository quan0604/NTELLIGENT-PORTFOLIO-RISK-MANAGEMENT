"""Mục "So sánh chỉ số" trong báo cáo PDF/XLSX khớp API getBenchmarkAnalytics trên PostgreSQL (V2 đợt 2, E6).

Chỉ số chuẩn mặc định theo tiền cơ sở: VNINDEX cho VND, SPX cho USD. Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from typing import Any

import pytest
from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.version import API_VERSION
from app.db.models import Portfolio, PriceHistory
from app.services.benchmark import seed_demo_benchmarks
from app.services.markets import seed_market_demo
from app.services.reports import build_document, render_xlsx
from tests.conftest import START
from tests.helpers import csrf_headers
from tests.test_benchmark_pg import (
    BASE_LEVEL,
    SESSIONS_NEEDED,
    _level_series,
    _portfolio,
    _replace_spx_levels,
    _sessions,
    fx5,
    fx5_market,
)
from tests.test_reports_pg import (
    _api,
    _create_done,
    _find_pdf_line,
    _pdf_pages,
    _post,
    drain,
    owner,
    report_dir,
    vnd_portfolio,
    world,
)

pytestmark = pytest.mark.postgres

SECTION = "So sánh chỉ số"
BENCHMARK_FIELDS = {
    "benchmark.observations",
    "benchmark.twr_portfolio",
    "benchmark.twr_benchmark",
    "benchmark.excess_return",
    "benchmark.beta",
    "benchmark.alpha",
    "benchmark.tracking_error",
    "benchmark.information_ratio",
}


@pytest.fixture
def vn_market(world: Session, fx5: dict) -> dict[str, Any]:
    """Mã mô phỏng VND trên lịch XNYS và VNINDEX, mỗi bên 26 phiên, lấy từ cùng fixture FX-5."""
    seed_market_demo(world, now=START)
    seed_demo_benchmarks(world)
    sessions = _sessions()
    assert len(sessions) == SESSIONS_NEEDED
    stock_id = int(
        world.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                " VALUES ('BMKVN', 'Mã kiểm đợt 2 VND', 'stock', 'VND', 'XNYS', true, 1) RETURNING id"
            )
        ).scalar_one()
    )
    vnindex_id = int(world.execute(text("SELECT asset_id FROM benchmarks WHERE code = 'VNINDEX'")).scalar_one())
    world.execute(text("DELETE FROM price_history WHERE asset_id = :a"), {"a": vnindex_id})
    for asset_id, levels in (
        (stock_id, _level_series(fx5["portfolio_returns"])),
        (vnindex_id, _level_series(fx5["benchmark"]["returns"])),
    ):
        for day, level in zip(sessions, levels):
            world.add(PriceHistory(asset_id=asset_id, session_date=day, close=level, source="fixture", is_simulated=True))
    world.commit()
    return {"stock_id": stock_id, "sessions": sessions}


def _vn_portfolio(owner: tuple[Any, str], market: dict[str, Any], name: str = "Đợt 2 VND") -> str:
    client, token = owner
    created = client.post("/api/v1/portfolios", json={"name": name, "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    day0 = market["sessions"][0].isoformat()
    _post(client, pid, token, {"type": "deposit", "trade_date": day0, "currency": "VND", "amount": "1000.00"})
    _post(client, pid, token, {"type": "buy", "trade_date": day0, "asset_id": str(market["stock_id"]),
                               "quantity": "1", "price": "1000", "fee": "0"})
    return pid


def _expected_from_api(client: Any, pid: str, code: str, as_of: str) -> dict[str, Any]:
    bench = _api(client, pid, "benchmark", as_of=as_of, period="ALL", code=code)
    values = {"benchmark.observations": str(bench["observations"])}
    for key in ("twr_portfolio", "twr_benchmark", "excess_return", "beta", "alpha", "tracking_error", "information_ratio"):
        values[f"benchmark.{key}"] = bench[key]
    return {"bench": bench, "values": values}


def _check_report_matches_api(owner, world, drain, pid: str, code: str, start: str, end: str) -> dict[str, Any]:
    """Tạo PDF và XLSX cùng kỳ; mọi ô số của mục so sánh phải khớp API, PDF và XLSX."""
    client, token = owner
    downloads = {}
    for fmt in ("pdf", "xlsx"):
        job = _create_done(client, token, pid, fmt, drain, period_start=start, period_end=end)
        assert job["status"] == "done" and job["iprm_version"] == API_VERSION, job
        response = client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}/file")
        assert response.status_code == 200
        downloads[fmt] = response.content
    portfolio = world.get(Portfolio, uuid.UUID(pid))
    doc = build_document(world, portfolio=portfolio, period_kind="custom", period_start=date.fromisoformat(start),
                         period_end=date.fromisoformat(end), fmt="pdf", now=START, iprm_version=API_VERSION)
    render_xlsx(doc)
    expected = _expected_from_api(client, pid, code, end)
    pages = _pdf_pages(downloads["pdf"])
    book = load_workbook(BytesIO(downloads["xlsx"]), data_only=True)
    numeric = [entry for entry in doc.ledger if entry.field.startswith("benchmark.")]
    assert {entry.field for entry in numeric} == set(expected["values"]) & BENCHMARK_FIELDS
    for entry in numeric:
        assert Decimal(entry.value) == Decimal(str(expected["values"][entry.field])), entry.field
        assert Decimal(entry.value) == Decimal(str(book[entry.sheet][entry.cell].value)), entry.field
        assert _find_pdf_line(pages, entry.label, entry.value) is not None, entry.field
    assert SECTION in "".join(pages)
    assert SECTION in [row[0] for sheet in book for row in sheet.iter_rows(values_only=True)]
    return {"bench": expected["bench"], "doc": doc, "pages": pages, "book": book, "downloads": downloads}


def test_vnd_portfolio_report_shows_vnindex_cell_for_cell_with_api(owner, world, vn_market, drain):
    client, _token = owner
    pid = _vn_portfolio(owner, vn_market)
    start, end = vn_market["sessions"][0].isoformat(), vn_market["sessions"][-1].isoformat()
    result = _check_report_matches_api(owner, world, drain, pid, "VNINDEX", start, end)
    bench = result["bench"]
    assert bench["benchmark"] == "VNINDEX" and bench["status"] == "ok"
    assert bench["observations"] == SESSIONS_NEEDED - 1 and bench["beta"] is not None
    text_pdf = " ".join(" ".join(result["pages"]).split())
    assert "Chỉ số chuẩn VNINDEX" in text_pdf
    assert ("Chỉ số chuẩn", "VNINDEX") in [row[:2] for row in result["book"]["Tổng quan"].iter_rows(values_only=True)]


def test_usd_portfolio_report_uses_spx_by_default(owner, world, fx5_market, drain):
    pid = _portfolio(owner, fx5_market)
    start, end = fx5_market["sessions"][0].isoformat(), fx5_market["sessions"][-1].isoformat()
    result = _check_report_matches_api(owner, world, drain, pid, "SPX", start, end)
    assert result["bench"]["benchmark"] == "SPX"
    text_pdf = " ".join(" ".join(result["pages"]).split())
    assert "SPX" in text_pdf and "VNINDEX" not in text_pdf


def test_short_series_writes_status_and_no_invented_numbers(owner, world, fx5_market, drain, db_session: Session):
    _replace_spx_levels(db_session, fx5_market, [BASE_LEVEL * (Decimal("1") + Decimal(i) / 100) for i in range(20)])
    pid = _portfolio(owner, fx5_market)
    start, end = fx5_market["sessions"][0].isoformat(), fx5_market["sessions"][-1].isoformat()
    client, token = owner
    api = _api(client, pid, "benchmark", as_of=end, period="ALL", code="SPX")
    assert api["status"] == "insufficient_data" and api["observations"] == 19 and api["beta"] is None
    job = _create_done(client, token, pid, "pdf", drain, period_start=start, period_end=end)
    assert job["status"] == "done"
    doc = build_document(world, portfolio=world.get(Portfolio, uuid.UUID(pid)), period_kind="custom",
                         period_start=date.fromisoformat(start), period_end=date.fromisoformat(end), fmt="pdf",
                         now=START, iprm_version=API_VERSION)
    fields = {entry.field for entry in doc.ledger if entry.field.startswith("benchmark.")}
    assert fields == {"benchmark.observations"}
    body = " ".join(" ".join(_pdf_pages(client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}/file").content)).split())
    assert "insufficient_data" in body and "insufficient_observations" in body
    assert "Beta" in body and "không tính được" in body


def test_portfolio_without_transactions_still_builds_report(owner, world, vn_market, drain):
    client, token = owner
    created = client.post("/api/v1/portfolios", json={"name": "Đợt 2 trống", "base_currency": "VND"},
                          headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    job = _create_done(client, token, pid, "xlsx", drain, period_start="2026-11-02", period_end="2026-11-04")
    assert job["status"] == "done", job
    doc = build_document(world, portfolio=world.get(Portfolio, uuid.UUID(pid)), period_kind="custom",
                         period_start=date(2026, 11, 2), period_end=date(2026, 11, 4), fmt="xlsx",
                         now=START, iprm_version=API_VERSION)
    section = next(s for s in doc.sections if s.title == SECTION)
    assert section.rows and section.fields[0] is None
    assert not [entry for entry in doc.ledger if entry.field.startswith("benchmark.beta")]


def test_base_without_default_benchmark_writes_message_not_a_guess(world):
    from app.services import report_benchmark

    portfolio = SimpleNamespace(id=uuid.uuid4(), base_currency="EUR")
    rows, fields = report_benchmark.benchmark_rows(
        world, portfolio=portfolio, period_start=date(2026, 11, 2), period_end=date(2026, 11, 4), now=START
    )
    assert rows == [("Chỉ số chuẩn", "không có chỉ số chuẩn mặc định cho tiền cơ sở EUR")]
    assert fields == [None]
