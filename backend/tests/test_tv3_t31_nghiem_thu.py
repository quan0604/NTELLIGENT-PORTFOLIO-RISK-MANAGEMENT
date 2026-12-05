"""Nghiệm thu các biên xếp hạng, chờ giá, cutoff và ngưỡng cảnh báo của T31."""

from datetime import datetime, timedelta
from decimal import Decimal as D

import json
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app import cli, worker
from app.db.models import Notification

from app.analytics.alert_eval import AlertInputError, is_active
from app.analytics.paper_matching import Standing, match, rank, target_session
from tests.test_paper_matching_fx6 import _setup
from tests.test_alert_fx7_pg import SESSIONS, _create_rules, _events, _feed_file, owner
from tests.test_paper_fx6_pg import _paper_rows, _place_fixture_orders, world


@pytest.mark.parametrize(("minute", "day"), [(44, 3), (45, 4), (46, 4)])
def test_tv3_t31_xstc_cutoff(minute, day):
    case = _setup()
    local = datetime(2026, 11, 3, 14, minute, tzinfo=case["cutoff"].timezone)
    assert target_session(local, case["sessions"], case["cutoff"]).day == day


def test_tv3_t31_missing_close_is_pending_then_rejected():
    case = _setup()
    order = case["orders"][0]
    args = dict(sessions=case["sessions"], closes={}, lot_size=case["lot"], fee=case["schedule"],
                cutoff=case["cutoff"], start_cash=case["start_cash"])
    first, second, third = case["sessions"][:3]
    for as_of in (first, second):
        pending = match([order], as_of=as_of, **args).fills[0]
        assert (pending.status, pending.reason, pending.target_session) == ("pending", None, first)

    stopped = match([order], as_of=third, **args).fills[0]
    assert (stopped.status, stopped.reason, stopped.target_session) == ("rejected", "missing_prices", first)

    args["closes"] = {(order.asset, third): D("10300")}
    wrong_session = match([order], as_of=third, **args).fills[0]
    assert (wrong_session.status, wrong_session.reason) == ("rejected", "missing_prices")

    args["closes"][(order.asset, first)] = D("10000")
    recovered = match([order], as_of=third, **args).fills[0]
    assert (recovered.status, recovered.fill_session, recovered.fill_price) == ("filled", first, D("10000"))


def test_tv3_t31_equal_twr_breaks_ties_by_drawdown_and_join_time():
    joined = _setup()["orders"][0].placed_at
    standings = [
        Standing("C", D(".05"), D(".04"), 1, joined),
        Standing("B", D(".05"), D(".01"), 1, joined + timedelta(minutes=1)),
        Standing("A", D(".05"), D(".01"), 1, joined),
    ]
    assert [(number, entry.user) for number, entry in rank(standings)] == [(1, "A"), (2, "B"), (3, "C")]


@pytest.mark.parametrize(("kind", "values", "expected"), [
    ("weight_above", ("19.99", "20", "20.01"), (False, False, True)),
    ("drawdown_below", ("19.99", "20", "20.01"), (False, True, True)),
    ("price_change", ("-19.99", "-20", "-20.01"), (False, True, True)),
    ("missing_price", ("false", "true"), (False, True)),
    ("sync_failed", ("success", "partial", "failed"), (False, True, True)),
])
def test_tv3_t31_thresholds_and_boolean_cases(kind, values, expected):
    assert tuple(is_active(kind, D("20"), value) for value in values) == expected


def test_tv3_t31_missing_price_refuses_a_numeric_threshold_value():
    with pytest.raises(AlertInputError):
        is_active("missing_price", D("20"), "20")



@pytest.fixture
def cli_schema(db_session, monkeypatch):
    monkeypatch.setattr(worker, "session_factory_for", lambda _url: sessionmaker(bind=db_session.get_bind()))


@pytest.mark.postgres
def test_tv3_t31_match_cli_rerun_does_not_duplicate_orders(world, db_session, cli_schema, capsys):
    _place_fixture_orders(world)
    args = ["match-paper-orders", "--as-of", "2026-11-13"]
    assert cli.main(args) == 0
    first = json.loads(capsys.readouterr().out)
    rows = [len(_paper_rows(db_session, world["people"][key]["portfolio_id"])) for key in ("A", "B", "C")]
    assert rows == [3, 3, 4]
    assert cli.main(args) == 0
    second = json.loads(capsys.readouterr().out)
    assert first["status"] == second["status"] == "success"
    assert rows == [len(_paper_rows(db_session, world["people"][key]["portfolio_id"])) for key in ("A", "B", "C")]


@pytest.mark.postgres
def test_tv3_t31_alert_cli_rerun_does_not_duplicate_messages(owner, db_session, cli_schema, capsys, tmp_path):
    _, user_id = owner
    feed = _feed_file(_create_rules(db_session, user_id), tmp_path)
    for day in SESSIONS:
        args = ["evaluate-alerts", "--as-of", day.isoformat(), "--observations", str(feed)]
        assert cli.main(args) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "success"
    first = _events(db_session)
    assert len(first) == 9
    count = db_session.scalar(select(func.count()).select_from(Notification))
    assert count > 0
    for day in SESSIONS:
        assert cli.main(["evaluate-alerts", "--as-of", day.isoformat(), "--observations", str(feed)]) == 0
    assert _events(db_session) == first
    assert db_session.scalar(select(func.count()).select_from(Notification)) == count
