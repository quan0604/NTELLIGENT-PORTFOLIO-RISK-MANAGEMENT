"""SEC-02: correlation ID từ ingress chỉ được nhận sau allowlist và chỉ khi bật tin cậy proxy."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.request_id import (
    RequestIdMiddleware,
    request_id_of,
    sanitize_request_id,
)


def _echo_scope_client(*, trust: bool) -> TestClient:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware, trust_incoming_header=trust)

    @app.get("/probe")
    def probe(request: Request) -> dict[str, str]:
        return {"id": request_id_of(request)}

    return TestClient(app)


def test_sanitize_request_id_allowlist() -> None:
    assert sanitize_request_id("a1b2c3d4") == "a1b2c3d4"
    assert sanitize_request_id("3f9c0e2a-1b4d-4c5e-8f6a-0123456789ab") is not None
    assert sanitize_request_id("req_abcdefghijkl") is not None
    # Rỗng, quá ngắn, quá dài, khoảng trắng, CR/LF, ký tự lạ, bắt đầu bằng dấu chấm/gạch đều bị từ chối.
    for bad in ("", "short", "a" * 65, "has space1", "line\r\nbreak", "kí-tự", ".leadingdot", "-leadingdash"):
        assert sanitize_request_id(bad) is None, bad


def test_incoming_request_id_ignored_by_default() -> None:
    client = _echo_scope_client(trust=False)
    response = client.get("/probe", headers={"X-Request-ID": "clientsupplied1"})
    assert response.status_code == 200
    assert response.json()["id"] != "clientsupplied1"
    assert response.headers["X-Request-ID"] == response.json()["id"]


def test_incoming_request_id_used_when_trusted_and_valid() -> None:
    client = _echo_scope_client(trust=True)
    response = client.get("/probe", headers={"X-Request-ID": "3f9c0e2a1b4d4c5e8f6a0123456789ab"})
    assert response.json()["id"] == "3f9c0e2a1b4d4c5e8f6a0123456789ab"
    assert response.headers["X-Request-ID"] == "3f9c0e2a1b4d4c5e8f6a0123456789ab"


def test_incoming_request_id_replaced_when_trusted_but_invalid() -> None:
    client = _echo_scope_client(trust=True)
    response = client.get("/probe", headers={"X-Request-ID": "bad value\r\nX-Injected: 1"})
    assert response.status_code == 200
    assert response.json()["id"].startswith("req_")
    assert "Injected" not in response.headers
