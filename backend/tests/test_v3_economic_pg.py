import json
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app import cli
from app.db.models import EconomicEvent
from app.services.economic_calendar import seed_economic_events
from tests.conftest import PASSWORD_A, START
from tests.contract import assert_matches_contract
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres
URL = "/api/v1/economic-events"


@pytest.fixture
def client(new_client):
    c = new_client()
    register_and_login(c, "v3.calendar@example.com", PASSWORD_A)
    return c


def add(db, *, minutes, code="X", title=None, importance=3, actual="3.3", forecast="3.0", is_simulated=True):
    db.add(
        EconomicEvent(
            code=code, country="US", title=title or code, importance=importance, unit="%",
            release_at=START + timedelta(minutes=minutes), previous=Decimal("3.1"),
            forecast=None if forecast is None else Decimal(forecast),
            actual=None if actual is None else Decimal(actual), is_simulated=is_simulated,
        )
    )
    db.commit()


def test_events_require_login(new_client):
    assert new_client().get(URL).status_code == 401


def test_actual_is_hidden_until_release(client, db_session, clock):
    add(db_session, minutes=10)
    before = client.get(URL)
    assert_matches_contract("listEconomicEvents", 200, before)
    [event] = before.json()["items"]
    assert (event["actual"], event["released"], event["surprise"]) == (None, False, None)
    assert "3.3" not in before.text
    clock.advance(minutes=20)
    after = client.get(URL)
    assert_matches_contract("listEconomicEvents", 200, after)
    [event] = after.json()["items"]
    assert (event["actual"], event["released"], event["surprise"]) == ("3.3", True, "above")


def test_release_boundary_just_before_at_and_after(client, db_session, clock):
    add(db_session, minutes=10)
    release = START + timedelta(minutes=10)
    clock.now = release - timedelta(seconds=1)
    [event] = client.get(URL).json()["items"]
    assert (event["released"], event["actual"]) == (False, None)
    clock.now = release
    [event] = client.get(URL).json()["items"]
    assert (event["released"], event["actual"], event["surprise"]) == (True, "3.3", "above")
    clock.advance(minutes=5)  # phiên đăng nhập hết hạn sau 30 phút không hoạt động, nên không nhảy quá xa
    [event] = client.get(URL).json()["items"]
    assert (event["released"], event["actual"]) == (True, "3.3")


def test_surprise_cases_and_missing_inputs(client, db_session):
    add(db_session, minutes=-60, code="ABOVE", actual="3.3", forecast="3.0")
    add(db_session, minutes=-50, code="BELOW", actual="2.9", forecast="3.0")
    add(db_session, minutes=-40, code="INLINE", actual="3.0", forecast="3.0")
    add(db_session, minutes=-30, code="NO_FORECAST", actual="3.3", forecast=None)
    add(db_session, minutes=-20, code="NO_ACTUAL", actual=None, forecast="3.0")
    by_title = {item["title"]: item for item in client.get(URL).json()["items"]}
    assert by_title["ABOVE"]["surprise"] == "above"
    assert by_title["BELOW"]["surprise"] == "below"
    assert by_title["INLINE"]["surprise"] == "inline"
    assert (by_title["NO_FORECAST"]["actual"], by_title["NO_FORECAST"]["surprise"]) == ("3.3", None)
    assert (by_title["NO_ACTUAL"]["released"], by_title["NO_ACTUAL"]["surprise"]) == (True, None)


def test_min_importance_filters(client, db_session):
    add(db_session, minutes=10, code="LOW", importance=1)
    add(db_session, minutes=11, code="HIGH", importance=3)
    items = client.get(f"{URL}?min_importance=3").json()["items"]
    assert [item["importance"] for item in items] == [3]


def test_day_window_and_parameter_bounds(client, db_session):
    add(db_session, minutes=-8 * 24 * 60, code="OLD")
    add(db_session, minutes=60, code="NEXT")
    add(db_session, minutes=15 * 24 * 60, code="FAR")
    assert [item["title"] for item in client.get(URL).json()["items"]] == ["NEXT"]
    assert "OLD" in [item["title"] for item in client.get(f"{URL}?days_back=8").json()["items"]]
    assert "FAR" in [item["title"] for item in client.get(f"{URL}?days_ahead=60").json()["items"]]
    for query in ("days_back=31", "days_ahead=61", "min_importance=0", "min_importance=4"):
        response = client.get(f"{URL}?{query}")
        assert response.status_code == 422
        assert_matches_contract("listEconomicEvents", 422, response)


def test_demo_claims_release_three_minutes_after_seed(client, db_session, clock):
    seed_economic_events(db_session, now=START)
    db_session.commit()
    title = "Đơn xin trợ cấp thất nghiệp lần đầu"
    claims = next(item for item in client.get(URL).json()["items"] if item["title"] == title)
    assert (claims["released"], claims["actual"]) == (False, None)
    clock.advance(minutes=3)
    claims = next(item for item in client.get(URL).json()["items"] if item["title"] == title)
    assert (claims["released"], claims["actual"]) == (True, "218")


def test_cli_seed_prints_count_and_is_idempotent(db_session, pg_schema, monkeypatch, capsys):
    engine, _ = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, "session_factory_for", lambda url: factory)
    assert cli.main(["seed-economic-events"]) == 0
    assert json.loads(capsys.readouterr().out) == {"events": 10}
    assert cli.main(["seed-economic-events"]) == 0
    assert json.loads(capsys.readouterr().out) == {"events": 10}
    assert db_session.scalar(select(func.count()).select_from(EconomicEvent)) == 10


def test_seeding_twice_does_not_duplicate_moves_simulated_and_keeps_real(db_session):
    count = seed_economic_events(db_session, now=START)
    db_session.commit()
    assert count == 10
    add(db_session, minutes=5, code="REAL", is_simulated=False)
    seed_economic_events(db_session, now=START + timedelta(hours=1))
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(EconomicEvent)) == count + 1
    claims_at = db_session.scalar(select(EconomicEvent.release_at).where(EconomicEvent.code == "US_CLAIMS"))
    assert claims_at == START + timedelta(hours=1, minutes=3)
    real = db_session.scalar(select(EconomicEvent).where(EconomicEvent.code == "REAL"))
    assert real is not None and real.is_simulated is False
