"""Migration hai chiều, khớp mô hình, ràng buộc DB và lệnh create-admin. Cần PostgreSQL (DATABASE_URL_TEST)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.db.base import Base
import app.db.models  # noqa: F401  (đăng ký bảng vào metadata)
from tests.conftest import (
    BACKEND_DIR,
    PG_URL,
    _alembic_config,
    create_test_schema,
    drop_test_schema,
    make_schema_engine,
)

pytestmark = pytest.mark.postgres

CORE_TABLES = {"users", "sessions", "risk_profiles", "portfolios", "audit_logs"}
ALL_TABLES = CORE_TABLES | {
    "assets", "transactions", "price_sync_runs", "price_history", "login_attempts",
    "exchanges", "trading_calendars", "fee_schedules", "fx_rates",
    "import_templates", "import_batches", "watchlists", "watchlist_items", "benchmarks",
    "alert_rules", "alert_events", "notifications", "paper_groups", "paper_group_members",
    "paper_orders", "job_runs",
    "report_jobs", "news_items", "ai_summaries", "ai_usage",
    "price_rule_sets", "price_tick_bands",
    "economic_events",
    "instruments", "instrument_flags", "candles",
    "live_quotes", "feed_status", "price_alerts",
    "chart_drawings", "user_scripts", "email_verification_tokens", "password_reset_tokens",
    "phone_challenges", "phone_rate_buckets",
    "ai_chat_sessions", "ai_chat_messages",
}


@pytest.fixture
def fresh_schema() -> Iterator[tuple[object, str]]:
    schema = create_test_schema()
    engine = make_schema_engine(schema)
    try:
        yield engine, schema
    finally:
        engine.dispose()
        drop_test_schema(schema)


def _tables(engine: object) -> set[str]:
    with engine.connect() as conn:  # type: ignore[attr-defined]
        names = set(inspect(conn).get_table_names())
    return names - {"alembic_version"}


def test_upgrade_downgrade_upgrade_runs_clean(fresh_schema: tuple[object, str]) -> None:
    engine, _ = fresh_schema
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.commit()
    assert _tables(engine) == ALL_TABLES

    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "base")
        conn.commit()
    assert _tables(engine) == set()

    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.commit()
    assert _tables(engine) == ALL_TABLES


def test_login_attempts_migration_single_head_and_downgrade(
    fresh_schema: tuple[object, str]
) -> None:
    engine, _ = fresh_schema
    cfg = _alembic_config()
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0004")
        conn.commit()
        assert "login_attempts" not in _tables(engine)
        command.upgrade(cfg, "head")
        conn.commit()
        columns = {col["name"] for col in inspect(conn).get_columns("login_attempts")}
        indexes = {idx["name"] for idx in inspect(conn).get_indexes("login_attempts")}
    assert columns == {"key_hash", "failed_count", "locked_until", "updated_at"}
    assert "ix_login_attempts_updated_at" in indexes
    assert ScriptDirectory.from_config(cfg).get_heads() == ["0027_v3_ai_chat_sessions"]
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        # 0006 nằm trên login_attempts: lùi về 0005 trước, rồi mới kiểm lùi 0005.
        command.downgrade(cfg, "0005")
        conn.commit()
        assert "exchanges" not in _tables(engine)
        assert "login_attempts" in _tables(engine)
        command.downgrade(cfg, "-1")
        conn.commit()
        assert "login_attempts" not in _tables(engine)
        command.upgrade(cfg, "head")
        conn.commit()
        assert "login_attempts" in _tables(engine)


def test_migration_matches_orm_models(fresh_schema: tuple[object, str]) -> None:
    engine, _ = fresh_schema
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.commit()
        context = MigrationContext.configure(conn, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)
    assert differences == [], differences


def test_sessions_table_has_no_csrf_column(fresh_schema: tuple[object, str]) -> None:
    engine, _ = fresh_schema
    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.commit()
        columns = {col["name"] for col in inspect(conn).get_columns("sessions")}
    assert "csrf_token_hash" not in columns
    assert "token_hash" in columns


def test_unique_lower_name_index_is_enforced_by_database(db_session: Session) -> None:
    user_id = uuid.uuid4()
    db_session.execute(
        text(
            "insert into users (id, email, password_hash, display_name, role, is_active, failed_login_count,"
            " created_at, updated_at) values (:id, 'x@example.com', 'h', 'x', 'user', true, 0, now(), now())"
        ),
        {"id": user_id},
    )
    db_session.execute(
        text(
            "insert into portfolios (id, user_id, name, base_currency, last_sequence, created_at, updated_at)"
            " values (:id, :u, 'Danh Mục', 'USD', 0, now(), now())"
        ),
        {"id": uuid.uuid4(), "u": user_id},
    )
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "insert into portfolios (id, user_id, name, base_currency, last_sequence, created_at, updated_at)"
                " values (:id, :u, 'danh mục', 'USD', 0, now(), now())"
            ),
            {"id": uuid.uuid4(), "u": user_id},
        )
        db_session.commit()
    db_session.rollback()


def test_unique_lower_email_index_is_enforced_by_database(db_session: Session) -> None:
    db_session.execute(
        text(
            "insert into users (id, email, password_hash, display_name, role, is_active, failed_login_count,"
            " created_at, updated_at) values (:id, 'a@x.com', 'h', 'a', 'user', true, 0, now(), now())"
        ),
        {"id": uuid.uuid4()},
    )
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "insert into users (id, email, password_hash, display_name, role, is_active, failed_login_count,"
                " created_at, updated_at) values (:id, 'A@x.com', 'h', 'a', 'user', true, 0, now(), now())"
            ),
            {"id": uuid.uuid4()},
        )
        db_session.commit()
    db_session.rollback()


def test_create_admin_uses_env_password_and_sets_admin_role(
    db_session: Session, pg_schema_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "quan-tri-mat-khau-dai")
    monkeypatch.setattr(cli, "session_factory_for", lambda url: pg_schema_factory)
    monkeypatch.setattr(cli, "get_settings", lambda: _settings_with_url())

    assert cli.main(["create-admin", "--email", "Admin@Example.com"]) == 0
    row = db_session.execute(text("select email, role, password_hash from users")).one()
    assert row[0] == "admin@example.com"
    assert row[1] == "admin"
    assert row[2].startswith("$argon2id$")
    assert "quan-tri-mat-khau-dai" not in row[2]


def test_create_admin_refuses_duplicate_and_weak_password(
    db_session: Session, pg_schema_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "session_factory_for", lambda url: pg_schema_factory)
    monkeypatch.setattr(cli, "get_settings", lambda: _settings_with_url())

    monkeypatch.setenv("ADMIN_PASSWORD", "ngan")
    assert cli.main(["create-admin", "--email", "admin@example.com"]) == 1
    assert "Mật khẩu không hợp lệ" in capsys.readouterr().err

    monkeypatch.setenv("ADMIN_PASSWORD", "quan-tri-mat-khau-dai")
    assert cli.main(["create-admin", "--email", "admin@example.com"]) == 0
    assert cli.main(["create-admin", "--email", "ADMIN@example.com"]) == 1
    count = db_session.execute(text("select count(*) from users")).scalar_one()
    assert count == 1


def test_create_admin_never_prints_password(
    pg_schema_factory: sessionmaker, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = "mat-khau-quan-tri-khong-duoc-in"
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    monkeypatch.setattr(cli, "session_factory_for", lambda url: pg_schema_factory)
    monkeypatch.setattr(cli, "get_settings", lambda: _settings_with_url())
    assert cli.main(["create-admin", "--email", "root@example.com"]) == 0
    captured = capsys.readouterr()
    assert secret not in captured.out + captured.err


def _settings_with_url():  # type: ignore[no-untyped-def]
    from app.core.config import Settings

    return Settings(_env_file=None, secret_key="x" * 32, database_url=PG_URL)


@pytest.fixture
def pg_schema_factory(pg_schema) -> sessionmaker:  # type: ignore[no-untyped-def]
    engine, _ = pg_schema
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_backend_dir_is_where_alembic_ini_lives() -> None:
    assert (BACKEND_DIR / "alembic.ini").is_file()
    assert (BACKEND_DIR / "migrations" / "versions" / "0001_auth_portfolio_audit.py").is_file()
    assert Path(BACKEND_DIR / "migrations").is_dir()
