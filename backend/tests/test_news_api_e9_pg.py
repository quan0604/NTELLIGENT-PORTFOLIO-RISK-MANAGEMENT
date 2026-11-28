"""V2B4-IMP-2 · E9 trên PostgreSQL: GET /assistant/news trả câu tóm tắt ĐÃ QUA G1/G2 (không trả đoạn trích gốc).

Quy tắc: summary_status = ok -> summary là summary_text; chưa xử lý -> summary rỗng; rejected -> không trả tin. Kiểm
cả chuỗi worker summarize-news (stub) -> DB -> HTTP, để thấy câu tóm tắt đi qua đúng đường.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import date, datetime, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import NewsItem
from app.worker import run_b4_job
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

PROFILE = "/api/v1/profile"
AS_OF = "2026-11-11"
PUBLISHED = datetime(2026, 11, 10, 9, 0, tzinfo=timezone.utc)
EXCERPT = "Đoạn trích gốc chưa qua kiểm."


@pytest.fixture
def owner(new_client: Callable[..., TestClient], db_session: Session) -> tuple[TestClient, str, str]:
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
            " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1, 'Công nghệ')"
        )
    )
    xyz = str(db_session.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    db_session.commit()
    client = new_client()
    token = register_and_login(client, "e9n.owner@example.com", PASSWORD_A)
    assert client.patch(PROFILE, json={"assistant_enabled": True}, headers=csrf_headers(token)).status_code == 200
    created = client.post("/api/v1/portfolios", json={"name": "E9 tin", "base_currency": "USD"},
                          headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    for body in (
        {"type": "deposit", "trade_date": "2026-11-02", "currency": "USD", "amount": "10000"},
        {"type": "buy", "trade_date": "2026-11-02", "asset_id": xyz, "quantity": "50", "price": "100"},
    ):
        response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
        assert response.status_code == 201, response.text
    return client, token, pid


def _insert(db: Session, key: str, title: str) -> int:
    row = NewsItem(
        source="fixture",
        source_url=f"https://news.example.test/{key}",
        published_at=PUBLISHED,
        title=title,
        body_excerpt=EXCERPT,
        symbols=["XYZ"],
        language="vi",
        is_simulated=True,
        content_sha256=hashlib.sha256(f"{key}|{title}".encode("utf-8")).hexdigest(),
    )
    db.add(row)
    db.flush()
    return int(row.id)


def _news(client: TestClient, pid: str) -> list[dict[str, Any]]:
    response = client.get(f"/api/v1/portfolios/{pid}/assistant/news", params={"as_of": AS_OF})
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_news_summary_is_only_the_verified_summary(owner: tuple[TestClient, str, str], db_session: Session) -> None:
    client, _, pid = owner
    ok_id = _insert(db_session, "ok", "XYZ tăng mạnh.")
    _insert(db_session, "pending", "XYZ chờ xử lý.")
    rejected_id = _insert(db_session, "rejected", "XYZ bị loại.")
    db_session.execute(text("UPDATE news_items SET summary_status='ok', summary_text='XYZ tăng mạnh.' WHERE id=:i"),
                       {"i": ok_id})
    db_session.execute(text("UPDATE news_items SET summary_status='rejected', summary_text=NULL WHERE id=:i"),
                       {"i": rejected_id})
    db_session.commit()

    items = {item["title"]: item for item in _news(client, pid)}
    assert "XYZ bị loại." not in items, "tin rejected không được trả"
    assert items["XYZ tăng mạnh."]["summary"] == "XYZ tăng mạnh."  # câu đã qua G1/G2
    assert items["XYZ chờ xử lý."]["summary"] == ""  # chưa xử lý: không dùng đoạn trích
    assert all(item["summary"] != EXCERPT for item in items.values())
    assert set(items["XYZ tăng mạnh."]) >= {"title", "summary", "symbols", "source", "source_url", "published_at",
                                             "is_simulated"}


def test_worker_summary_reaches_api_and_rejected_never_does(
    owner: tuple[TestClient, str, str], db_session: Session, settings_factory: Callable[..., Any]
) -> None:
    client, _, pid = owner
    _insert(db_session, "a", "XYZ tăng 5% sau báo cáo quý. Doanh thu quý đạt 120 triệu.")
    _insert(db_session, "b", "Nên mua XYZ ngay hôm nay. Giá mục tiêu 150.")
    db_session.commit()

    job = run_b4_job(db_session, job="summarize-news", as_of=date.fromisoformat(AS_OF), now=START,
                     settings=settings_factory(ai_provider="stub"))
    assert job["status"] == "success" and job["detail"]["ok"] == 1 and job["detail"]["rejected"] == 1

    items = _news(client, pid)
    titles = [item["title"] for item in items]
    assert "Nên mua XYZ ngay hôm nay" not in " ".join(titles) and len(items) == 1
    assert items[0]["summary"] == "XYZ tăng 5% sau báo cáo quý"  # đúng câu worker đã lưu và qua G1/G2
    assert items[0]["summary"] != EXCERPT
