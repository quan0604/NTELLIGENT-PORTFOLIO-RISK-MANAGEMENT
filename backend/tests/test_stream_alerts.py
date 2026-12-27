from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

from app.services.stream import StreamFrame, _alerts, _frame_chunks


def _fake_db(rows: list[tuple]) -> MagicMock:
    db = MagicMock()
    db.execute.return_value.all.return_value = rows
    return db


def test_stream_alerts_emits_only_new_alerts_since_open_and_deduplicates() -> None:
    t0 = datetime(2026, 12, 27, 8, 0, 0, tzinfo=UTC)
    t1 = t0 + timedelta(seconds=2)
    user_id = uuid.uuid4()

    alert_row = MagicMock()
    alert_row.id = 101
    alert_row.instrument_id = 1
    alert_row.target_price = Decimal("49200")
    alert_row.triggered_price = Decimal("49195.50")
    alert_row.triggered_at = t1
    alert_row.source = "binance_spot"
    alert_row.email_status = "pending"

    since: dict = {}
    # First poll establishes started_at = t0 with no newly triggered alerts.
    empty_db = _fake_db([])
    assert _alerts(empty_db, user_id=user_id, since=since, now=t0) == []
    assert since["alerts_started_at"] == t0

    # Second poll returns alert triggered at t1 >= t0.
    hit_db = _fake_db([(alert_row, "BTCUSDT", True)])
    first_emit = _alerts(hit_db, user_id=user_id, since=since, now=t1)
    assert len(first_emit) == 1
    assert first_emit[0]["id"] == 101
    assert first_emit[0]["symbol"] == "BTCUSDT"
    assert first_emit[0]["target_price"] == "49200"
    assert first_emit[0]["triggered_price"] == "49195.50"
    assert first_emit[0]["email_status"] == "pending"
    assert first_emit[0]["notify_in_app"] is True

    # Third poll with same row is deduplicated.
    assert _alerts(hit_db, user_id=user_id, since=since, now=t1 + timedelta(seconds=1)) == []

    chunks = _frame_chunks(StreamFrame(quotes=[], bars=[], status=None, alerts=first_emit))
    assert len(chunks) == 1
    assert chunks[0].startswith("event: alert\ndata: ")
    assert '"symbol":"BTCUSDT"' in chunks[0]
