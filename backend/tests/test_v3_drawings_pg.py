"""PostgreSQL integration tests for account-scoped chart drawings and versioned writes."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import pytest
import json
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Instrument
from app.market_data.instruments import sync_catalog
from tests.conftest import PASSWORD_A, PASSWORD_B
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres


@pytest.fixture
def drawing_users(new_client: Callable[..., TestClient], db_session: Session):
    sync_catalog(db_session)
    ids = dict(db_session.execute(select(Instrument.symbol, Instrument.id)).all())
    db_session.commit()
    a, b = new_client(), new_client()
    ta = register_and_login(a, "draw.a@example.com", PASSWORD_A)
    tb = register_and_login(b, "draw.b@example.com", PASSWORD_B)
    return a, ta, b, tb, ids


def drawing() -> dict[str, Any]:
    return {"id": "d1", "tool": "trend", "points": [{"t": i, "p": 2.0} for i in range(15)],
            "style": {"color": "#fff", "width": 2, "dash": False},
            "locked": False, "hidden": False}


def test_drawings_round_trip_isolated_by_user_and_instrument(drawing_users):
    a, ta, b, _, ids = drawing_users
    one, two = ids["BTCUSDT"], ids["ETHUSDT"]
    assert a.get(f"/api/v1/instruments/{one}/drawings").json() == {"version": 0, "drawings": []}
    saved = a.put(f"/api/v1/instruments/{one}/drawings", json={"base_version": 0, "drawings": [drawing()]}, headers=csrf_headers(ta))
    assert saved.status_code == 200 and saved.json() == {"version": 1, "drawings": [drawing()]}
    assert b.get(f"/api/v1/instruments/{one}/drawings").json() == {"version": 0, "drawings": []}
    assert a.get(f"/api/v1/instruments/{two}/drawings").json() == {"version": 0, "drawings": []}
    deleted = a.put(f"/api/v1/instruments/{one}/drawings", json={"base_version": 1, "drawings": []}, headers=csrf_headers(ta))
    assert deleted.json() == {"version": 2, "drawings": []}


def test_auth_csrf_conflict_and_missing_instrument(drawing_users, new_client):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    anon = new_client()
    assert anon.get(path).status_code == 401
    assert a.put(path, json={"base_version": 0, "drawings": []}).status_code == 403
    assert a.put("/api/v1/instruments/999999/drawings", json={"base_version": 0, "drawings": []}, headers=csrf_headers(ta)).status_code == 404
    assert a.put(path, json={"base_version": 0, "drawings": [drawing()]}, headers=csrf_headers(ta)).status_code == 200
    stale = a.put(path, json={"base_version": 0, "drawings": []}, headers=csrf_headers(ta))
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "drawings_conflict"
    assert a.get(path).json() == {"version": 1, "drawings": [drawing()]}


@pytest.mark.parametrize("case", ["too_many", "unknown_tool", "nan", "infinite"])
def test_invalid_drawings_are_rejected_without_modifying_document(drawing_users, case):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    assert a.put(path, json={"base_version": 0, "drawings": [drawing()]}, headers=csrf_headers(ta)).status_code == 200
    if case == "too_many":
        # Count constraint is reported before item validation, keeping the rejection payload below 48 KiB.
        bad = [{} for _ in range(201)]
        response = a.put(path, json={"base_version": 1, "drawings": bad}, headers=csrf_headers(ta))
    elif case == "unknown_tool":
        bad = [{**drawing(), "tool": "unknown"}]
        response = a.put(path, json={"base_version": 1, "drawings": bad}, headers=csrf_headers(ta))
    else:
        invalid = float("nan") if case == "nan" else float("inf")
        bad = [{**drawing(), "points": [{"t": 1, "p": invalid}] + drawing()["points"][1:]}]
        raw = json.dumps({"base_version": 1, "drawings": bad}, allow_nan=True).encode()
        response = a.put(path, content=raw, headers={**csrf_headers(ta), "content-type": "application/json"})
    assert response.status_code == 422
    assert a.get(path).json() == {"version": 1, "drawings": [drawing()]}


def test_oversized_stream_is_rejected_and_document_is_unchanged(drawing_users):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    body = b'{"base_version":0,"drawings":[]}' + b" " * (49 * 1024)
    response = a.put(path, content=iter([body[:16384], body[16384:32768], body[32768:]]), headers={**csrf_headers(ta), "content-type": "application/json"})
    assert response.status_code == 413 and response.json()["error"]["code"] == "drawings_too_large"
    assert a.get(path).json() == {"version": 0, "drawings": []}


def test_simultaneous_initial_writes_only_one_wins(drawing_users):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    barrier = Barrier(2)
    def write(client: TestClient, token: str, ident: str):
        barrier.wait()
        return client.put(path, json={"base_version": 0, "drawings": [{**drawing(), "id": ident}]}, headers=csrf_headers(token)).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result() for f in [pool.submit(write, a, ta, "a"), pool.submit(write, a, ta, "b")]]
    assert sorted(results) == [200, 409]
    stored = a.get(path).json()
    assert stored["version"] == 1 and len(stored["drawings"]) == 1


def test_migration_0018_downgrade_and_upgrade():
    from alembic import command
    from sqlalchemy import inspect
    from tests.conftest import _alembic_config, create_test_schema, drop_test_schema, make_schema_engine
    schema = create_test_schema()
    db_engine = make_schema_engine(schema)
    cfg = _alembic_config()
    try:
        with db_engine.connect() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "0017_google_login")
            conn.commit()
            command.upgrade(cfg, "0018_chart_drawings")
            conn.commit()
            command.downgrade(cfg, "0017_google_login")
            conn.commit()
            assert "chart_drawings" not in inspect(conn).get_table_names()
            command.upgrade(cfg, "0018_chart_drawings")
            conn.commit()
            assert "chart_drawings" in inspect(conn).get_table_names()
    finally:
        db_engine.dispose()
        drop_test_schema(schema)
