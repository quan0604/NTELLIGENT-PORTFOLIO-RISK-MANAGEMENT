"""Hai phiếu TV1 từ C1 (PR #87). Dữ liệu mô phỏng.

Phiếu 1: `data_gaps` của tóm tắt AI không lặp nội dung và không lộ mã fact nội bộ.
Phiếu 2: `rows_ok` là số dòng hợp lệ theo lần kiểm gần nhất, kể cả khi lô `failed` (không ghi dòng nào).
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.helpers import csrf_headers
from tests.test_assistant_pg import _summary, enabled_owner, owner, portfolio, world  # noqa: F401
from tests.test_imports_b2_pg import HEADER, _commit, _upload, _vnd_portfolio, client_a, market  # noqa: F401
from tests.test_imports_pg import FIXTURE_CSV

pytestmark = pytest.mark.postgres


def test_summary_data_gaps_are_unique_and_have_no_internal_ids(enabled_owner: Any, portfolio: str) -> None:
    client, token = enabled_owner

    # 12/11 không có giá: tỷ trọng từng mã và nhiều số liệu khác không xác định.
    response = _summary(client, token, portfolio, {"as_of": "2026-11-12", "period": "ALL"})

    assert response.status_code == 200, response.text
    texts = [gap["text"] for gap in response.json()["output"]["data_gaps"]]
    assert texts, response.text
    assert len(texts) == len(set(texts)), texts
    assert not [item for item in texts if "alloc_" in item or "_weight" in item], texts
    # Tên mã không được đi vào data_gaps (payload gửi nhà cung cấp thật chứa danh sách này).
    assert not [item for item in texts if "XYZ" in item or "ABC" in item], texts


def test_failed_all_or_nothing_keeps_the_valid_row_count_and_writes_nothing(
    client_a: Any, market: dict[str, int], db_session: Session
) -> None:
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    batch = _upload(client, token, pid, market["IPRM_STANDARD"], FIXTURE_CSV.read_bytes(), "fx4.csv", "text/csv").json()

    result = _commit(client, token, pid, batch["id"], "all_or_nothing")

    assert result.status_code == 200, result.text
    assert (result.json()["status"], result.json()["created"]) == ("failed", 0)
    listed = client.get(f"/api/v1/portfolios/{pid}/imports").json()["items"][0]
    assert (listed["status"], listed["rows_total"], listed["rows_ok"], listed["rows_error"]) == ("failed", 30, 25, 5)
    count = db_session.execute(text("SELECT count(*) FROM transactions WHERE portfolio_id = :p"), {"p": pid}).scalar_one()
    assert count == 0


def test_failed_commit_after_ledger_changed_recounts_valid_rows(client_a: Any, market: dict[str, int]) -> None:
    """Sổ đổi giữa xem trước và ghi làm thêm dòng lỗi: rows_ok phải đếm lại, không vi phạm rows_ok + rows_error <= total."""
    client, token = client_a
    pid = _vnd_portfolio(client_a)
    url = f"/api/v1/portfolios/{pid}/transactions"
    deposit = {"type": "deposit", "trade_date": "2026-11-02", "currency": "VND", "amount": "2000000"}
    assert client.post(url, json=deposit, headers=csrf_headers(token)).status_code == 201
    content = f"{HEADER}\nW1,2026-11-02,withdrawal,,,,,1000,,,VND,rút\n".encode("utf-8")
    batch = _upload(client, token, pid, market["IPRM_STANDARD"], content, "w.csv", "text/csv").json()
    assert (batch["rows_ok"], batch["rows_error"]) == (1, 0), batch["errors"]
    withdraw = {"type": "withdrawal", "trade_date": "2026-11-02", "currency": "VND", "amount": "2000000"}
    assert client.post(url, json=withdraw, headers=csrf_headers(token)).status_code == 201

    result = _commit(client, token, pid, batch["id"], "all_or_nothing")

    assert result.status_code == 200, result.text
    assert (result.json()["status"], result.json()["created"]) == ("failed", 0)
    listed = client.get(f"/api/v1/portfolios/{pid}/imports").json()["items"][0]
    assert (listed["rows_total"], listed["rows_ok"], listed["rows_error"]) == (1, 0, 1)
