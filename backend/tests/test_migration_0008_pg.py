"""V2B3 · T32 trên PostgreSQL: migration 0008_alerts_notifications_paper.

- Nâng cấp từ 0007 có dữ liệu v1 và dữ liệu V2B2 (danh sách theo dõi): dòng cũ giữ nguyên, bảng mới trống.
- upgrade → downgrade → upgrade trên cùng dữ liệu: số dòng và revision khớp.
- Downgrade dừng khi bảng mới còn dòng, không xóa dữ liệu người dùng.
- Ràng buộc: loại quy tắc, kênh, mã tham gia, dedupe_key duy nhất và khóa ngoại nhóm của danh mục.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.test_migration_0006_v1_data_pg import (  # noqa: F401 - schema_engine là fixture của file gốc
    _downgrade,
    _migrate,
    _seed_v1,
    schema_engine,
)

pytestmark = pytest.mark.postgres

PREVIOUS = "0007_imports_watch_benchmarks"
HEAD = "0008_alerts_notifications_paper"
NEW_TABLES = (
    "alert_rules",
    "alert_events",
    "notifications",
    "paper_groups",
    "paper_group_members",
    "paper_orders",
    "job_runs",
)
OLD_TABLES = ("portfolios", "assets", "transactions", "price_history", "watchlists", "watchlist_items", "import_templates")


def _revision(engine: Any) -> str:
    with engine.connect() as conn:
        return str(conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one())


def _counts(engine: Any, tables: tuple[str, ...]) -> dict[str, int]:
    with engine.connect() as conn:
        return {t: int(conn.execute(text(f"SELECT count(*) FROM {t}")).scalar_one()) for t in tables}


def _seed_v2b2(engine: Any, user_id: uuid.UUID, asset_id: int) -> None:
    """Dữ liệu V2B2 tối thiểu: một danh sách theo dõi có một mã. Không có dòng trong bảng cảnh báo hoặc giao dịch giấy."""
    with engine.begin() as conn:
        watchlist_id = conn.execute(
            text("INSERT INTO watchlists (user_id, name) VALUES (:u, 'Theo dõi') RETURNING id"),
            {"u": user_id},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO watchlist_items (watchlist_id, asset_id) VALUES (:w, :a)"),
            {"w": watchlist_id, "a": asset_id},
        )


def _insert_rule(engine: Any, user_id: uuid.UUID, **overrides: Any) -> None:
    values: dict[str, Any] = {"user_id": user_id, "kind": "sync_failed", "threshold": "0", "channels": ["in_app"]}
    values.update(overrides)
    columns = ", ".join(values)
    placeholders = ", ".join(f":{key}" for key in values)
    with engine.begin() as conn:
        conn.execute(text(f"INSERT INTO alert_rules ({columns}) VALUES ({placeholders})"), values)


def _sample(engine: Any) -> dict[str, Any]:
    with engine.connect() as conn:
        return {
            "watchlists": [tuple(r) for r in conn.execute(text("SELECT id, user_id, name FROM watchlists ORDER BY id"))],
            "watchlist_items": [
                tuple(r) for r in conn.execute(text("SELECT watchlist_id, asset_id FROM watchlist_items ORDER BY 1, 2"))
            ],
            "assets": [tuple(r) for r in conn.execute(text("SELECT id, symbol, exchange FROM assets ORDER BY id"))],
            "tx": [tuple(r) for r in conn.execute(text("SELECT id, asset_id FROM transactions ORDER BY id"))],
        }


def test_upgrade_downgrade_upgrade_keeps_v2b2_rows_and_empty_new_tables(schema_engine: Any) -> None:
    _migrate(schema_engine, PREVIOUS)
    seed = _seed_v1(schema_engine)
    _seed_v2b2(schema_engine, seed["user_id"], seed["asset_ids"]["AAPL"])
    before_sample = _sample(schema_engine)
    before_counts = _counts(schema_engine, OLD_TABLES)

    _migrate(schema_engine, "head")
    assert _revision(schema_engine) == HEAD
    assert _sample(schema_engine) == before_sample
    assert _counts(schema_engine, OLD_TABLES) == before_counts
    assert _counts(schema_engine, NEW_TABLES) == {t: 0 for t in NEW_TABLES}

    _downgrade(schema_engine, PREVIOUS)
    assert _revision(schema_engine) == PREVIOUS
    assert _sample(schema_engine) == before_sample
    assert _counts(schema_engine, OLD_TABLES) == before_counts

    _migrate(schema_engine, "head")
    assert _revision(schema_engine) == HEAD
    assert _sample(schema_engine) == before_sample
    assert _counts(schema_engine, OLD_TABLES) == before_counts
    assert _counts(schema_engine, NEW_TABLES) == {t: 0 for t in NEW_TABLES}


def test_paper_group_foreign_key_on_portfolios_is_added_and_enforced(schema_engine: Any) -> None:
    _migrate(schema_engine, "head")
    seed = _seed_v1(schema_engine)
    with schema_engine.connect() as conn:
        fk = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.table_constraints"
                " WHERE table_schema = current_schema() AND table_name = 'portfolios'"
                " AND constraint_name = 'fk_portfolios_paper_group_id'"
                " AND constraint_type = 'FOREIGN KEY'"
            )
        ).scalar_one()
    assert fk == 1
    with pytest.raises(IntegrityError):
        with schema_engine.begin() as conn:
            conn.execute(
                text("UPDATE portfolios SET paper_group_id = :g WHERE id = :p"),
                {"g": uuid.uuid4(), "p": seed["portfolio_id"]},
            )


def test_downgrade_refuses_while_alert_rules_exist_and_keeps_them(schema_engine: Any) -> None:
    _migrate(schema_engine, "head")
    seed = _seed_v1(schema_engine)
    _insert_rule(schema_engine, seed["user_id"])

    with pytest.raises(Exception, match="alert_rules"):
        _downgrade(schema_engine, PREVIOUS)
    assert _revision(schema_engine) == HEAD
    assert _counts(schema_engine, ("alert_rules",)) == {"alert_rules": 1}


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "price_drop"},
        {"channels": ["telegram"]},
        {"channels": []},
        {"threshold": "-1"},
        {"window_days": 0},
    ],
)
def test_alert_rule_constraints_reject_invalid_values(schema_engine: Any, overrides: dict[str, Any]) -> None:
    _migrate(schema_engine, "head")
    seed = _seed_v1(schema_engine)
    with pytest.raises(IntegrityError):
        _insert_rule(schema_engine, seed["user_id"], **overrides)


def test_alert_event_dedupe_key_is_unique(schema_engine: Any) -> None:
    _migrate(schema_engine, "head")
    seed = _seed_v1(schema_engine)
    _insert_rule(schema_engine, seed["user_id"])
    with schema_engine.begin() as conn:
        rule_id = conn.execute(text("SELECT id FROM alert_rules LIMIT 1")).scalar_one()
        conn.execute(
            text(
                "INSERT INTO alert_events (rule_id, session_date, status, dedupe_key)"
                " VALUES (:r, '2026-11-03', 'fired', 'rule:2026-11-03')"
            ),
            {"r": rule_id},
        )
    with pytest.raises(IntegrityError):
        with schema_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO alert_events (rule_id, session_date, status, dedupe_key)"
                    " VALUES (:r, '2026-11-03', 'sent', 'rule:2026-11-03')"
                ),
                {"r": rule_id},
            )


@pytest.mark.parametrize("join_code", ["abc12345", "ABC1234", "ABC-1234"])
def test_paper_group_join_code_must_be_eight_uppercase_alphanumerics(schema_engine: Any, join_code: str) -> None:
    _migrate(schema_engine, "head")
    seed = _seed_v1(schema_engine)
    with pytest.raises(IntegrityError):
        with schema_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO paper_groups (name, owner_user_id, join_code, start_cash, currency, start_date, end_date)"
                    " VALUES ('Lớp', :u, :c, 100, 'VND', '2026-10-01', '2026-12-31')"
                ),
                {"u": seed["user_id"], "c": join_code},
            )
