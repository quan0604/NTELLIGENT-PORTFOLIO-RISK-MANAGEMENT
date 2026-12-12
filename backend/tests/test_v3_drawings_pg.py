"""PostgreSQL integration tests for account-scoped chart drawings and versioned writes."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import pytest
import json
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import ChartDrawing, Instrument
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


def drawing(*, points: int = 2, ident: str = "d1") -> dict[str, Any]:
    return {"id": ident, "tool": "trend", "points": [{"t": 1797076800000 + i * 60000, "p": 2.0 + i} for i in range(points)],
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


@pytest.mark.parametrize("count", [1, 2, 5])
def test_one_two_and_five_points_are_accepted_and_round_trip(drawing_users, count):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    submitted = drawing(points=count)
    written = a.put(path, json={"base_version": 0, "drawings": [submitted]}, headers=csrf_headers(ta))
    assert written.status_code == 200, written.text
    saved = a.get(path).json()
    assert saved == {"version": 1, "drawings": [submitted]}
    if count == 2:
        assert saved["drawings"][0]["points"] == [
            {"t": 1797076800000, "p": 2.0}, {"t": 1797076860000, "p": 3.0}
        ]


@pytest.mark.parametrize("count", [0, 6, 15])
def test_zero_six_and_fifteen_points_are_rejected_without_changing_saved_version(drawing_users, count):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    baseline = drawing(points=2)
    assert a.put(path, json={"base_version": 0, "drawings": [baseline]}, headers=csrf_headers(ta)).status_code == 200
    invalid = a.put(path, json={"base_version": 1, "drawings": [drawing(points=count)]}, headers=csrf_headers(ta))
    assert invalid.status_code == 422
    assert a.get(path).json() == {"version": 1, "drawings": [baseline]}


def test_nonzero_base_version_cannot_create_first_document(drawing_users, db_session: Session):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    assert a.get(path).json() == {"version": 0, "drawings": []}
    response = a.put(path, json={"base_version": 7, "drawings": [drawing(points=2)]}, headers=csrf_headers(ta))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "drawings_conflict"
    assert a.get(path).json() == {"version": 0, "drawings": []}
    assert db_session.scalar(select(func.count()).select_from(ChartDrawing).where(ChartDrawing.instrument_id == ids["BTCUSDT"])) == 0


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
        bad = [{**drawing(points=2), "tool": "unknown"}]
        response = a.put(path, json={"base_version": 1, "drawings": bad}, headers=csrf_headers(ta))
    else:
        invalid = float("nan") if case == "nan" else float("inf")
        bad = [{**drawing(points=2), "points": [{"t": 1797076800000, "p": invalid}, {"t": 1797076860000, "p": 3.0}]}]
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


def test_body_byte_limit_accepts_49152_and_rejects_49153_in_stream(drawing_users):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    def padded(version: int, size: int) -> bytes:
        raw = json.dumps({"base_version": version, "drawings": [drawing(points=2)]}, separators=(",", ":")).encode()
        assert len(raw) < size
        return raw + b" " * (size - len(raw))
    exact = padded(0, 49152)
    accepted = a.put(path, content=iter([exact[:16384], exact[16384:32768], exact[32768:]]), headers={**csrf_headers(ta), "content-type": "application/json"})
    assert accepted.status_code == 200
    overflow = padded(1, 49153)
    rejected = a.put(path, content=iter([overflow[:16384], overflow[16384:32768], overflow[32768:]]), headers={**csrf_headers(ta), "content-type": "application/json"})
    assert rejected.status_code == 413 and rejected.json()["error"]["code"] == "drawings_too_large"
    assert a.get(path).json() == {"version": 1, "drawings": [drawing(points=2)]}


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


def test_simultaneous_updates_of_same_version_only_one_wins(drawing_users):
    a, ta, _, _, ids = drawing_users
    path = f"/api/v1/instruments/{ids['BTCUSDT']}/drawings"
    assert a.put(path, json={"base_version": 0, "drawings": [drawing()]}, headers=csrf_headers(ta)).status_code == 200
    barrier = Barrier(2)
    def write(ident: str):
        barrier.wait()
        response = a.put(path, json={"base_version": 1, "drawings": [drawing(ident=ident)]}, headers=csrf_headers(ta))
        return ident, response.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [future.result() for future in (pool.submit(write, "update-a"), pool.submit(write, "update-b"))]
    assert sorted(status for _, status in outcomes) == [200, 409]
    winner = next(ident for ident, status in outcomes if status == 200)
    assert a.get(path).json() == {"version": 2, "drawings": [drawing(ident=winner)]}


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
