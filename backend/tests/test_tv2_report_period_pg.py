"""E6 · hiệu suất và rủi ro của báo cáo tính theo kỳ đã chọn, và bảng giao dịch có cột thuế.

Đáp án tính tay. FX-1 kỳ 03–04/11: NAV đầu kỳ 99.962.500, cuối kỳ 104.932.500 VND, không có dòng tiền ngoài:
TWR 4,97% (toàn lịch sử là 4,93%). Danh mục USD kỳ 10–11/11: NAV 10.500 → 11.000, TWR 4,76% (toàn lịch sử 10,00%).
Bán 400 × 30.000 VND chịu thuế theo biểu phí fixture. Dữ liệu mô phỏng.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.version import API_VERSION
from app.db.models import Portfolio
from app.services import reports as report_service
from tests.conftest import START
from tests.test_reports_pg import drain, owner, report_dir, usd_portfolio, vnd_portfolio, world  # noqa: F401
from tests.test_tv3_t34_bao_cao import fx1_portfolio  # noqa: F401

pytestmark = pytest.mark.postgres


def _document(world: Session, pid: str, start: str, end: str) -> Any:
    world.expire_all()
    doc = report_service.build_document(
        world, portfolio=world.get(Portfolio, uuid.UUID(pid)), period_kind="custom",
        period_start=date.fromisoformat(start), period_end=date.fromisoformat(end), fmt="pdf", now=START,
        iprm_version=API_VERSION,
    )
    report_service.render_pdf(doc)
    report_service.render_xlsx(doc)
    return doc


def _value(doc: Any, field: str) -> str:
    return str(next(entry.value for entry in doc.ledger if entry.field == field))


def test_vnd_report_twr_covers_only_the_chosen_period(fx1_portfolio: str, world: Session) -> None:
    doc = _document(world, fx1_portfolio, "2026-11-03", "2026-11-04")

    assert (_value(doc, "valuation.nav.start"), _value(doc, "valuation.nav.end")) == ("99962500", "104932500")
    assert _value(doc, "performance.twr.value") == "4.97"


def test_report_from_the_first_trade_equals_full_history(fx1_portfolio: str, world: Session) -> None:
    assert _value(_document(world, fx1_portfolio, "2026-11-02", "2026-11-04"), "performance.twr.value") == "4.93"


def test_usd_report_twr_covers_only_the_chosen_period(usd_portfolio: str, world: Session) -> None:
    doc = _document(world, usd_portfolio, "2026-11-10", "2026-11-11")

    assert _value(doc, "performance.twr.value") == "4.76"


def test_transaction_table_has_a_tax_column_matching_the_api(
    owner: tuple[TestClient, str], fx1_portfolio: str, world: Session
) -> None:
    doc = _document(world, fx1_portfolio, "2026-11-02", "2026-11-04")
    api = owner[0].get(f"/api/v1/portfolios/{fx1_portfolio}/transactions", params={"limit": 50}).json()["items"]
    taxes = [row["tax"] for row in sorted(api, key=lambda row: (row["trade_date"], row["sequence"]))]

    table = next(table for table in doc.tables if "Thuế" in table.header)

    column = table.header.index("Thuế")
    assert [row[column] for row in table.rows] == taxes
    assert any(tax not in ("0", "0.00") for tax in taxes)


def test_performance_labels_and_cash_flow_name_the_chosen_period(fx1_portfolio: str, world: Session) -> None:
    doc = _document(world, fx1_portfolio, "2026-11-03", "2026-11-04")

    section = next(section for section in doc.sections if section.title == "Hiệu suất")
    assert [label for label, _ in section.rows] == ["TWR trong kỳ (%)", "Dòng tiền ròng trong kỳ (VND)"]
    assert _value(doc, "performance.net_cash_flow_total") == "0"
