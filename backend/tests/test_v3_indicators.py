from datetime import date, timedelta
from decimal import Decimal as D

from app.analytics.bars import Bar
from app.analytics.indicators import label_for, momentum, rsi, sma, technical_summary

UP = [D(i) for i in range(1, 31)]


def test_sma():
    assert sma([D(1), D(2), D(3), D(4), D(5)], 5) == D(3)
    assert sma([D(1), D(2)], 5) is None


def test_rsi_extremes_flat_and_too_short():
    assert rsi(UP) == D(100)
    assert rsi(list(reversed(UP))) == D(0)
    assert rsi([D(5)] * 20) == D(50)
    assert rsi(UP[:14]) is None


def test_momentum():
    assert momentum([D(i) for i in range(1, 12)], 10) == D(10)


def test_labels():
    assert label_for(4, 9, 13) == "Nghiêng giảm"
    assert label_for(14, 0, 0) == "Tăng mạnh"
    assert label_for(0, 14, 0) == "Trung tính"
    assert label_for(0, 0, 14) == "Giảm mạnh"
    assert label_for(1, 0, 1) is None


def test_short_history_has_no_label_and_does_not_crash():
    result = technical_summary([Bar(date(2026, 1, d), None, None, None, D(d), None) for d in (1, 2)])
    assert result.overall.label is None and result.up_volume_share is None and len(result.indicators) == 14
    assert technical_summary([]).overall.label is None


def test_steadily_rising_series_votes_up():
    bars = [
        Bar(date(2025, 1, 1) + timedelta(days=i), D(100 + i) - D("0.5"), D(101 + i), D(99 + i), D(100 + i), 1000)
        for i in range(260)
    ]
    result = technical_summary(bars)
    assert all(item.vote is not None for item in result.indicators)
    assert result.overall.label == "Tăng mạnh" and result.up_volume_share == D("100.0")
