"""Đối chiếu số trong báo cáo FX-1/3/5 và dữ kiện trợ lý trên PostgreSQL."""

import hashlib
from datetime import date
from decimal import Decimal
from io import BytesIO
import json
import os
from pathlib import Path
import re
import uuid

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from app.core.version import API_VERSION
from app.db.models import Asset, Portfolio, PriceHistory
from app.services.assistant import DISCLAIMER, build_pack
from app.services.markets import seed_market_demo
from app.services.reports import build_document, render_xlsx
from tests.conftest import START
from tests.helpers import csrf_headers
from tests.test_benchmark_pg import _portfolio, fx5, fx5_market
from tests.test_reports_pg import (
    _api, _create_done, _find_pdf_line, _pdf_pages, _post, drain, owner, report_dir, vnd_portfolio, world,
)

pytestmark = pytest.mark.postgres


@pytest.fixture
def fx1_portfolio(owner, world):
    client, token = owner
    seed_market_demo(world, now=START)
    asset = world.scalar(select(Asset).where(Asset.symbol == "ABC", Asset.exchange == "XSTC"))
    if asset is None:
        asset = Asset(symbol="ABC", name="ABC mô phỏng", asset_type="stock", currency="VND",
                      exchange="XSTC", is_active=True, lot_size=100, sector="Công nghệ")
        world.add(asset)
        world.flush()
    for day, level in (("2026-11-03", "25000"), ("2026-11-04", "30000")):
        world.add(PriceHistory(asset_id=asset.id, currency="VND", session_date=date.fromisoformat(day),
                               close=Decimal(level), source="fixture", is_simulated=True))
    world.commit()
    opened = client.post("/api/v1/portfolios", json={"name": "Báo cáo FX-1", "base_currency": "VND"},
                         headers=csrf_headers(token))
    assert opened.status_code == 201
    pid = opened.json()["id"]
    _post(client, pid, token, {"type": "deposit", "trade_date": "2026-11-02", "currency": "VND", "amount": "100000000"})
    for day, side, quantity, price in (("2026-11-03", "buy", "1000", "25000"), ("2026-11-04", "sell", "400", "30000")):
        _post(client, pid, token, {"type": side, "trade_date": day, "asset_id": str(asset.id),
                                  "quantity": quantity, "price": price})
    return pid


def _read_expected(client, pid, start, end):
    first = _api(client, pid, "valuation", as_of=start)
    last = _api(client, pid, "valuation", as_of=end)
    perf = _api(client, pid, "performance", as_of=end)
    risk = _api(client, pid, "risk", as_of=end)["metrics"]
    currency_amounts = {
        f"valuation.{key}.end": last[key]
        for key in ("nav", "cash", "positions_value", "realized_pnl", "unrealized_pnl")
    }
    values = {
        **currency_amounts, "valuation.nav.start": first["nav"],
        "valuation.realized_pnl.period": Decimal(last["realized_pnl"]) - Decimal(first["realized_pnl"]),
        "performance.twr.value": perf["twr"]["value"],
        "performance.net_cash_flow_total": perf["net_cash_flow_total"],
        **{f"risk.{key}.value": risk[key]["value"] for key in ("volatility", "sharpe", "max_drawdown")},
    }
    # Danh mục đa tiền: báo cáo ghi tổng tiền mặt quy đổi và số dư từng đồng tiền (V2S-G).
    if "cash_total_base" in last:
        values["valuation.cash_total_base.end"] = last["cash_total_base"]
        for item in last["cash_by_currency"]:
            values[f"valuation.cash_by_currency[{item['currency']}].end"] = item["amount"]
    for dimension in ("symbol", "sector", "exchange", "currency"):
        for row in _api(client, pid, "allocation", as_of=end, dimension=dimension)["items"]:
            prefix = f"allocation.{dimension}[{row['label']}]"
            values[f"{prefix}.value"] = row["value"]
            values[f"{prefix}.weight"] = row["weight"]["value"]
    # Mục so sánh chỉ số (V2 đợt 2): chỉ số chuẩn mặc định theo tiền cơ sở, cùng kỳ; ô không tính được không có số.
    # Danh mục chưa có chỉ số chuẩn trong dữ liệu (FX-1, FX-3 không nạp VNINDEX) thì API 422, báo cáo chỉ ghi trạng thái.
    bench_response = client.get(f"/api/v1/portfolios/{pid}/benchmark", params={"as_of": end, "period": "ALL"})
    if bench_response.status_code == 200:
        bench = bench_response.json()
        values["benchmark.observations"] = str(bench["observations"])
        for key in ("twr_portfolio", "twr_benchmark", "excess_return", "beta", "alpha", "tracking_error",
                    "information_ratio"):
            if bench[key] is not None:
                values[f"benchmark.{key}"] = bench[key]
    rows = _api(client, pid, "transactions", limit=500)["items"]
    rows = sorted((row for row in rows if start <= row["trade_date"] <= end),
                  key=lambda row: (row["trade_date"], row["sequence"]))
    for index, row in enumerate(rows):
        for key in ("quantity", "price", "amount", "fee", "tax"):
            values[f"transactions[{index}].{key}"] = row.get(key)
    return values


