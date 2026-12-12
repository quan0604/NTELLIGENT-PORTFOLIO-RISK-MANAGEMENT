"""V3 Task 13 trên PostgreSQL: cảnh báo theo chỉ báo (giá so với SMA 20/50/200, RSI 14).

- Quy tắc: phạm vi theo mã, cửa sổ SMA chỉ 20, 50 hoặc 200, ngưỡng RSI 0–100 khi tạo và khi sửa.
- Đánh giá: cần giá đúng phiên đánh giá, chỉ dùng dữ liệu đến hết as_of, thiếu lịch sử thì bỏ qua; so sánh nghiêm ngặt.
- Thông báo: câu tiếng Việt có mã, ngày và giá trị; một phiên chỉ tạo một cảnh báo; loại cũ giữ nguyên câu cũ.
- Migration: downgrade 0013 xóa đúng quy tắc loại mới và lịch sử của chúng; quy tắc cũ và lịch sử cũ còn nguyên.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal as D
from typing import Any

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.analytics import indicators
from app.analytics.alert_eval import is_active
from app.db.models import AlertEvent, AlertRule, Asset, Notification, PriceHistory, User
from app.market_data.synthetic import seed_market_history
from app.services import alert_evaluation
from app.services.alert_evaluation import FeedRow, evaluate_alerts
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login
from tests.test_migration_0006_v1_data_pg import (  # noqa: F401 - schema_engine là fixture của file gốc
    _downgrade,
    _migrate,
    _seed_v1,
    schema_engine,
)

pytestmark = pytest.mark.postgres

BASE = "0007_imports_watch_benchmarks"
PREVIOUS = "0012_economic_events"
REVISION_0013 = "0013_alert_indicator_kinds"
EMAIL = "v3.alerts@example.com"


def test_indicator_conditions():
    assert is_active("price_below_sma", D("0"), "-0.50") is True
    assert is_active("price_above_sma", D("0"), "-0.50") is False
    assert is_active("rsi_above", D("70"), "70") is False
    assert is_active("rsi_above", D("70"), "70.01") is True
    assert is_active("rsi_below", D("30"), "29.99") is True


def test_indicator_conditions_are_strict_at_the_boundary():
    assert is_active("price_above_sma", D("0"), "0.00") is False
    assert is_active("price_below_sma", D("0"), "0.00") is False
    assert is_active("rsi_above", D("70"), "70.00") is False
    assert is_active("rsi_below", D("30"), "30.00") is False
    assert is_active("rsi_below", D("30"), "30.01") is False


@pytest.fixture
def msa(db_session: Session) -> str:
    seed_market_demo(db_session, now=START)
    seed_market_history(db_session, start=date(2025, 1, 6))
    db_session.commit()
    return str(db_session.scalar(select(Asset.id).where(Asset.symbol == "MSA")))


@pytest.fixture
def user(new_client):
    client = new_client()
    return client, register_and_login(client, EMAIL, PASSWORD_A)


def create(client, token, **body):
    payload = {"channels": ["in_app"], "enabled": True, "cooldown_hours": 24, **body}
    return client.post("/api/v1/alert-rules", json=payload, headers=csrf_headers(token))


def _latest(db: Session, asset_id: int) -> date:
    return db.scalar(select(func.max(PriceHistory.session_date)).where(PriceHistory.asset_id == asset_id))


def _closes(db: Session, asset_id: int, upto: date | None = None) -> list[D]:
    query = select(PriceHistory.close).where(PriceHistory.asset_id == asset_id).order_by(PriceHistory.session_date)
    if upto is not None:
        query = query.where(PriceHistory.session_date <= upto)
    return list(db.scalars(query))


def _evaluate(db: Session, as_of: date) -> dict[str, Any]:
    return evaluate_alerts(db, as_of=as_of, now=START, feed=None, smtp_url="", smtp_from="qa@example.com")


def test_sma_rule_needs_asset_and_supported_window(user, msa):
    client, token = user
    assert create(client, token, kind="price_below_sma", threshold="0", window_days=200).status_code == 422
    assert create(client, token, kind="price_below_sma", threshold="0", window_days=33, asset_id=msa).status_code == 422
    assert create(client, token, kind="price_below_sma", threshold="0", asset_id=msa).status_code == 422
    created = create(client, token, kind="price_below_sma", threshold="0", window_days=200, asset_id=msa)
    assert created.status_code == 201, created.text
    assert created.json()["window_days"] == 200


def test_sma_windows_20_50_200_are_accepted(user, msa):
    client, token = user
    for window in (20, 50, 200):
        created = create(client, token, kind="price_above_sma", threshold="0", window_days=window, asset_id=msa)
        assert created.status_code == 201, created.text
        assert created.json()["window_days"] == window


def test_price_change_unknown_asset_returns_404_before_window_check(user, db_session):
    """Hồi quy: mã không tồn tại trả 404 not_found dù window_days sai, như trước Task 13 (kiểm phạm vi trước)."""
    client, token = user
    missing_id = 999999999
    assert db_session.scalar(select(Asset.id).where(Asset.id == missing_id)) is None
    response = create(client, token, kind="price_change", threshold="5", window_days=0, asset_id=str(missing_id))
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "not_found"


def test_price_change_known_asset_window_zero_is_rejected(user, msa):
    """Đối chứng: mã tồn tại thì window_days 0 bị từ chối 422 với chi tiết window_days/out_of_range."""
    client, token = user
    response = create(client, token, kind="price_change", threshold="5", window_days=0, asset_id=msa)
    assert response.status_code == 422, response.text
    detail = response.json()["error"]["details"][0]
    assert (detail["field"], detail["code"]) == ("window_days", "out_of_range")


def test_rsi_threshold_range(user, msa):
    client, token = user
    assert create(client, token, kind="rsi_above", threshold="101", asset_id=msa).status_code == 422
    assert create(client, token, kind="rsi_above", threshold="70", asset_id=msa).status_code == 201


def test_rsi_threshold_is_checked_on_update(user, msa):
    client, token = user
    created = create(client, token, kind="rsi_below", threshold="30", asset_id=msa)
    assert created.status_code == 201, created.text
    rule_id = created.json()["id"]
    too_high = client.patch(f"/api/v1/alert-rules/{rule_id}", json={"threshold": "100.01"}, headers=csrf_headers(token))
    assert too_high.status_code == 422
    at_limit = client.patch(f"/api/v1/alert-rules/{rule_id}", json={"threshold": "100"}, headers=csrf_headers(token))
    assert at_limit.status_code == 200, at_limit.text


def test_indicator_rules_are_scoped_to_one_asset(user, msa):
    client, token = user
    portfolio = client.post(
        "/api/v1/portfolios", json={"name": "V3 chỉ báo", "base_currency": "VND"}, headers=csrf_headers(token)
    )
    assert portfolio.status_code == 201, portfolio.text
    portfolio_id = portfolio.json()["id"]
    missing_asset = create(client, token, kind="rsi_above", threshold="70")
    assert missing_asset.status_code == 422
    assert "scope_required" in missing_asset.text
    with_portfolio = create(client, token, kind="rsi_above", threshold="70", asset_id=msa, portfolio_id=portfolio_id)
    assert with_portfolio.status_code == 422
    assert "scope_required" in with_portfolio.text


def test_fires_once_per_session_with_vietnamese_message(user, msa, db_session):
    client, token = user
    assert create(client, token, kind="rsi_above", threshold="0", asset_id=msa).status_code == 201
    latest = _latest(db_session, int(msa))
    for _ in range(2):
        _evaluate(db_session, latest)
    notes = list(db_session.scalars(select(Notification)))
    assert len(notes) == 1
    event = db_session.scalars(select(AlertEvent)).one()
    assert event.status == "sent"
    value = format(event.observed_value.quantize(D("0.01")), "f")
    assert notes[0].body == f"RSI 14 của MSA là {value}, vượt mức 0 ngày {latest:%d/%m/%Y}."
    assert "rsi_above" not in notes[0].body


def test_sma_message_names_the_side_and_the_window(user, msa, db_session):
    client, token = user
    latest = _latest(db_session, int(msa))
    closes = _closes(db_session, int(msa))
    above = closes[-1] > indicators.sma(closes, 20)
    kind = "price_above_sma" if above else "price_below_sma"
    assert create(client, token, kind=kind, threshold="0", window_days=20, asset_id=msa).status_code == 201
    _evaluate(db_session, latest)
    notes = list(db_session.scalars(select(Notification)))
    assert len(notes) == 1
    side = "trên" if above else "dưới"
    pattern = rf"MSA đóng cửa {side} đường trung bình 20 phiên ngày {latest:%d/%m/%Y} \(cách đường -?\d+\.\d{{2}}%\)\."
    assert re.fullmatch(pattern, notes[0].body), notes[0].body


def test_value_uses_only_bars_up_to_as_of(user, msa, db_session):
    client, token = user
    assert create(client, token, kind="rsi_above", threshold="0", asset_id=msa).status_code == 201
    dates = list(db_session.scalars(
        select(PriceHistory.session_date).where(PriceHistory.asset_id == int(msa)).order_by(PriceHistory.session_date)
    ))
    earlier = dates[-6]
    _evaluate(db_session, earlier)
    event = db_session.scalars(select(AlertEvent).where(AlertEvent.session_date == earlier)).one()
    expected = indicators.rsi(_closes(db_session, int(msa), upto=earlier))
    assert expected is not None
    assert event.observed_value.quantize(D("0.01")) == expected.quantize(D("0.01"))
    later_data = indicators.rsi(_closes(db_session, int(msa)))
    assert later_data.quantize(D("0.01")) != expected.quantize(D("0.01")), "dữ liệu sau as_of phải làm đổi số"


def test_missing_bar_on_as_of_skips_the_rule(user, msa, db_session):
    client, token = user
    assert create(client, token, kind="rsi_above", threshold="0", asset_id=msa).status_code == 201
    latest = _latest(db_session, int(msa))
    db_session.execute(delete(PriceHistory).where(PriceHistory.asset_id == int(msa), PriceHistory.session_date == latest))
    db_session.commit()
    summary = _evaluate(db_session, latest)
    assert summary["skipped"] == 1
    assert db_session.scalars(select(AlertEvent)).all() == []


def test_insufficient_history_skips_the_rule(user, msa, db_session):
    client, token = user
    assert create(client, token, kind="rsi_above", threshold="0", asset_id=msa).status_code == 201
    assert create(client, token, kind="price_below_sma", threshold="0", window_days=20, asset_id=msa).status_code == 201
    dates = list(db_session.scalars(
        select(PriceHistory.session_date).where(PriceHistory.asset_id == int(msa)).order_by(PriceHistory.session_date)
    ))
    cutoff = dates[-10]
    db_session.execute(delete(PriceHistory).where(PriceHistory.asset_id == int(msa), PriceHistory.session_date < cutoff))
    db_session.commit()
    summary = _evaluate(db_session, dates[-1])
    assert summary["skipped"] == 2
    assert db_session.scalars(select(AlertEvent)).all() == []


def test_email_channel_sends_the_same_vietnamese_message(user, msa, db_session, monkeypatch):
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(alert_evaluation, "send_mail", lambda **kwargs: sent.append(kwargs))
    client, token = user
    assert create(client, token, kind="rsi_above", threshold="0", asset_id=msa, channels=["email"]).status_code == 201
    _evaluate(db_session, _latest(db_session, int(msa)))
    assert len(sent) == 1
    assert sent[0]["recipient"] == EMAIL
    assert sent[0]["subject"] == "Cảnh báo danh mục"
    assert sent[0]["body"].startswith("RSI 14 của MSA là ")
    event = db_session.scalars(select(AlertEvent)).one()
    assert (event.status, event.delivery) == ("sent", "email")
    assert db_session.scalars(select(Notification)).all() == []


def test_old_kind_keeps_its_message(user, msa, db_session):
    client, token = user
    user_id = db_session.scalar(select(User.id).where(User.email == EMAIL))
    rule = AlertRule(
        user_id=user_id, kind="sync_failed", threshold=D("0"), channels=["in_app"], is_active=True,
        cooldown_hours=24, armed=True, last_fired_on=None,
    )
    db_session.add(rule)
    db_session.flush()
    latest = _latest(db_session, int(msa))
    evaluate_alerts(
        db_session, as_of=latest, now=START, feed=[FeedRow(rule.id, latest, "failed")],
        smtp_url="", smtp_from="qa@example.com",
    )
    notes = list(db_session.scalars(select(Notification)))
    assert [note.body for note in notes] == [
        f"Quy tắc sync_failed kích hoạt ngày {latest.isoformat()} (giá trị failed)."
    ]


def _execute(engine: Any, sql: str, params: dict[str, Any] | None = None) -> None:
    with engine.begin() as conn:
        conn.execute(text(sql), params or {})


def _rows(engine: Any, sql: str) -> list[tuple[Any, ...]]:
    with engine.connect() as conn:
        return [tuple(row) for row in conn.execute(text(sql))]


def _revision(engine: Any) -> str:
    return _rows(engine, "SELECT version_num FROM alembic_version")[0][0]


def test_downgrade_0013_removes_only_new_kinds_and_their_history(schema_engine: Any) -> None:
    _migrate(schema_engine, BASE)
    seed = _seed_v1(schema_engine)
    user_id, aapl = seed["user_id"], seed["asset_ids"]["AAPL"]
    _migrate(schema_engine, REVISION_0013)
    assert _revision(schema_engine) == REVISION_0013
    _execute(
        schema_engine,
        "INSERT INTO alert_rules (user_id, asset_id, kind, threshold, channels)"
        " VALUES (:u, :a, 'price_change', 5, ARRAY['in_app']::text[])",
        {"u": user_id, "a": aapl},
    )
    _execute(
        schema_engine,
        "INSERT INTO alert_rules (user_id, asset_id, kind, threshold, window_days, channels)"
        " VALUES (:u, :a, 'price_below_sma', 0, 200, ARRAY['in_app']::text[])",
        {"u": user_id, "a": aapl},
    )
    _execute(
        schema_engine,
        "INSERT INTO alert_rules (user_id, asset_id, kind, threshold, channels)"
        " VALUES (:u, :a, 'rsi_above', 70, ARRAY['in_app']::text[])",
        {"u": user_id, "a": aapl},
    )
    old_id, sma_id, rsi_id = (row[0] for row in _rows(schema_engine, "SELECT id FROM alert_rules ORDER BY id"))
    for rule_id, key in ((old_id, "old"), (sma_id, "sma"), (rsi_id, "rsi")):
        _execute(
            schema_engine,
            "INSERT INTO alert_events (rule_id, session_date, observed_value, status, delivery, dedupe_key)"
            " VALUES (:r, '2026-10-23', 1, 'sent', 'in_app', :k)",
            {"r": rule_id, "k": f"{key}:2026-10-23"},
        )
    _execute(
        schema_engine,
        "INSERT INTO notifications (user_id, kind, title, body, created_at)"
        " VALUES (:u, 'alert', 'Cảnh báo danh mục', 'thông báo cũ', now())",
        {"u": user_id},
    )
    old_events = _rows(schema_engine, "SELECT rule_id, dedupe_key FROM alert_events WHERE rule_id = %d" % old_id)
    notes_before = _rows(schema_engine, "SELECT body FROM notifications ORDER BY id")

    _downgrade(schema_engine, PREVIOUS)
    assert _revision(schema_engine) == PREVIOUS
    assert _rows(schema_engine, "SELECT id, kind FROM alert_rules ORDER BY id") == [(old_id, "price_change")]
    assert _rows(schema_engine, "SELECT rule_id, dedupe_key FROM alert_events ORDER BY id") == old_events
    assert _rows(schema_engine, "SELECT body FROM notifications ORDER BY id") == notes_before

    _migrate(schema_engine, REVISION_0013)
    assert _revision(schema_engine) == REVISION_0013
    assert _rows(schema_engine, "SELECT id, kind FROM alert_rules ORDER BY id") == [(old_id, "price_change")]
    assert _rows(schema_engine, "SELECT rule_id, dedupe_key FROM alert_events ORDER BY id") == old_events
    _execute(
        schema_engine,
        "INSERT INTO alert_rules (user_id, asset_id, kind, threshold, channels)"
        " VALUES (:u, :a, 'rsi_below', 30, ARRAY['in_app']::text[])",
        {"u": user_id, "a": aapl},
    )
