"""FX-0 / seed-assets trên PostgreSQL: catalog demo (asset_catalog.json) phải nạp được trên schema sau migration 0006.

Nguyên nhân đã tái lập: catalog v1 ghi sàn bằng tên hiển thị "NYSE Arca", còn khóa ngoại assets.exchange trỏ tới
exchanges.mic. Lỗi cũ là SQLSTATE 23503 fk_assets_exchange. Sửa: đường seed-assets đổi tên sàn sang MIC bằng cùng bảng
alias với đường catalog demo. "NASDAQ" không gây lỗi vì migration 0006 giữ NASDAQ làm placeholder.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.assets import load_seed_file, upsert_assets

pytestmark = pytest.mark.postgres

DEMO_CATALOG = Path(__file__).resolve().parents[1] / "app" / "market_data" / "data" / "asset_catalog.json"


def test_demo_catalog_loads_with_arca_mapped_to_mic(pg_schema: tuple[object, str], db_session: Session) -> None:
    items = load_seed_file(DEMO_CATALOG)
    raw_count = len(json.loads(DEMO_CATALOG.read_text(encoding="utf-8"))["assets"])
    assert len(items) == raw_count
    assert {item.exchange for item in items} == {"NASDAQ", "ARCX"}

    written = upsert_assets(db_session, items)
    db_session.commit()
    assert written == raw_count

    rows = db_session.execute(text("SELECT exchange, count(*) FROM assets GROUP BY exchange ORDER BY exchange")).all()
    by_exchange = {exchange: count for exchange, count in rows}
    assert by_exchange.get("ARCX") == 2
    assert by_exchange.get("NASDAQ") == 2
    assert "NYSE Arca" not in by_exchange


def test_seed_rerun_is_idempotent(pg_schema: tuple[object, str], db_session: Session) -> None:
    items = load_seed_file(DEMO_CATALOG)
    upsert_assets(db_session, items)
    db_session.commit()
    before = db_session.execute(text("SELECT count(*) FROM assets")).scalar_one()
    upsert_assets(db_session, items)
    db_session.commit()
    assert db_session.execute(text("SELECT count(*) FROM assets")).scalar_one() == before
