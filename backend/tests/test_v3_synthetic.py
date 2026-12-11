from datetime import date
from decimal import Decimal

from app.market_data.synthetic import generate_ohlcv, walk_closes, weekdays

D = Decimal


def test_same_input_gives_same_bar():
    assert generate_ohlcv("AAPL", date(2026, 1, 5), D("100")) == generate_ohlcv("AAPL", date(2026, 1, 5), D("100"))


def test_bar_is_consistent_for_usd_and_vnd():
    for symbol, close in (("AAPL", D("100")), ("MSA", D("10000"))):
        for n in range(1, 29):
            o, h, low, v = generate_ohlcv(symbol, date(2026, 2, n), close)
            assert 0 < low <= min(o, close) and h >= max(o, close) and v > 0


def test_weekdays_skip_weekends():
    assert weekdays(date(2026, 1, 9), date(2026, 1, 12)) == [date(2026, 1, 9), date(2026, 1, 12)]


def test_backward_walk_ends_near_anchor_and_stays_positive():
    days = weekdays(date(2022, 1, 3), date(2026, 10, 12))
    closes = walk_closes("AAPL", days, D("100"), backward=True)
    assert len(closes) == len(days) and min(closes) > 0 and abs(closes[-1] - D("100")) < D("3")


def test_tiny_positive_close_gives_positive_ohlc():
    for close in (D("0.001"), D("0.0005"), D("0.00000002")):
        o, h, low, v = generate_ohlcv("AAPL", date(2026, 10, 13), close)
        assert o > 0 and low > 0 and low <= min(o, close) and h >= max(o, close) and v > 0


MAX_PRICE = D("9999999999999999.99999999")  # trần NUMERIC(24, 8)


def test_bar_at_column_limit_stays_within_numeric_range():
    o, h, low, v = generate_ohlcv("AAPL", date(2026, 10, 13), MAX_PRICE)
    assert all(0 < p <= MAX_PRICE for p in (o, h, low)) and v > 0
    assert low <= min(o, MAX_PRICE) and h >= max(o, MAX_PRICE)


def test_walk_at_column_limit_stays_within_numeric_range():
    days = weekdays(date(2026, 10, 12), date(2026, 10, 30))
    closes = walk_closes("AAPL", days, MAX_PRICE, backward=False)
    assert all(0 < c <= MAX_PRICE for c in closes)
