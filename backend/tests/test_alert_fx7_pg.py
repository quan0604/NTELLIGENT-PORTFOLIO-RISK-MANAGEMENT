"""V2B3 · FX-7 trên PostgreSQL: đánh giá cảnh báo qua service `evaluate_alerts`, chống gửi lặp và chạy lại an toàn.

Quy tắc được tạo trong DB rồi ánh xạ id fixture sang id thật. Quan sát đi qua `load_simulated_feed` (đánh dấu
mô phỏng). Đáp án: 9 sự kiện kích hoạt và 2 bị chặn (một trùng dedupe_key, một do thời gian nghỉ). Quy tắc có kênh
email không có SMTP cấu hình nên ghi `delivery = email_failed` và không ghi thông báo trong ứng dụng cho kênh đó.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import AlertRule
from app.services import alert_evaluation
from app.services.markets import seed_market_demo
from tests.conftest import PASSWORD_A, START
from tests.helpers import register_and_login

pytestmark = pytest.mark.postgres

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures"
FX7 = json.loads((FIXTURES / "fx7_alerts.json").read_text(encoding="utf-8"))
SESSIONS = [date.fromisoformat(day) for day in FX7["sessions"]]
EMAIL_RULES = {"M-YES", "S-FAIL"}
NOW = datetime(2026, 11, 4, 18, 0, tzinfo=UTC)
SMTP_OFF = ""


def _user_email(prefix: str) -> str:
    return f"{prefix}@example.com"


@pytest.fixture
def owner(new_client: Callable[..., TestClient], db_session: Session) -> tuple[str, str]:
    seed_market_demo(db_session, now=START)
    email = _user_email("fx7.owner")
    client = new_client()
    register_and_login(client, email, PASSWORD_A)
    user_id = str(db_session.execute(text("SELECT id FROM users WHERE email = :e"), {"e": email}).scalar_one())
    return email, user_id


def _create_rules(db: Session, user_id: str) -> dict[str, int]:
    ids: dict[str, int] = {}
    for rule in FX7["rules"]:
        channels = ["in_app", "email"] if rule["id"] in EMAIL_RULES else ["in_app"]
        row = AlertRule(
            user_id=user_id,
            kind=rule["kind"],
            threshold=Decimal(rule["threshold"]),
            channels=channels,
            is_active=True,
            cooldown_hours=FX7["cooldown_hours"],
            armed=True,
            last_fired_on=None,
        )
        db.add(row)
        db.flush()
        ids[rule["id"]] = row.id
    db.commit()
    return ids


def _feed_file(ids: dict[str, int], tmp_path: Path, *, rule_map: dict[str, int] | None = None) -> Path:
    rows = [
        {"rule_id": (rule_map or ids)[item["rule_id"]], "date": item["date"], "value": item["value"]}
        for item in FX7["observations"]
    ]
    path = tmp_path / "fx7_observations.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def _run_day(db: Session, day: date, feed: list[alert_evaluation.FeedRow]) -> dict[str, Any]:
    return alert_evaluation.evaluate_alerts(
        db, as_of=day, now=NOW, feed=feed, smtp_url=SMTP_OFF, smtp_from="iprm-demo@localhost"
    )


def _events(db: Session) -> list[Any]:
    return db.execute(
        text(
            "SELECT e.dedupe_key, e.status, e.delivery FROM alert_events e"
            " JOIN alert_rules r ON r.id = e.rule_id ORDER BY e.id"
        )
    ).all()


def test_fx7_fires_nine_and_suppresses_two_across_the_three_sessions(
    owner: tuple[str, str], db_session: Session, tmp_path: Path
) -> None:
    _email, user_id = owner
    ids = _create_rules(db_session, user_id)
    feed = alert_evaluation.load_simulated_feed(_feed_file(ids, tmp_path))

    summaries = [_run_day(db_session, day, feed) for day in SESSIONS]

    assert sum(s["fired"] for s in summaries) == 9
    assert sum(s["suppressed"] for s in summaries) == 2
    assert summaries[0]["suppressed_reasons"] == {"duplicate_dedupe_key": 1}
    assert summaries[1]["suppressed_reasons"] == {"cooldown": 1}
    assert all(s["is_simulated"] for s in summaries)

    events = _events(db_session)
    assert len(events) == 9
    keys = {key for key, _status, _delivery in events}
    rule_of = {value: key for key, value in ids.items()}
    expected_keys = {
        f"{ids['W-OVER']}:2026-11-02",
        f"{ids['DD-EQ']}:2026-11-02",
        f"{ids['DD-OVER']}:2026-11-02",
        f"{ids['P-EQ']}:2026-11-02",
        f"{ids['P-OVER']}:2026-11-02",
        f"{ids['M-YES']}:2026-11-02",
        f"{ids['S-PART']}:2026-11-02",
        f"{ids['S-FAIL']}:2026-11-02",
        f"{ids['W-OVER']}:2026-11-04",
    }
    assert keys == expected_keys, rule_of


def test_email_channel_records_email_failed_and_in_app_rules_are_sent(
    owner: tuple[str, str], db_session: Session, tmp_path: Path
) -> None:
    _email, user_id = owner
    ids = _create_rules(db_session, user_id)
    feed = alert_evaluation.load_simulated_feed(_feed_file(ids, tmp_path))
    for day in SESSIONS:
        _run_day(db_session, day, feed)

    by_key = {key: (status, delivery) for key, status, delivery in _events(db_session)}
    assert by_key[f"{ids['M-YES']}:2026-11-02"] == ("fired", "email_failed")
    assert by_key[f"{ids['S-FAIL']}:2026-11-02"] == ("fired", "email_failed")
    assert by_key[f"{ids['W-OVER']}:2026-11-02"] == ("sent", "in_app")
    # Mỗi sự kiện có kênh in_app đều có một thông báo, kể cả khi email lỗi (M-YES và S-FAIL có cả hai kênh).
    assert _notification_count(db_session, user_id) == 9


def test_rerunning_the_same_sessions_writes_no_new_events_or_notifications(
    owner: tuple[str, str], db_session: Session, tmp_path: Path
) -> None:
    _email, user_id = owner
    ids = _create_rules(db_session, user_id)
    feed = alert_evaluation.load_simulated_feed(_feed_file(ids, tmp_path))
    for day in SESSIONS:
        _run_day(db_session, day, feed)
    before = (len(_events(db_session)), _notification_count(db_session, user_id))

    reruns = [_run_day(db_session, day, feed) for day in SESSIONS]

    assert sum(s["fired"] for s in reruns) == 0
    assert (len(_events(db_session)), _notification_count(db_session, user_id)) == before


def _notification_count(db: Session, user_id: str) -> int:
    return int(db.execute(
        text("SELECT count(*) FROM notifications WHERE user_id = CAST(:u AS uuid)"), {"u": user_id}
    ).scalar_one())


def test_concurrent_evaluations_do_not_duplicate_events(
    owner: tuple[str, str], db_session: Session, pg_schema: tuple[Engine, str], tmp_path: Path
) -> None:
    _email, user_id = owner
    ids = _create_rules(db_session, user_id)
    feed_path = _feed_file(ids, tmp_path)
    feed = alert_evaluation.load_simulated_feed(feed_path)
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    results: list[dict[str, Any]] = []
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            with factory() as session:
                results.append(_run_day(session, SESSIONS[0], feed))
        except BaseException as exc:  # noqa: BLE001 - kiểm tra mọi lỗi luồng
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert sum(r["fired"] for r in results) == 8
    day_one = [key for key, _status, _delivery in _events(db_session)]
    assert len(day_one) == len(set(day_one)) == 8
    assert _notification_count(db_session, user_id) == 8


def test_feed_rows_for_unknown_rules_are_ignored(
    owner: tuple[str, str], db_session: Session, tmp_path: Path
) -> None:
    _email, user_id = owner
    _create_rules(db_session, user_id)
    path = tmp_path / "unknown.json"
    path.write_text(json.dumps([{"rule_id": 999_999, "date": "2026-11-02", "value": "true"}]), encoding="utf-8")
    feed = alert_evaluation.load_simulated_feed(path)
    summary = _run_day(db_session, SESSIONS[0], feed)
    assert summary["evaluated"] == 0
    assert summary["fired"] == 0
    assert _events(db_session) == []


def test_alert_events_hold_one_row_per_dedupe_key(
    owner: tuple[str, str], db_session: Session, tmp_path: Path
) -> None:
    _email, user_id = owner
    ids = _create_rules(db_session, user_id)
    feed = alert_evaluation.load_simulated_feed(_feed_file(ids, tmp_path))
    for day in SESSIONS:
        _run_day(db_session, day, feed)
    total, distinct = db_session.execute(
        text("SELECT count(*), count(DISTINCT dedupe_key) FROM alert_events")
    ).one()
    assert total == distinct == 9
    assert db_session.scalar(text("SELECT count(*) FROM alert_events")) == 9
