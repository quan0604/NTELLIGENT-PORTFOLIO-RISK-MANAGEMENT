from datetime import date
from decimal import Decimal as D

from app.analytics.bars import Bar, normalize, performance, resample, shift_months


def close_only(day, close):
    return Bar(day, None, None, None, D(close), None)


def test_week_takes_first_open_max_high_min_low_last_close():
    [week] = resample(
        [Bar(date(2026, 1, 5), D(10), D(12), D(9), D(11), 100), Bar(date(2026, 1, 6), D(11), D(15), D(10), D(14), 200)],
        "week",
    )
    assert (week.open, week.high, week.low, week.close, week.volume) == (D(10), D(15), D(9), D(14), 300)


def test_normalize_widens_high_when_close_was_corrected():
    assert normalize(Bar(date(2026, 1, 5), D(10), D(12), D(9), D(13), 1)).high == D(13)


def test_close_only_rows_stay_null():
    for interval in ("day", "month"):
        assert resample([close_only(date(2026, 1, 5), 11)], interval)[0].open is None


def test_performance():
    assert performance([close_only(date(2026, 1, 5), 11)])["1Y"] is None
    two = [close_only(date(2026, 1, 2), 100), close_only(date(2026, 1, 12), 110)]
    assert performance(two)["1W"] == D("10.00")


def test_shift_months_clamps_to_month_end():
    assert shift_months(date(2026, 3, 31), 1) == date(2026, 2, 28)