@pytest.mark.parametrize("case", ["FX-1", "FX-3", "FX-5"])
def test_tv3_t34_report_download_reconciles_every_rendered_number(case, request, owner, world, drain):
    client, token = owner
    if case == "FX-1":
        pid = request.getfixturevalue("fx1_portfolio")
        start, end = "2026-11-02", "2026-11-04"
    elif case == "FX-3":
        pid = request.getfixturevalue("vnd_portfolio")
        start, end = "2026-11-02", "2026-11-03"
    else:
        market = request.getfixturevalue("fx5_market")
        pid = _portfolio(owner, market)
        start, end = [day.isoformat() for day in (market["sessions"][0], market["sessions"][-1])]
    downloads = {}
    for fmt in ("pdf", "xlsx"):
        job = _create_done(client, token, pid, fmt, drain, period_start=start, period_end=end)
        assert job["status"] == "done" and job["iprm_version"] == API_VERSION, job
        response = client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}/file")
        assert response.status_code == 200
        assert hashlib.sha256(response.content).hexdigest() == job["file_sha256"]
        downloads[fmt] = response.content
    portfolio = world.get(Portfolio, uuid.UUID(pid))
    doc = build_document(world, portfolio=portfolio, period_kind="custom", period_start=date.fromisoformat(start),
                         period_end=date.fromisoformat(end), fmt="pdf", now=START, iprm_version=API_VERSION)
    render_xlsx(doc)
    expected = _read_expected(client, pid, start, end)
    if case == "FX-1":
        assert expected["valuation.nav.end"] == "104932500"
    if case == "FX-3":
        assert expected["valuation.nav.end"] == "271950000"
    if case == "FX-5":
        bench = _api(client, pid, "benchmark", as_of=end, period="ALL", code="SPX")
        assert bench["status"] == "ok" and bench["beta"] == "1.20000000"
    pages = _pdf_pages(downloads["pdf"])
    book = load_workbook(BytesIO(downloads["xlsx"]), data_only=True)
    assert API_VERSION in "".join(pages)
    assert len(doc.ledger) >= 10
    for number in doc.ledger:
        assert Decimal(number.value) == Decimal(str(expected[number.field])), number.field
        assert Decimal(number.value) == Decimal(str(book[number.sheet][number.cell].value)), number.field
        if number.ref[0] == "section":
            identifier = number.label
        else:
            _, table, row, _ = number.ref
            linked = doc.tables[table]
            identifier = " ".join(cell for col, cell in enumerate(linked.rows[row])
                                  if linked.fields[row][col] is None and cell)
        assert _find_pdf_line(pages, identifier, number.value) is not None, number.field
    assert not re.search("Nội dung do trợ lý AI tạo", "".join(pages))
    if path := os.environ.get("IPRM_T34_EVIDENCE"):
        folder = Path(path)
        for fmt, body in downloads.items():
            (folder / f"{case}.{fmt}").write_bytes(body)
        result = {"case": case, "numeric_checks": len(doc.ledger), "version": API_VERSION,
                  "file_sha256": {fmt: hashlib.sha256(body).hexdigest() for fmt, body in downloads.items()}}
        (folder / f"{case}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def test_tv3_t34_current_fx3_facts_match_shared_api(owner, world, vnd_portfolio):
    client, _ = owner
    day = date(2026, 11, 3)
    portfolio = world.get(Portfolio, uuid.UUID(vnd_portfolio))
    pack = build_pack(world, portfolio, day, "ALL", START)
    api = _api(client, vnd_portfolio, "valuation", as_of=day.isoformat())
    perf = _api(client, vnd_portfolio, "performance", as_of=day.isoformat())
    facts = pack.facts_by_id()
    assert facts["nav"]["value"] == api["nav"] == "271950000"
    assert facts["unrealized_pnl"]["value"] == api["unrealized_pnl"] == "17950000"
    assert facts["twr"]["value"] == perf["twr"]["value"] == "7.07"
    if path := os.environ.get("IPRM_T34_EVIDENCE"):
        (Path(path) / "fx3-facts-runtime.json").write_text(
            json.dumps(pack.payload(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


@pytest.mark.parametrize("fmt", ["pdf", "xlsx"])
def test_tv3_t34_report_ai_choice_preserves_exact_disclaimer(fmt, owner, vnd_portfolio, drain):
    client, token = owner
    enabled = client.patch("/api/v1/profile", json={"assistant_enabled": True}, headers=csrf_headers(token))
    assert enabled.status_code == 200

    heading = "Tóm tắt trợ lý AI (tham khảo)"
    for include_summary in (False, True):
        job = _create_done(client, token, vnd_portfolio, fmt, drain, include_ai_summary=include_summary)
        response = client.get(f"/api/v1/portfolios/{vnd_portfolio}/reports/{job['id']}/file")
        assert response.status_code == 200
        if fmt == "pdf":
            text = " ".join(" ".join(_pdf_pages(response.content)).split())
            assert (heading in text) is include_summary
            assert (DISCLAIMER in text) is include_summary
        else:
            book = load_workbook(BytesIO(response.content), data_only=True)
            values = [cell for sheet in book for row in sheet.values for cell in row]
            assert (heading in values) is include_summary
            assert (DISCLAIMER in values) is include_summary
