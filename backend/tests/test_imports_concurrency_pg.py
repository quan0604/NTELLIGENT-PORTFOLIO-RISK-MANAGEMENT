"""V2B2 · E3 trên PostgreSQL: hai phiên commit đồng thời và thử lại. Dữ liệu mô phỏng.

Kiểm: số giao dịch, sequence liên tục không trùng và số dư cuối giữ đúng sau khi hai lần ghi chạy song song.
Lần ghi thua cuộc được thử lại một lần; nhập lại cùng lô phải nhận 409 `already_committed` và không đổi sổ.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.imports import seed_import_templates
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login
from tests.test_imports_pg import FIXTURE_CSV

pytestmark = pytest.mark.postgres

EMAIL = "import.concurrent@example.com"
HEADER = "external_id,trade_date,type,symbol,exchange,quantity,price,amount,fee,tax,currency,note"
FX4_FINAL_CASH = "500068580"
DEPOSIT_EXTRA = f"{HEADER}\nD9,2026-11-02,deposit,,,,,1000000,,,VND,thêm\n".encode("utf-8")


@pytest.fixture
def setup(new_client: Callable[..., TestClient], db_session: Session) -> dict[str, Any]:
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
    template_id = int(db_session.execute(text("SELECT id FROM import_templates WHERE code = 'IPRM_STANDARD'")).scalar_one())
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    created = client.post("/api/v1/portfolios", json={"name": "Song song", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return {"client": client, "token": token, "pid": str(created.json()["id"]), "template_id": template_id, "db": db_session}


def _upload(ctx: dict[str, Any], content: bytes, name: str) -> str:
    response = ctx["client"].post(
        f"/api/v1/portfolios/{ctx['pid']}/imports",
        files={"file": (name, content, "text/csv")},
        data={"template_id": str(ctx["template_id"])},
        headers=csrf_headers(ctx["token"]),
    )
    assert response.status_code == 202, response.text
    return str(response.json()["id"])


def _commit(ctx: dict[str, Any], batch_id: str) -> Any:
    return ctx["client"].post(
        f"/api/v1/portfolios/{ctx['pid']}/imports/{batch_id}/commit",
        json={"mode": "valid_only"},
        headers=csrf_headers(ctx["token"]),
    )


def _race(ctx: dict[str, Any], batch_ids: list[str]) -> list[Any]:
    """Mỗi batch commit trên một luồng riêng, xuất phát cùng lúc. Lần thua (409) được thử lại một lần."""
    barrier = threading.Barrier(len(batch_ids))
    results: list[Any] = [None] * len(batch_ids)
    errors: list[BaseException] = []

    def worker(index: int, batch_id: str) -> None:
        try:
            barrier.wait()
            first = _commit(ctx, batch_id)
            if first.status_code == 409:
                retry = _commit(ctx, batch_id)
                assert retry.status_code == 409, retry.text
                assert retry.json()["error"]["code"] == "already_committed"
            results[index] = first
        except BaseException as exc:  # ghi lỗi để luồng chính báo cáo
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i, bid)) for i, bid in enumerate(batch_ids)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert not errors, errors
    assert all(thread.is_alive() is False for thread in threads)
    return results


def _sequences(db: Session, pid: str) -> list[int]:
    return list(
        db.execute(text("SELECT sequence FROM transactions WHERE portfolio_id = :p ORDER BY sequence"), {"p": pid}).scalars()
    )


def test_two_batches_with_the_same_rows_create_each_row_once(setup: dict[str, Any]) -> None:
    db: Session = setup["db"]
    first = _upload(setup, FIXTURE_CSV.read_bytes(), "a.csv")
    second = _upload(setup, FIXTURE_CSV.read_bytes(), "b.csv")
    results = _race(setup, [first, second])
    assert all(item.status_code == 200 for item in results), [item.text for item in results]
    bodies = [item.json() for item in results]
    assert sorted(body["created"] for body in bodies) == [0, 25]
    assert sorted(body["existing"] for body in bodies) == [0, 25]
    assert _sequences(db, setup["pid"]) == list(range(1, 26))
    assert FX4_FINAL_CASH in {body["final_cash"] for body in bodies}


def test_two_different_batches_keep_sequence_and_cash_exact(setup: dict[str, Any]) -> None:
    db: Session = setup["db"]
    fx4 = _upload(setup, FIXTURE_CSV.read_bytes(), "fx4.csv")
    extra = _upload(setup, DEPOSIT_EXTRA, "extra.csv")
    results = _race(setup, [fx4, extra])
    assert all(item.status_code == 200 for item in results), [item.text for item in results]
    created = sum(item.json()["created"] for item in results)
    assert created == 26
    assert _sequences(db, setup["pid"]) == list(range(1, 27))
    assert "501068580" in {item.json()["final_cash"] for item in results}
    total_rows = db.execute(text("SELECT count(*) FROM transactions WHERE portfolio_id = :p"), {"p": setup["pid"]}).scalar_one()
    assert total_rows == 26


def test_same_batch_committed_twice_concurrently_applies_once(setup: dict[str, Any]) -> None:
    db: Session = setup["db"]
    batch = _upload(setup, FIXTURE_CSV.read_bytes(), "once.csv")
    results = _race(setup, [batch, batch])
    codes = sorted(item.status_code for item in results)
    assert codes == [200, 409]
    assert _sequences(db, setup["pid"]) == list(range(1, 26))
