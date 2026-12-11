"""V2B1-IMP-4 D3 trên PostgreSQL: revision 0006_1 đưa constraint mã sàn về định nghĩa hiện hành.

Hai đường, mỗi đường trên schema cách ly:
- Đường A: 0005 có mã 'NYSE Arca' → head (0006 đã sửa, 0006_1 không đổi gì).
- Đường B: DB đã chạy 0006 cũ (ck_exchanges_mic_upper = mic = upper(mic)), dữ liệu v1 thường → head.

Cả hai cho cùng định nghĩa constraint, giữ ID tài sản, liên kết giao dịch, giá và assets.exchange. Sàn thường có mã chữ
thường vẫn bị từ chối. Downgrade về 0006 không xóa dòng placeholder.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.test_migration_0006_v1_data_pg import (  # noqa: F401 - schema_engine là fixture của file gốc
    _downgrade,
    _migrate,
    _seed_nyse_arca_v1,
    _seed_v1,
    schema_engine,
)

pytestmark = pytest.mark.postgres

HEAD = "0013_alert_indicator_kinds"  # head hiện hành sau v3 Task 13 (0013)
CURRENT = "is_legacy_placeholder"


def _constraint_def(engine: Any) -> str:
    with engine.connect() as conn:
        return str(
            conn.execute(
                text(
                    "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                    " WHERE conrelid = 'exchanges'::regclass AND conname = 'ck_exchanges_mic_upper'"
                )
            ).scalar_one()
        )


def _revision(engine: Any) -> str:
    with engine.connect() as conn:
        return str(conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one())


def _snapshot(engine: Any, *, exchanges: bool = True) -> dict[str, list[tuple[Any, ...]]]:
    """Dữ liệu cần giữ nguyên qua nâng cấp: ID và mã tài sản, liên kết giao dịch, giá, sàn (khi bảng đã có)."""
    with engine.connect() as conn:
        snap: dict[str, list[tuple[Any, ...]]] = {
            "assets": [tuple(row) for row in conn.execute(text("SELECT id, symbol, exchange FROM assets ORDER BY id"))],
            "tx": [tuple(row) for row in conn.execute(text("SELECT id, asset_id FROM transactions ORDER BY id"))],
            "prices": [
                tuple(row)
                for row in conn.execute(text("SELECT asset_id, session_date, close FROM price_history ORDER BY asset_id, session_date"))
            ],
        }
        if exchanges:
            snap["exchanges"] = [
                tuple(row) for row in conn.execute(text("SELECT mic, is_legacy_placeholder FROM exchanges ORDER BY mic"))
            ]
        return snap


def _make_old_0006_db(engine: Any) -> None:
    """DB đã chạy 0006 cũ: cùng bảng và dữ liệu như 0006 hiện hành, chỉ constraint còn định nghĩa cũ."""
    _migrate(engine, "0005_login_attempts")
    _seed_v1(engine)
    _migrate(engine, "0006_exchanges_currency")
    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(text("ALTER TABLE exchanges DROP CONSTRAINT ck_exchanges_mic_upper"))
        conn.execute(text("ALTER TABLE exchanges ADD CONSTRAINT ck_exchanges_mic_upper CHECK (mic = upper(mic))"))


def _insert_exchange(engine: Any, mic: str, placeholder: bool) -> None:
    with engine.begin() as conn:  # type: ignore[attr-defined]
        conn.execute(
            text(
                "INSERT INTO exchanges (mic, name, country, timezone, currency, calendar_id, close_time,"
                " default_lot_size, is_legacy_placeholder, is_simulated)"
                " VALUES (:mic, 'Thử', 'US', 'America/New_York', 'USD', 'XNYS', '16:00', 1, :ph, false)"
            ),
            {"mic": mic, "ph": placeholder},
        )


def test_path_a_nyse_arca_0005_reaches_head_with_current_constraint(schema_engine: Any) -> None:
    _migrate(schema_engine, "0005_login_attempts")
    _seed_nyse_arca_v1(schema_engine)
    before = _snapshot(schema_engine, exchanges=False)
    _migrate(schema_engine, "head")
    assert _revision(schema_engine) == HEAD
    assert CURRENT in _constraint_def(schema_engine)
    after = _snapshot(schema_engine)
    assert after["assets"] == before["assets"]
    assert [row[2] for row in after["assets"]] == ["NYSE Arca"]
    assert after["tx"] == before["tx"]
    assert after["prices"] == before["prices"]
    assert ("NYSE Arca", True) in after["exchanges"]


def test_path_b_old_0006_db_reaches_head_and_keeps_data(schema_engine: Any) -> None:
    _make_old_0006_db(schema_engine)
    assert "is_legacy_placeholder" not in _constraint_def(schema_engine)
    before = _snapshot(schema_engine)
    _migrate(schema_engine, "head")
    assert _revision(schema_engine) == HEAD
    assert CURRENT in _constraint_def(schema_engine)
    assert _snapshot(schema_engine) == before


def test_path_b_head_has_same_constraint_as_fresh_0006_path(schema_engine: Any) -> None:
    """Định nghĩa sau hai đường giống hệt đường nâng cấp mới (không có revision thừa)."""
    _make_old_0006_db(schema_engine)
    _migrate(schema_engine, "head")
    upgraded = _constraint_def(schema_engine)
    _downgrade(schema_engine, "0006_exchanges_currency")
    assert CURRENT in _constraint_def(schema_engine)
    _migrate(schema_engine, "head")
    assert _constraint_def(schema_engine) == upgraded


@pytest.mark.parametrize("mic", ["xnys", "nyse arca"])
def test_regular_exchange_lowercase_mic_is_still_rejected_after_upgrade(schema_engine: Any, mic: str) -> None:
    _make_old_0006_db(schema_engine)
    _migrate(schema_engine, "head")
    with pytest.raises(IntegrityError, match="ck_exchanges_mic_upper"):
        _insert_exchange(schema_engine, mic, placeholder=False)


def test_placeholder_with_v1_display_name_is_accepted_after_upgrade(schema_engine: Any) -> None:
    _make_old_0006_db(schema_engine)
    _migrate(schema_engine, "head")
    _insert_exchange(schema_engine, "NYSE Arca", placeholder=True)  # không raise


def test_downgrade_to_0006_keeps_placeholder_rows(schema_engine: Any) -> None:
    _migrate(schema_engine, "0005_login_attempts")
    _seed_nyse_arca_v1(schema_engine)
    _migrate(schema_engine, "head")
    before = _snapshot(schema_engine)
    _downgrade(schema_engine, "0006_exchanges_currency")
    assert _revision(schema_engine) == "0006_exchanges_currency"
    assert CURRENT in _constraint_def(schema_engine)
    assert _snapshot(schema_engine) == before
