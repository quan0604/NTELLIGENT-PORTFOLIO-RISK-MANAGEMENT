from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

from app.services.stream import StreamFrame, _alerts, _frame_chunks


def _make_alert(alert_id: int, triggered_at: datetime, email_status: str = "pending") -> MagicMock:
    row = MagicMock()
    row.id = alert_id
    row.instrument_id = 1
    row.target_price = Decimal("49200")
    row.triggered_price = Decimal("49195.50")
    row.triggered_at = triggered_at
    row.source = "binance_spot"
    row.email_status = email_status
    return row


def test_stream_alerts_seeds_existing_ids_on_open_and_emits_only_new_without_clock_skew_loss() -> None:
    t0 = datetime(2026, 12, 27, 8, 0, 10, tzinfo=UTC)
    # Alert triggered 2 seconds earlier on Binance exchange clock (clock skew!)
    skewed_t = t0 - timedelta(seconds=2)
    user_id = uuid.uuid4()

    # Poll 1 (open): seeds existing triggered alert id=99 and returns []
    seed_db = MagicMock()
    seed_db.scalars.return_value.all.return_value = [99]
    since: dict = {}
    assert _alerts(seed_db, user_id=user_id, since=since, now=t0) == []
    assert since["seen_alert_ids"] == {99}

    # Poll 2: new alert id=101 arrives even though its exchange timestamp is slightly before t0
    new_alert = _make_alert(101, skewed_t, email_status="pending")
    poll_db = MagicMock()
    poll_db.execute.return_value.all.return_value = [(new_alert, "BTCUSDT", False)]
    first_emit = _alerts(poll_db, user_id=user_id, since=since, now=t0 + timedelta(seconds=1))
    assert len(first_emit) == 1
    assert first_emit[0]["id"] == 101
    assert first_emit[0]["symbol"] == "BTCUSDT"
    assert first_emit[0]["target_price"] == "49200"
    assert first_emit[0]["triggered_price"] == "49195.50"
    assert first_emit[0]["email_status"] == "pending"
    assert first_emit[0]["notify_in_app"] is False
    assert 101 in since["seen_alert_ids"]

    # Query on Poll 3 must include NOT IN seen_alert_ids (prevents >20 alert starvation)
    poll_db.execute.return_value.all.return_value = []
    assert _alerts(poll_db, user_id=user_id, since=since, now=t0 + timedelta(seconds=2)) == []
    compiled_sql = str(poll_db.execute.call_args[0][0])
    assert "NOT IN" in compiled_sql

    chunks = _frame_chunks(StreamFrame(quotes=[], bars=[], status=None, alerts=first_emit))
    assert len(chunks) == 1
    assert chunks[0].startswith("event: alert\ndata: ")
    assert '"notify_in_app":false' in chunks[0]
