"""V2S-G · mục tiền mặt của báo cáo và facts pack dùng tổng quy đổi (`cash_total_base`) cho danh mục đa tiền.

Danh mục VND đã đổi hết VND sang USD: số dư đồng cơ sở bằng 0 nhưng tổng quy đổi dương. Dữ liệu mô phỏng.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.version import API_VERSION
from app.db.models import Portfolio
from app.services import assistant as assistant_service
from app.services import reports as report_service
from tests.conftest import START
from tests.test_reports_pg import AS_OF, D1, D8, drain, owner, report_dir, usd_portfolio, vnd_portfolio, world  # noqa: F401

pytestmark = pytest.mark.postgres


def _document(world: Session, pid: str) -> Any:
    world.expire_all()
    doc = report_service.build_document(
        world, portfolio=world.get(Portfolio, uuid.UUID(pid)), period_kind="custom",
        period_start=date.fromisoformat(D1), period_end=date.fromisoformat(D8), fmt="pdf", now=START,
        iprm_version=API_VERSION,
    )
    report_service.render_pdf(doc)
    report_service.render_xlsx(doc)
    return doc


def _entries(doc: Any) -> dict[str, tuple[str, str]]:
    return {entry.field: (entry.label, str(entry.value)) for entry in doc.ledger if entry.field.startswith("valuation.cash")}


def _pack(world: Session, pid: str) -> Any:
    world.expire_all()
    return assistant_service.build_pack(world, world.get(Portfolio, uuid.UUID(pid)), date.fromisoformat(AS_OF), None, START)


def _drop_late_rates(world: Session) -> None:
    world.execute(text("delete from fx_rates where rate_date >= '2026-11-04'"))
    world.commit()


def test_report_total_cash_is_converted_total_with_balances_by_currency(
    owner: tuple[TestClient, str], vnd_portfolio: str, world: Session
) -> None:
    api = owner[0].get(f"/api/v1/portfolios/{vnd_portfolio}/valuation", params={"as_of": AS_OF}).json()
    assert api["cash"] == "0" and api["cash_total_base"] == "129500000"  # 5000 USD × 25900

    entries = _entries(_document(world, vnd_portfolio))

    assert entries["valuation.cash_total_base.end"] == ("Tiền mặt quy đổi (VND)", "129500000")
    assert entries["valuation.cash_by_currency[USD].end"] == ("Số dư tiền mặt (USD)", "5000.00")
    assert "valuation.cash.end" not in entries


def test_report_says_missing_fx_instead_of_a_total(vnd_portfolio: str, world: Session) -> None:
    _drop_late_rates(world)

    doc = _document(world, vnd_portfolio)

    entries = _entries(doc)
    assert "valuation.cash_total_base.end" not in entries
    assert entries["valuation.cash_by_currency[USD].end"] == ("Số dư tiền mặt (USD)", "5000.00")
    rows = [row for section in doc.sections for row in section.rows]
    shown = [row for row in rows if str(row[0]) == "Tiền mặt quy đổi (VND)"]
    assert [str(row[1]) for row in shown] == ["chưa đủ dữ liệu: thiếu tỷ giá"]


def test_facts_pack_uses_converted_total(vnd_portfolio: str, world: Session) -> None:
    facts = {fact["id"]: fact for fact in _pack(world, vnd_portfolio).facts}

    assert (facts["cash"]["value"], facts["cash"]["unit"]) == ("129500000", "VND")


def test_facts_pack_records_missing_fx_for_cash(vnd_portfolio: str, world: Session) -> None:
    _drop_late_rates(world)

    pack = _pack(world, vnd_portfolio)

    # Gói dữ kiện V3S4b giữ dữ kiện null kèm trạng thái và lý do.
    cash = next(fact for fact in pack.facts if fact["id"] == "cash")
    assert (cash["value"], cash["status"], cash["reason"]) == (None, "missing_fx", "missing_fx")
    assert "Chưa có số liệu Tiền mặt tại ngày chốt: thiếu tỷ giá." in pack.data_gaps


def test_usd_v1_portfolio_keeps_its_cash_field(usd_portfolio: str, world: Session) -> None:
    entries = _entries(_document(world, usd_portfolio))

    assert list(entries) == ["valuation.cash.end"]
    facts = {fact["id"]: fact for fact in _pack(world, usd_portfolio).facts}
    assert facts["cash"]["value"] == "5000.00"
