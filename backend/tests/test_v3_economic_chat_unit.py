from datetime import UTC, datetime

from app.schemas.economic import EconomicEventListOut, EconomicEventOut
from app.services.economic_chat import calendar_answer, calendar_query


def test_today_uses_vietnam_day_and_confirmed_actual():
    query = calendar_query("Hôm nay có tin gì?", datetime(2026, 12, 28, 18, tzinfo=UTC))
    assert query is not None
    items = [
        EconomicEventOut(
            id=str(i), release_at=at, country="US", title=title, importance=3,
            unit="%", previous="1", forecast="2", actual=actual, released=status == "released",
            surprise=None, is_simulated=False, status=status,
        )
        for i, (at, title, actual, status) in enumerate([
            ("2026-12-28T16:59:00Z", "Yesterday", "3", "released"),
            ("2026-12-28T17:00:00Z", "CPI", "2.5", "released"),
            ("2026-12-28T17:05:00Z", "PCE", "999", "awaiting_release"),
        ])
    ]
    answer = calendar_answer(query, EconomicEventListOut(items=items, freshness="fresh"))
    assert "Yesterday" not in answer
    assert "00:00 29/12/2026" in answer
    assert "2.5%" in answer
    assert "Đang chờ công bố" in answer
    assert "999" not in answer


def test_empty_stale_calendar_cannot_claim_no_events():
    query = calendar_query("Lịch kinh tế Mỹ ngày mai", datetime(2026, 12, 28, tzinfo=UTC))
    assert query is not None
    answer = calendar_answer(query, EconomicEventListOut(items=[], freshness="stale"))
    assert "chưa thể xác nhận" in answer
    assert "Không có sự kiện" not in answer
