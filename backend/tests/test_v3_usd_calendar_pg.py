"""T2: Đồng bộ lịch USD theo adapter, khóa ổn định, vòng đời trạng thái và chống trộn nguồn."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import EconomicEvent
from app.services.economic_calendar import seed_economic_events
from tests.conftest import PASSWORD_A, START
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres
URL = "/api/v1/economic-events"


def _sample_te_rows() -> list[dict[str, object]]:
    return [
        {
            "CalendarId": "te-cpi-202612",
            "Date": "2026-11-16T09:10:00",
            "Country": "United States",
            "Category": "Inflation Rate",
            "Event": "CPI YoY",
            "Reference": "Oct",
            "Importance": 3,
            "Previous": "3.1%",
            "Forecast": "3.0%",
            "Actual": "",
            "URL": "/united-states/inflation-cpi",
            "LastUpdate": "2026-11-16T08:00:00",
        },
        {
            "CalendarId": "te-minor-us",
            "Date": "2026-11-16T09:20:00",
            "Country": "United States",
            "Category": "Housing",
            "Event": "Building Permits",
            "Importance": 1,
            "Previous": "1.4M",
            "Forecast": "1.5M",
            "Actual": "",
            "LastUpdate": "2026-11-16T08:00:00",
        },
        {
            "CalendarId": "te-eu-cpi",
            "Date": "2026-11-16T09:30:00",
            "Country": "Euro Area",
            "Category": "Inflation Rate",
            "Event": "EA CPI YoY",
            "Importance": 3,
            "Previous": "2.2%",
            "Forecast": "2.1%",
            "Actual": "",
            "LastUpdate": "2026-11-16T08:00:00",
        },
        {
            "CalendarId": "te-pce-202612",
            "Date": "2026-11-16T10:00:00",
            "Country": "United States",
            "Category": "Prices",
            "Event": "Core PCE MoM",
            "Reference": "Oct",
            "Importance": 2,
            "Previous": "0.2%",
            "Forecast": "0.1%",
            "Actual": "",
            "URL": "/united-states/core-pce",
            "LastUpdate": "2026-11-16T08:00:00",
        },
    ]


def test_upsert_idempotent_and_filters_us_importance_ge_2(db_session: Session) -> None:
    from app.market_data.economic_provider import TradingEconomicsAdapter
    from app.services.economic_calendar import upsert_provider_events

    adapter = TradingEconomicsAdapter(base_url="https://api.tradingeconomics.com")
    events = adapter.parse_snapshot(_sample_te_rows())
    # Chỉ giữ US & importance >= 2
    assert [ev.provider_event_id for ev in events] == ["te-cpi-202612", "te-pce-202612"]
    assert all(ev.country == "US" and ev.importance >= 2 for ev in events)
    assert events[0].source_url == "https://tradingeconomics.com/united-states/inflation-cpi"

    assert upsert_provider_events(db_session, events, received_at=START) == 2
    assert upsert_provider_events(db_session, events, received_at=START + timedelta(seconds=30)) == 2
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(EconomicEvent)) == 2


def test_reschedule_keeps_identity_and_stale_revision_is_ignored(db_session: Session) -> None:
    from app.market_data.economic_provider import NormalizedEconomicEvent
    from app.services.economic_calendar import upsert_provider_events

    base = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-nfp-1",
        code="US_NFP",
        country="US",
        title="Nonfarm Payrolls",
        importance=3,
        release_at=START + timedelta(minutes=30),
        period="Nov 2026",
        unit="nghìn",
        previous=Decimal("180"),
        forecast=Decimal("200"),
        actual=None,
        revised_actual=None,
        cancelled=False,
        source_url="https://www.bls.gov/news.release/empsit.toc.htm",
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [base], received_at=START)
    db_session.commit()

    # Dời giờ + có actual mới với source_updated_at mới hơn -> cập nhật tại chỗ, không tạo bản thứ 2
    rescheduled = replace(
        base,
        release_at=START + timedelta(minutes=45),
        actual=Decimal("215"),
        source_updated_at=START + timedelta(minutes=46),
    )
    upsert_provider_events(db_session, [rescheduled], received_at=START + timedelta(minutes=46))
    db_session.commit()

    # Gói cũ đến sai thứ tự (source_updated_at cũ hơn) -> bỏ qua, KHÔNG ghi đè lùi
    stale = replace(
        base,
        actual=None,
        source_updated_at=START + timedelta(minutes=10),
    )
    upsert_provider_events(db_session, [stale], received_at=START + timedelta(minutes=47))
    db_session.commit()

    rows = db_session.scalars(select(EconomicEvent)).all()
    assert len(rows) == 1
    assert rows[0].release_at == START + timedelta(minutes=45)
    assert rows[0].actual == Decimal("215")
    assert rows[0].status == "released"


def test_zero_actual_is_released_and_null_awaits_release(
    new_client: Callable[..., TestClient],
    db_session: Session,
    clock,
) -> None:
    from app.market_data.economic_provider import NormalizedEconomicEvent
    from app.services.economic_calendar import upsert_provider_events

    zero_ev = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-zero-1",
        code="US_CPI_MOM",
        country="US",
        title="CPI MoM",
        importance=3,
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="%",
        previous=Decimal("0.2"),
        forecast=Decimal("0.1"),
        actual=Decimal("0"),
        revised_actual=None,
        cancelled=False,
        source_url="https://www.bls.gov/cpi/",
        source_updated_at=START,
    )
    awaiting_ev = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-wait-1",
        code="US_GDP",
        country="US",
        title="GDP QoQ",
        importance=3,
        release_at=START - timedelta(minutes=2),
        period="Q3 2026",
        unit="%",
        previous=Decimal("2.1"),
        forecast=Decimal("2.0"),
        actual=None,
        revised_actual=None,
        cancelled=False,
        source_url="https://www.bea.gov/",
        source_updated_at=START,
    )
    scheduled_ev = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-sched-1",
        code="US_FED",
        country="US",
        title="Fed Interest Rate Decision",
        importance=3,
        release_at=START + timedelta(hours=2),
        period="Dec 2026",
        unit="%",
        previous=Decimal("4.25"),
        forecast=Decimal("4.00"),
        actual=None,
        revised_actual=None,
        cancelled=False,
        source_url="https://www.federalreserve.gov/",
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [zero_ev, awaiting_ev, scheduled_ev], received_at=START)
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "t2-zero@example.com", PASSWORD_A)
    items = {item["title"]: item for item in client.get(URL).json()["items"]}

    assert items["CPI MoM"]["status"] == "released"
    assert items["CPI MoM"]["released"] is True
    assert items["CPI MoM"]["actual"] == "0"
    assert items["CPI MoM"]["surprise"] == "below"

    # Đã qua giờ nhưng actual=null -> awaiting_release, KHÔNG tự đánh dấu released
    assert items["GDP QoQ"]["status"] == "awaiting_release"
    assert items["GDP QoQ"]["released"] is False
    assert items["GDP QoQ"]["actual"] is None

    assert items["Fed Interest Rate Decision"]["status"] == "scheduled"
    assert items["Fed Interest Rate Decision"]["released"] is False


def test_cancelled_event_and_revision_update(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    from app.market_data.economic_provider import NormalizedEconomicEvent
    from app.services.economic_calendar import upsert_provider_events

    cancelled = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-cancel-1",
        code="US_SPEECH",
        country="US",
        title="Fed Speech",
        importance=2,
        release_at=START + timedelta(minutes=15),
        period=None,
        unit="",
        previous=None,
        forecast=None,
        actual=None,
        revised_actual=None,
        cancelled=True,
        source_url="https://www.federalreserve.gov/",
        source_updated_at=START,
    )
    revised = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-rev-1",
        code="US_RETAIL",
        country="US",
        title="Retail Sales MoM",
        importance=3,
        release_at=START - timedelta(minutes=10),
        period="Nov 2026",
        unit="%",
        previous=Decimal("0.2"),
        forecast=Decimal("0.3"),
        actual=Decimal("0.5"),
        revised_actual=Decimal("0.4"),
        cancelled=False,
        source_url="https://www.census.gov/retail/",
        source_updated_at=START + timedelta(minutes=5),
    )
    upsert_provider_events(db_session, [cancelled, revised], received_at=START)
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "t2-rev@example.com", PASSWORD_A)
    items = {item["title"]: item for item in client.get(URL).json()["items"]}
    assert items["Fed Speech"]["status"] == "cancelled"
    assert items["Fed Speech"]["released"] is False
    assert items["Retail Sales MoM"]["status"] == "released"
    assert items["Retail Sales MoM"]["revised_actual"] == "0.4"


def test_live_mode_never_mixes_demo_events_and_flag_off_keeps_demo(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    from app.market_data.economic_provider import NormalizedEconomicEvent
    from app.services.economic_calendar import upsert_provider_events

    seed_economic_events(db_session, now=START)
    real_ev = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-live-only",
        code="US_LIVE_TEST",
        country="US",
        title="Live US Event",
        importance=3,
        release_at=START + timedelta(minutes=30),
        period="Dec 2026",
        unit="%",
        previous=Decimal("1.0"),
        forecast=Decimal("1.1"),
        actual=None,
        revised_actual=None,
        cancelled=False,
        source_url="https://www.bls.gov/",
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [real_ev], received_at=START)
    db_session.commit()

    live_client = new_client(usd_calendar_live=True)
    register_and_login(live_client, "t2-live@example.com", PASSWORD_A)
    live_items = live_client.get(URL).json()["items"]
    assert [item["title"] for item in live_items] == ["Live US Event"]
    assert all(item["is_simulated"] is False for item in live_items)

    demo_client = new_client(usd_calendar_live=False)
    register_and_login(demo_client, "t2-demo@example.com", PASSWORD_A)
    demo_items = demo_client.get(URL).json()["items"]
    assert len(demo_items) > 0
    assert all(item["is_simulated"] is True for item in demo_items)
    assert "Live US Event" not in [item["title"] for item in demo_items]


def test_missing_or_same_timestamp_cannot_regress_released_event(db_session: Session) -> None:
    from app.market_data.economic_provider import NormalizedEconomicEvent
    from app.services.economic_calendar import upsert_provider_events

    released = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-no-regress",
        code="US_CPI",
        country="US",
        title="CPI YoY",
        importance=3,
        release_at=START - timedelta(minutes=5),
        period="Nov 2026",
        unit="%",
        previous=Decimal("3.0"),
        forecast=Decimal("3.1"),
        actual=Decimal("3.3"),
        revised_actual=Decimal("3.2"),
        cancelled=False,
        source_url="https://www.bls.gov/cpi/",
        source_updated_at=START,
    )
    upsert_provider_events(db_session, [released], received_at=START)
    db_session.commit()

    no_ts = replace(released, actual=None, revised_actual=None, source_updated_at=None)
    same_ts_empty = replace(released, actual=None, revised_actual=None, source_updated_at=START)
    upsert_provider_events(db_session, [no_ts, same_ts_empty], received_at=START + timedelta(minutes=1))
    db_session.commit()

    row = db_session.scalar(select(EconomicEvent).where(EconomicEvent.provider_event_id == "te-no-regress"))
    assert row is not None
    assert row.actual == Decimal("3.3")
    assert row.revised_actual == Decimal("3.2")
    assert row.status == "released"


def test_unit_mismatch_drops_forecast_to_prevent_wrong_surprise() -> None:
    from app.market_data.economic_provider import TradingEconomicsAdapter

    adapter = TradingEconomicsAdapter()
    [ev] = adapter.parse_snapshot([
        {
            "CalendarId": "te-mismatch",
            "Date": "2026-11-16T09:10:00",
            "Country": "United States",
            "Category": "Payrolls",
            "Event": "NFP",
            "Importance": 3,
            "Previous": "180K",
            "Forecast": "0.2M",
            "Actual": "200K",
            "LastUpdate": "2026-11-16T09:10:00",
        }
    ])
    assert ev.actual == Decimal("200")
    assert ev.unit == "K"
    assert ev.forecast is None


def test_real_events_may_share_code_and_release_at_without_conflict(db_session: Session) -> None:
    from app.market_data.economic_provider import NormalizedEconomicEvent
    from app.services.economic_calendar import upsert_provider_events

    ev1 = NormalizedEconomicEvent(
        provider="trading_economics",
        provider_event_id="te-dup-code-1",
        code="US_SAME_CODE",
        country="US",
        title="Release A",
        importance=3,
        release_at=START,
        period="Nov 2026",
        unit="%",
        previous=None,
        forecast=None,
        actual=None,
        revised_actual=None,
        cancelled=False,
        source_url="https://www.bls.gov/",
        source_updated_at=START,
    )
    ev2 = replace(ev1, provider_event_id="te-dup-code-2", title="Release B")
    upsert_provider_events(db_session, [ev1, ev2], received_at=START)
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(EconomicEvent)) == 2


def test_live_list_enforces_us_country_and_importance_ge_2(
    new_client: Callable[..., TestClient],
    db_session: Session,
) -> None:
    db_session.add_all([
        EconomicEvent(
            code="CA_CPI", country="CA", title="Canada CPI", importance=3, unit="%",
            release_at=START + timedelta(minutes=10), is_simulated=False, provider="trading_economics", provider_event_id="p-ca",
        ),
        EconomicEvent(
            code="US_LOW", country="US", title="US Minor", importance=1, unit="%",
            release_at=START + timedelta(minutes=11), is_simulated=False, provider="trading_economics", provider_event_id="p-low",
        ),
        EconomicEvent(
            code="US_MED", country="US", title="US Medium", importance=2, unit="%",
            release_at=START + timedelta(minutes=12), is_simulated=False, provider="trading_economics", provider_event_id="p-med",
        ),
    ])
    db_session.commit()

    client = new_client(usd_calendar_live=True)
    register_and_login(client, "t4-filter@example.com", PASSWORD_A)
    titles = [item["title"] for item in client.get(f"{URL}?min_importance=1").json()["items"]]
    assert titles == ["US Medium"]
