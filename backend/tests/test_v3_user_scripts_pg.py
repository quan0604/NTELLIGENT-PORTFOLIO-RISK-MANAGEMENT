"""PostgreSQL integration tests for user scripts CRUD, byte/count limits, CSRF, conflict, and concurrency (Task 44)."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import uuid

from alembic import command
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.db.models import User, UserScript
from tests.conftest import PASSWORD_A, PASSWORD_B, _alembic_config
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

MAX_BYTES = 32 * 1024


@pytest.fixture
def script_users(new_client: Callable[..., TestClient]):
    a, b = new_client(), new_client()
    ta = register_and_login(a, "script.a@example.com", PASSWORD_A)
    tb = register_and_login(b, "script.b@example.com", PASSWORD_B)
    return a, ta, b, tb


def _payload(name: str = "MA 20/50", code: str = 'indicator("MA")\nplot(close)', kind: str = "indicator") -> dict[str, str]:
    return {"name": name, "code": code, "kind": kind}


def test_scripts_auth_csrf_crud_and_user_isolation(script_users, new_client: Callable[..., TestClient]) -> None:
    a, ta, b, tb = script_users
    anon = new_client()
    assert anon.get("/api/v1/scripts").status_code == 401
    assert anon.post("/api/v1/scripts", json=_payload()).status_code == 401

    assert a.post("/api/v1/scripts", json=_payload()).status_code == 403
    assert a.get("/api/v1/scripts").json() == {"items": []}

    created = a.post("/api/v1/scripts", json=_payload("Cắt MA 20/50", 'strategy("MA")\nplot(close)', "strategy"), headers=csrf_headers(ta))
    assert created.status_code == 201, created.text
    item = created.json()
    script_id = item["id"]
    assert item["name"] == "Cắt MA 20/50"
    assert item["kind"] == "strategy"
    assert "created_at" in item and "updated_at" in item

    assert a.get("/api/v1/scripts").json()["items"] == [item]
    assert b.get("/api/v1/scripts").json() == {"items": []}

    # User B cannot update or delete A's script (404), nor omit CSRF (403)
    assert b.put(
        f"/api/v1/scripts/{script_id}",
        json={**_payload("Hack"), "base_updated_at": item["updated_at"]},
    ).status_code == 403
    assert b.put(
        f"/api/v1/scripts/{script_id}",
        json={**_payload("Hack"), "base_updated_at": item["updated_at"]},
        headers=csrf_headers(tb),
    ).status_code == 404
    assert b.delete(f"/api/v1/scripts/{script_id}").status_code == 403
    assert b.delete(f"/api/v1/scripts/{script_id}", headers=csrf_headers(tb)).status_code == 404

    # A updates cleanly with base_updated_at
    updated = a.put(
        f"/api/v1/scripts/{script_id}",
        json={**_payload("MA v2", 'indicator("MA v2")\nplot(close)', "indicator"), "base_updated_at": item["updated_at"]},
        headers=csrf_headers(ta),
    )
    assert updated.status_code == 200, updated.text
    updated_item = updated.json()
    assert updated_item["name"] == "MA v2"
    assert updated_item["updated_at"] != item["updated_at"]

    # Missing/non-owned delete vs valid delete
    assert a.delete(f"/api/v1/scripts/{uuid.uuid4()}", headers=csrf_headers(ta)).status_code == 404
    assert a.delete(f"/api/v1/scripts/{script_id}", headers=csrf_headers(ta)).status_code == 204
    assert a.get("/api/v1/scripts").json() == {"items": []}


def test_scripts_20_limit_and_concurrent_create_cannot_exceed_20(script_users, db_session: Session) -> None:
    a, ta, b, tb = script_users
    for idx in range(19):
        res = a.post("/api/v1/scripts", json=_payload(f"Script {idx + 1}"), headers=csrf_headers(ta))
        assert res.status_code == 201, res.text

    # Concurrent 20th create races: only one succeeds, the other sees script_limit (409)
    barrier = Barrier(2)

    def _create(idx: int) -> int:
        barrier.wait()
        return a.post("/api/v1/scripts", json=_payload(f"Race {idx}"), headers=csrf_headers(ta)).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [f.result() for f in (pool.submit(_create, 1), pool.submit(_create, 2))]

    assert sorted(outcomes) == [201, 409]
    items = a.get("/api/v1/scripts").json()["items"]
    assert len(items) == 20
    assert db_session.scalar(select(func.count()).select_from(UserScript)) == 20

    # User B has an independent quota
    assert b.post("/api/v1/scripts", json=_payload("B script"), headers=csrf_headers(tb)).status_code == 201

    # Next create for A hits 409 script_limit; after delete, create succeeds again
    limit_res = a.post("/api/v1/scripts", json=_payload("Script 21"), headers=csrf_headers(ta))
    assert limit_res.status_code == 409
    assert limit_res.json()["error"]["code"] == "script_limit"

    assert a.delete(f"/api/v1/scripts/{items[0]['id']}", headers=csrf_headers(ta)).status_code == 204
    assert a.post("/api/v1/scripts", json=_payload("Replacement"), headers=csrf_headers(ta)).status_code == 201


def test_scripts_utf8_byte_limit_32768_vs_32769_and_validation(script_users) -> None:
    a, ta, _, _ = script_users

    # Multi-byte UTF-8 ("₫" is 1 Python char, 3 UTF-8 bytes)
    prefix = "// "
    base = len(prefix.encode("utf-8"))
    count_3b = (MAX_BYTES - base) // 3
    rem = (MAX_BYTES - base) % 3
    code_exact = prefix + ("₫" * count_3b) + ("a" * rem)
    assert len(code_exact) < MAX_BYTES
    assert len(code_exact.encode("utf-8")) == MAX_BYTES

    accepted = a.post("/api/v1/scripts", json=_payload("Exact 32KiB", code_exact), headers=csrf_headers(ta))
    assert accepted.status_code == 201, accepted.text
    created = accepted.json()
    assert created["code"] == code_exact

    code_over = f"{code_exact}a"
    assert len(code_over) < MAX_BYTES
    assert len(code_over.encode("utf-8")) == MAX_BYTES + 1

    rejected_post = a.post("/api/v1/scripts", json=_payload("Over 32KiB", code_over), headers=csrf_headers(ta))
    assert rejected_post.status_code == 422

    rejected_put = a.put(
        f"/api/v1/scripts/{created['id']}",
        json={**_payload("Over 32KiB", code_over), "base_updated_at": created["updated_at"]},
        headers=csrf_headers(ta),
    )
    assert rejected_put.status_code == 422
    assert a.get("/api/v1/scripts").json()["items"][0]["code"] == code_exact

    # Blank name, >80 chars name, invalid kind
    assert a.post("/api/v1/scripts", json=_payload("   "), headers=csrf_headers(ta)).status_code == 422
    assert a.post("/api/v1/scripts", json=_payload("x" * 81), headers=csrf_headers(ta)).status_code == 422
    assert a.post("/api/v1/scripts", json={"name": "Bad", "code": "plot(close)", "kind": "other"}, headers=csrf_headers(ta)).status_code == 422


def test_scripts_stale_base_updated_at_and_concurrent_update_conflict(script_users) -> None:
    a, ta, _, _ = script_users
    created = a.post("/api/v1/scripts", json=_payload("Initial", "// v0"), headers=csrf_headers(ta)).json()
    sid = created["id"]
    t0 = created["updated_at"]

    barrier = Barrier(2)

    def _update(label: str) -> tuple[str, int, str | None]:
        barrier.wait()
        res = a.put(
            f"/api/v1/scripts/{sid}",
            json={**_payload("Updated", f"// {label}"), "base_updated_at": t0},
            headers=csrf_headers(ta),
        )
        code = res.json()["error"]["code"] if res.status_code >= 400 else None
        return label, res.status_code, code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [f.result() for f in (pool.submit(_update, "win-a"), pool.submit(_update, "win-b"))]

    assert sorted(status for _, status, _ in outcomes) == [200, 409]
    loser_code = next(err_code for _, status, err_code in outcomes if status == 409)
    assert loser_code == "script_conflict"
    winner = next(label for label, status, _ in outcomes if status == 200)

    # Sequential stale update using t0 also fails with 409 without overwriting winner
    stale = a.put(
        f"/api/v1/scripts/{sid}",
        json={**_payload("Stale", "// stale"), "base_updated_at": t0},
        headers=csrf_headers(ta),
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "script_conflict"

    stored = a.get("/api/v1/scripts").json()["items"]
    assert len(stored) == 1
    assert stored[0]["code"] == f"// {winner}"


def test_migration_0020_user_scripts_downgrade_upgrade_and_cascade(pg_schema: tuple[object, str]) -> None:
    engine, _ = pg_schema
    user_id = uuid.uuid4()
    script_id = uuid.uuid4()

    with engine.connect() as conn:  # type: ignore[attr-defined]
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        assert ScriptDirectory.from_config(cfg).get_heads() == ["0025_merge_chatbot_fx_heads"]
        assert "user_scripts" in inspect(conn).get_table_names()

        conn.execute(
            text(
                "INSERT INTO users (id, email, password_hash, display_name, role, is_active, failed_login_count, created_at, updated_at) "
                "VALUES (:id, 'u@example.com', 'h', 'U', 'user', true, 0, now(), now())"
            ),
            {"id": user_id},
        )
        conn.execute(
            text(
                "INSERT INTO user_scripts (id, user_id, name, code, kind) "
                "VALUES (:sid, :uid, 'Test', 'plot(close)', 'indicator')"
            ),
            {"sid": script_id, "uid": user_id},
        )
        conn.commit()

        # Deleting user cascades to user_scripts
        conn.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user_id})
        conn.commit()
        assert conn.execute(text("SELECT count(*) FROM user_scripts WHERE id = :sid"), {"sid": script_id}).scalar_one() == 0

        command.downgrade(cfg, "0019_user_prefs")
        conn.commit()
        assert "user_scripts" not in inspect(conn).get_table_names()

        command.upgrade(cfg, "0020_user_scripts")
        conn.commit()
        assert "user_scripts" in inspect(conn).get_table_names()
