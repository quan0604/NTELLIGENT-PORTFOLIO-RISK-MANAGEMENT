"""Hàm phụ cho test HTTP: đăng ký, đăng nhập, lấy CSRF token."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


from tests.conftest import TEST_ORIGIN


def register(
    client: TestClient,
    email: str,
    password: str,
    *,
    display_name: str | None = None,
    origin: str | None = None,
) -> Any:
    body: dict[str, Any] = {"email": email, "password": password}
    if display_name is not None:
        body["display_name"] = display_name
    headers = {"Origin": origin} if origin else {}
    return client.post("/api/v1/auth/register", json=body, headers=headers)


def login(client: TestClient, email: str, password: str, *, origin: str | None = None) -> Any:
    headers = {"Origin": origin} if origin else {}
    return client.post("/api/v1/auth/login", json={"email": email, "password": password}, headers=headers)


def register_and_login(client: TestClient, email: str, password: str) -> str:
    """Đăng ký rồi đăng nhập trong cùng client. Trả CSRF token của phiên mới."""
    created = register(client, email, password, origin=TEST_ORIGIN)
    assert created.status_code == 201, created.text
    response = login(client, email, password, origin=TEST_ORIGIN)
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def csrf_headers(token: str) -> dict[str, str]:
    return {"X-CSRF-Token": token}
