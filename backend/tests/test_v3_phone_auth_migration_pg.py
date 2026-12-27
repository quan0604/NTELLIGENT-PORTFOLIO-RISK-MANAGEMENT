from __future__ import annotations

import uuid
from typing import Any

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from tests.conftest import _alembic_config, create_test_schema, drop_test_schema, make_schema_engine

pytestmark = pytest.mark.postgres

PREVIOUS = "0025_merge_chatbot_fx_heads"
NEW_HEAD = "0026_v3_phone_auth"


def _migrate(engine: Any, target: str) -> None:
    cfg = _alembic_config()
    with engine.connect() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, target)
        conn.commit()


def test_upgrade_keeps_existing_users_and_rejects_duplicate_phone() -> None:
    schema = create_test_schema()
    engine = make_schema_engine(schema)
    try:
        _migrate(engine, PREVIOUS)
        legacy_user_id = uuid.uuid4()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, display_name, role, is_active, "
                    "failed_login_count, created_at, updated_at) "
                    "VALUES (:id, 'legacy@example.com', 'hash-legacy', 'Legacy User', 'user', true, 0, now(), now())"
                ),
                {"id": legacy_user_id},
            )

        _migrate(engine, NEW_HEAD)

        with engine.connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert rev == NEW_HEAD

            tables = set(inspect(conn).get_table_names())
            assert "phone_challenges" in tables
            assert "phone_rate_buckets" in tables

            row = conn.execute(
                text("SELECT email, display_name, phone_e164, phone_verified_at FROM users WHERE id = :id"),
                {"id": legacy_user_id},
            ).one()
            assert row == ("legacy@example.com", "Legacy User", None, None)

        # Pair constraint: phone_e164 and phone_verified_at must both be set or both null.
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, password_hash, display_name, role, is_active, "
                        "failed_login_count, phone_e164, phone_verified_at, created_at, updated_at) "
                        "VALUES (:id, 'half1@example.com', 'h', 'Half', 'user', true, 0, '+84912345678', NULL, now(), now())"
                    ),
                    {"id": uuid.uuid4()},
                )

        # Insert valid verified phone user.
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, display_name, role, is_active, "
                    "failed_login_count, phone_e164, phone_verified_at, created_at, updated_at) "
                    "VALUES (:id, 'p1@example.com', 'h', 'P1', 'user', true, 0, '+84912345678', now(), now(), now())"
                ),
                {"id": uuid.uuid4()},
            )

        # Duplicate phone_e164 rejected by unique index.
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, password_hash, display_name, role, is_active, "
                        "failed_login_count, phone_e164, phone_verified_at, created_at, updated_at) "
                        "VALUES (:id, 'p2@example.com', 'h', 'P2', 'user', true, 0, '+84912345678', now(), now(), now())"
                    ),
                    {"id": uuid.uuid4()},
                )

        # Duplicate email still rejected.
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, password_hash, display_name, role, is_active, "
                        "failed_login_count, created_at, updated_at) "
                        "VALUES (:id, 'LEGACY@example.com', 'h', 'Dup', 'user', true, 0, now(), now())"
                    ),
                    {"id": uuid.uuid4()},
                )
    finally:
        engine.dispose()
        drop_test_schema(schema)
