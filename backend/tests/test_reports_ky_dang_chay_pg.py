"""Báo cáo kỳ đang diễn ra (fix trên V2B4 · E6) trên PostgreSQL.

Kỳ có period_start <= hôm nay (New York) < period_end được nhận (202) và hoàn tất. Số liệu tính đến
min(period_end, hôm nay New York), và tệp ghi rõ "số liệu tính đến ngày YYYY-MM-DD". Kỳ bắt đầu sau hôm nay
New York bị 422 validation_error với field period_start, code in_future ngay lúc POST, không tạo job.
Kỳ đã kết thúc giữ nguyên đầu ra (xem test_reports_pg.py và test_tv2_report_period_pg.py).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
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
from tests.conftest import PASSWORD_A, FakeClock
from tests.helpers import csrf_headers, register_and_login
from tests.test_reports_pg import report_dir, world  # noqa: F401

pytestmark = pytest.mark.postgres

PORTFOLIOS = "/api/v1/portfolios"
# 10:00 giờ New York ngày 10/12/2026 (EST, UTC-5).
NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)
TODAY = "2026-12-10"
NOTE = f"số liệu tính đến ngày {TODAY}"
D1 = "2026-11-02"
DEC_START, DEC_END = "2026-12-01", "2026-12-31"
DEC_SESSIONS = ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10")
EMAIL = "fixrep.ky.dang.chay@example.com"


@pytest.fixture
def dec_world(world: Session) -> Session:
    """Giá XYZ và tỷ giá USD/VND cho các phiên đầu tháng 12 đến 10/12/2026."""
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    for day in DEC_SESSIONS:
        world.add(
            PriceHistory(
                asset_id=xyz,
                session_date=date.fromisoformat(day),
                close=Decimal("120"),
                source="fixture",
                is_simulated=True,
            )
        )
        world.add(FxRate(base="USD", quote="VND", rate_date=date.fromisoformat(day), rate=Decimal("25900")))
    world.commit()
    return world


def _owner_at(
    new_client: Callable[..., TestClient], clock: FakeClock, report_dir: Any, now: datetime, email: str
) -> tuple[TestClient, str]:
    """Đặt đồng hồ trước khi đăng nhập, để phiên không hết hạn theo thời gian của test."""
    clock.now = now
    client = new_client(report_dir=str(report_dir))
    return client, register_and_login(client, email, PASSWORD_A)


def _post_txn(client: TestClient, pid: str, token: str, body: dict[str, Any]) -> None:
    response = client.post(f"{PORTFOLIOS}/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _buy_xyz(client: TestClient, pid: str, token: str, world: Session) -> None:
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    _post_txn(client, pid, token, {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"})


@pytest.fixture
def dec_owner(
    new_client: Callable[..., TestClient], dec_world: Session, report_dir: Any, clock: FakeClock
) -> tuple[TestClient, str]:
    return _owner_at(new_client, clock, report_dir, NOW, EMAIL)


@pytest.fixture
def dec_vnd(dec_owner: tuple[TestClient, str], dec_world: Session) -> str:
    """Danh mục VND (đường v2, đa tiền tệ) có tiền và một vị thế XYZ từ tháng 11."""
    client, token = dec_owner
    created = client.post(PORTFOLIOS, json={"name": "Đang chạy VND", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    _post_txn(client, pid, token, {"type": "deposit", "trade_date": D1, "currency": "VND", "amount": "254000000"})
    _post_txn(
        client,
        pid,
        token,
        {"type": "fx_exchange", "trade_date": D1, "fx_from": "VND", "fx_to": "USD", "amount": "254000000", "fx_rate": "25400"},
    )
    _buy_xyz(client, pid, token, dec_world)
    return pid


@pytest.fixture
def dec_usd(dec_owner: tuple[TestClient, str], dec_world: Session) -> str:
    """Danh mục USD (đường v1) có tiền gửi và một vị thế XYZ từ tháng 11."""
    client, token = dec_owner
    created = client.post(PORTFOLIOS, json={"name": "Đang chạy USD", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    _post_txn(client, pid, token, {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"})
    _buy_xyz(client, pid, token, dec_world)
    return pid


def _create(client: TestClient, token: str, pid: str, fmt: str, start: str, end: str, kind: str = "month") -> Any:
    body = {"period_kind": kind, "period_start": start, "period_end": end, "format": fmt}
    return client.post(f"{PORTFOLIOS}/{pid}/reports", json=body, headers=csrf_headers(token))


def _drain(world: Session, report_dir: Any, now: datetime = NOW) -> dict[str, Any]:
    return report_service.process_queued(world.get_bind(), report_dir=str(report_dir), now=now, iprm_version=API_VERSION)


def _doc(world: Session, pid: str, period_end: date, now: datetime = NOW) -> Any:
    world.expire_all()
    return report_service.build_document(
        world,
        portfolio=world.get(Portfolio, uuid.UUID(pid)),
        period_kind="month",
        period_start=date(2026, 12, 1),
        period_end=period_end,
        fmt="pdf",
        now=now,
        iprm_version=API_VERSION,
    )


def _value(doc: Any, field: str) -> str:
    return str(next(entry.value for entry in doc.ledger if entry.field == field))


def _pdf_text(data: bytes) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)


def _xlsx_summary_text(data: bytes) -> str:
    sheet = load_workbook(BytesIO(data)).worksheets[0]
    return "\n".join(str(cell.value) for row in sheet.iter_rows() for cell in row if cell.value is not None)


@pytest.mark.parametrize("portfolio", ["dec_vnd", "dec_usd"])
@pytest.mark.parametrize("fmt", ["pdf", "xlsx"])
def test_in_progress_month_is_accepted_and_completes(
    request: pytest.FixtureRequest,
    portfolio: str,
    fmt: str,
    dec_owner: tuple[TestClient, str],
    dec_world: Session,
    report_dir: Any,
) -> None:
    pid = request.getfixturevalue(portfolio)
    client, token = dec_owner
    response = _create(client, token, pid, fmt, DEC_START, DEC_END)
    assert response.status_code == 202, response.text

    summary = _drain(dec_world, report_dir)
    assert summary["done"] == 1 and summary["failed"] == 0, summary

    job = client.get(f"{PORTFOLIOS}/{pid}/reports/{response.json()['id']}").json()
    assert job["status"] == "done", job
    assert job["error_code"] is None
    file = client.get(f"{PORTFOLIOS}/{pid}/reports/{job['id']}/file")
    assert file.status_code == 200, file.text
    if fmt == "pdf":
        assert NOTE in _pdf_text(file.content)
    else:
        assert NOTE in _xlsx_summary_text(file.content)


@pytest.mark.parametrize("portfolio", ["dec_vnd", "dec_usd"])
def test_in_progress_figures_are_as_of_today_not_period_end(
    portfolio: str, request: pytest.FixtureRequest, dec_owner: tuple[TestClient, str], dec_world: Session
) -> None:
    pid = request.getfixturevalue(portfolio)
    client, _ = dec_owner
    doc = _doc(dec_world, pid, date(2026, 12, 31))

    api_today = client.get(f"{PORTFOLIOS}/{pid}/valuation", params={"as_of": TODAY}).json()
    assert _value(doc, "valuation.nav.end") == api_today["nav"]
    assert ("Ngày chốt số liệu", TODAY) in doc.meta
    assert ("Đến ngày", DEC_END) in doc.meta
    assert ("Phạm vi số liệu", f"số liệu tính đến ngày {TODAY} (kỳ chưa kết thúc)") in doc.meta


def test_in_progress_report_with_ai_summary_completes(
    dec_owner: tuple[TestClient, str], dec_vnd: str, dec_world: Session, report_dir: Any
) -> None:
    client, token = dec_owner
    enabled = client.patch("/api/v1/profile", json={"assistant_enabled": True}, headers=csrf_headers(token))
    assert enabled.status_code == 200, enabled.text
    body = {"period_kind": "month", "period_start": DEC_START, "period_end": DEC_END, "format": "pdf", "include_ai_summary": True}
    response = client.post(f"{PORTFOLIOS}/{dec_vnd}/reports", json=body, headers=csrf_headers(token))
    assert response.status_code == 202, response.text

    summary = _drain(dec_world, report_dir)
    assert summary["done"] == 1 and summary["failed"] == 0, summary
    job = client.get(f"{PORTFOLIOS}/{dec_vnd}/reports/{response.json()['id']}").json()
    assert job["status"] == "done", job
    file = client.get(f"{PORTFOLIOS}/{dec_vnd}/reports/{job['id']}/file")
    text = _pdf_text(file.content)
    assert NOTE in text
    assert "Tóm tắt trợ lý AI" in text


def test_closed_or_ending_today_period_has_no_scope_note(dec_vnd: str, dec_world: Session) -> None:
    """Kỳ đã kết thúc (period_end trước hôm nay) hoặc kết thúc đúng hôm nay: không có dòng phạm vi, đầu ra như cũ."""
    doc = _doc(dec_world, dec_vnd, date(2026, 12, 10))
    assert not any(key == "Phạm vi số liệu" for key, _ in doc.meta)
    assert ("Ngày chốt số liệu", TODAY) in doc.meta


def test_period_starting_after_today_ny_is_422_in_future(dec_owner: tuple[TestClient, str], dec_vnd: str) -> None:
    client, token = dec_owner
    response = _create(client, token, dec_vnd, "pdf", "2027-01-01", "2027-01-31")
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert {"field": "period_start", "code": "in_future"} in [
        {"field": d["field"], "code": d["code"]} for d in error["details"]
    ]
    listed = client.get(f"{PORTFOLIOS}/{dec_vnd}/reports").json()
    assert listed["items"] == []


def test_ny_calendar_day_decides_the_boundary(
    new_client: Callable[..., TestClient], clock: FakeClock, report_dir: Any, dec_world: Session
) -> None:
    """02:00 UTC ngày 10/12 là 21:00 ngày 09/12 ở New York: ngày hôm nay là 09/12, không phải 10/12."""
    boundary = datetime(2026, 12, 10, 2, 0, tzinfo=UTC)
    client, token = _owner_at(new_client, clock, report_dir, boundary, "fixrep.ranh.gioi@example.com")
    created = client.post(PORTFOLIOS, json={"name": "Ranh giới", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])

    tomorrow = _create(client, token, pid, "pdf", "2026-12-10", "2026-12-31", kind="custom")
    assert tomorrow.status_code == 422, tomorrow.text
    assert tomorrow.json()["error"]["details"][0]["code"] == "in_future"

    current = _create(client, token, pid, "pdf", DEC_START, DEC_END)
    assert current.status_code == 202, current.text
    assert _drain(dec_world, report_dir, now=boundary)["done"] == 1
    job = client.get(f"{PORTFOLIOS}/{pid}/reports/{current.json()['id']}").json()
    assert job["status"] == "done", job
    file = client.get(f"{PORTFOLIOS}/{pid}/reports/{job['id']}/file")
    assert "số liệu tính đến ngày 2026-12-09" in _pdf_text(file.content)
