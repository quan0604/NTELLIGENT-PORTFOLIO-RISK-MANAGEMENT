"""Thiếu cấu hình: health vẫn chạy, endpoint cần DB dừng với thông báo rõ. Không cần PostgreSQL."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture
def unconfigured_client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, secret_key=None, database_url=None)
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


def test_health_works_without_secret_key_or_database(unconfigured_client: TestClient) -> None:
    response = unconfigured_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_auth_endpoint_stops_with_clear_log_when_database_url_missing(
    unconfigured_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = unconfigured_client.get("/api/v1/auth/me", headers={"Cookie": "ipr_session=abc"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "Thiếu DATABASE_URL" in logged
    assert "abc" not in logged  # không ghi cookie vào log
