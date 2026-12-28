"""Regression tests for official FRED API US Economic Calendar adapter & sync worker."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import EconomicEvent
from app.market_data.fred_provider import (
    FLAGSHIP_US_SERIES,
    fetch_fred_events,
    parse_fred_observations,
)
from app.services.economic_summary import summarize_economic_release
from app.services.economic_sync import CalendarSyncWorker
from tests.conftest import PASSWORD_A
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres

REAL_FRED_SAMPLES = {
    "CPIAUCSL": {
        "observations": [
            {"realtime_start": "2026-12-10", "realtime_end": "2026-12-10", "date": "2026-11-01", "value": "337.196"},
            {"realtime_start": "2026-12-10", "realtime_end": "2026-12-10", "date": "2026-10-01", "value": "336.410"},
        ]
    },
    "PAYEMS": {
        "observations": [
            {"realtime_start": "2026-12-12", "realtime_end": "2026-12-12", "date": "2026-11-01", "value": "."},
            {"realtime_start": "2026-12-12", "realtime_end": "2026-12-12", "date": "2026-10-01", "value": "159209"},
            {"realtime_start": "2026-12-12", "realtime_end": "2026-12-12", "date": "2026-09-01", "value": "159050"},
        ]
    },
    "UNRATE": {
        "observations": [
            {"realtime_start": "2026-12-04", "realtime_end": "2026-12-04", "date": "2026-11-01", "value": "4"},
            {"realtime_start": "2026-12-04", "realtime_end": "2026-12-04", "date": "2026-10-01", "value": "4.1"},
        ]
    },
    "DFEDTARU": {
        "observations": [
            {"realtime_start": "2026-12-20", "realtime_end": "2026-12-20", "date": "2026-12-20", "value": "4.25"},
            {"realtime_start": "2026-12-20", "realtime_end": "2026-12-20", "date": "2026-12-19", "value": "4.50"},
        ]
    },
}


def test_parse_fred_observations_skips_dot_missing_and_sets_no_forecast() -> None:
    payems = next(s for s in FLAGSHIP_US_SERIES if s.series_id == "PAYEMS")
    ev = parse_fred_observations(payems, REAL_FRED_SAMPLES["PAYEMS"])
    assert ev is not None
    assert ev.provider == "fred"
    assert ev.provider_event_id == "fred:PAYEMS:2026-10-01"
    assert ev.country == "US"
    assert ev.importance == 3
    assert ev.actual == Decimal("159209")
    assert ev.previous == Decimal("159050")
    assert ev.forecast is None
    assert ev.source_url == "https://www.bls.gov/news.release/empsit.toc.htm"
    assert ev.period == "2026-10"


def test_fred_sync_worker_upserts_idempotently_and_api_returns_no_surprise(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock: Any,
) -> None:
    factory = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    now = datetime(2026, 12, 21, 12, 30, tzinfo=UTC)
    clock.now = now

    def fake_http(url: str) -> str:
        for sid, payload in REAL_FRED_SAMPLES.items():
            if f"series_id={sid}" in url:
                return json.dumps(payload)
        raise AssertionError("Unexpected series URL")

    settings = Settings(
        _env_file=None,
        usd_calendar_live=True,
        usd_calendar_provider="fred",
        fred_api_key=SecretStr("mock-fred-key"),
        fred_poll_seconds=1800.0,
    )
    worker = CalendarSyncWorker(settings, factory, lambda: now, http_get=fake_http)
    assert worker.sync_fred_once() == 4
    # Re-running is idempotent (same provider_event_id)
    assert worker.sync_fred_once() == 4

    with factory() as check:
        rows = check.scalars(select(EconomicEvent).where(EconomicEvent.provider == "fred")).all()
        assert len(rows) == 4
        assert all(r.is_simulated is False for r in rows)
        assert all(r.forecast is None for r in rows)
        assert all(r.importance == 3 for r in rows)

    client = new_client(usd_calendar_live=True, usd_calendar_provider="fred")
    register_and_login(client, "fred-cal@example.com", PASSWORD_A)
    resp = client.get("/api/v1/economic-events?min_importance=3&days_back=30")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 4
    cpi = next(i for i in items if i["title"] == "US CPI (All Urban Consumers)")
    assert cpi["released"] is True
    assert cpi["actual"] == "337.196"
    assert cpi["forecast"] is None
    assert cpi["surprise"] is None
    assert cpi["source_url"] == "https://www.bls.gov/cpi/"
    assert "dự báo" not in (cpi["summary_vi"] or "")


def test_fred_worker_respects_flag_off() -> None:
    called = 0

    def fake_http(_url: str) -> str:
        nonlocal called
        called += 1
        return "{}"

    off = Settings(_env_file=None, usd_calendar_live=False, usd_calendar_provider="fred", fred_api_key=SecretStr("x"))
    assert fetch_fred_events(off, http_get=fake_http) == []
    assert called == 0
