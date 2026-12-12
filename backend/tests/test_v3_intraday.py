"""Gộp khung giờ và nến đang hình thành (v3 Task 16). Thuần: không dùng cơ sở dữ liệu, giá cố định."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, getcontext

import pytest

from app.analytics.intraday import INTERVAL_SECONDS, merge_tick, resample_candles, source_interval
from app.market_data.intraday_synthetic import Candle


def _epoch(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> int:
    return int(datetime(year, month, day, hour, minute, tzinfo=UTC).timestamp())


def _candle(open_time: int, o: str, h: str, low: str, c: str, v: str) -> Candle:
    return Candle(
        open_time=open_time,
        open=Decimal(o),
        high=Decimal(h),
        low=Decimal(low),
        close=Decimal(c),
        volume=Decimal(v),
    )


def test_interval_seconds_lists_the_six_frames() -> None:
    assert INTERVAL_SECONDS == {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


@pytest.mark.parametrize(
    ("interval", "stored"),
    [("1m", "1m"), ("5m", "1m"), ("15m", "1m"), ("1h", "1h"), ("4h", "1h"), ("1d", "1d")],
)
def test_source_interval_maps_each_frame_to_the_stored_interval(interval: str, stored: str) -> None:
    assert source_interval(interval) == stored


def test_source_interval_rejects_a_frame_outside_the_six() -> None:
    with pytest.raises(ValueError):
        source_interval("7m")


def test_five_one_minute_candles_become_one_five_minute_candle() -> None:
    start = _epoch(2026, 12, 12, 12, 0)
    minutes = [
        _candle(start + 0 * 60, "100", "101", "99", "100.5", "1"),
        _candle(start + 1 * 60, "100.5", "102", "100", "101", "2"),
        _candle(start + 2 * 60, "101", "103", "100.5", "102", "3"),
        _candle(start + 3 * 60, "102", "102.5", "98", "100", "4"),
        _candle(start + 4 * 60, "100", "101", "99.5", "104.5", "5"),
    ]

    bars = resample_candles(minutes, INTERVAL_SECONDS["5m"])

    assert bars == [
        Candle(
            open_time=start,
            open=Decimal("100"),
            high=Decimal("103"),
            low=Decimal("98"),
            close=Decimal("104.5"),
            volume=Decimal("15"),
        )
    ]


def test_resample_splits_buckets_on_utc_boundaries() -> None:
    minutes = [
        _candle(_epoch(2026, 12, 12, 23, 58), "10", "11", "9", "10", "1"),
        _candle(_epoch(2026, 12, 12, 23, 59), "10", "12", "9", "11", "2"),
        _candle(_epoch(2026, 12, 13, 0, 0), "11", "13", "10", "12", "3"),
        _candle(_epoch(2026, 12, 13, 0, 1), "12", "12", "8", "9", "4"),
    ]

    bars = resample_candles(minutes, INTERVAL_SECONDS["5m"])

    assert [bar.open_time for bar in bars] == [_epoch(2026, 12, 12, 23, 55), _epoch(2026, 12, 13, 0, 0)]
    assert [bar.volume for bar in bars] == [Decimal("3"), Decimal("7")]
    assert bars[0].high == Decimal("12") and bars[0].close == Decimal("11")
    assert bars[1].low == Decimal("8") and bars[1].open == Decimal("11")


def test_four_hourly_candles_become_one_four_hour_candle() -> None:
    start = _epoch(2026, 12, 12, 8, 0)
    hours = [_candle(start + i * 3600, "50", str(60 + i), "40", "55", "1") for i in range(4)]

    bars = resample_candles(hours, INTERVAL_SECONDS["4h"])

    assert len(bars) == 1
    assert bars[0].open_time == start
    assert bars[0].high == Decimal("63")
    assert bars[0].volume == Decimal("4")


def test_resample_returns_bars_in_ascending_order() -> None:
    start = _epoch(2026, 12, 12, 12, 0)
    minutes = [_candle(start + i * 60, "1", "2", "1", "1", "1") for i in range(12)]

    open_times = [bar.open_time for bar in resample_candles(minutes, INTERVAL_SECONDS["5m"])]

    assert open_times == sorted(open_times)
    assert len(open_times) == 3


def test_merge_tick_starts_a_bar_when_there_is_none() -> None:
    bucket = _epoch(2026, 12, 12, 12, 0)

    bar = merge_tick(None, bucket, Decimal("100"), Decimal("2"))

    assert bar == Candle(
        open_time=bucket,
        open=Decimal("100"),
        high=Decimal("100"),
        low=Decimal("100"),
        close=Decimal("100"),
        volume=Decimal("2"),
    )


def test_merge_tick_inside_the_same_bucket_updates_high_low_close_and_volume() -> None:
    bucket = _epoch(2026, 12, 12, 12, 0)
    bar = Candle(bucket, Decimal("100"), Decimal("105"), Decimal("95"), Decimal("101"), Decimal("3"))

    up = merge_tick(bar, bucket, Decimal("110"), Decimal("1"))
    down = merge_tick(up, bucket, Decimal("90"), Decimal("2"))

    assert up == Candle(bucket, Decimal("100"), Decimal("110"), Decimal("95"), Decimal("110"), Decimal("4"))
    assert down == Candle(bucket, Decimal("100"), Decimal("110"), Decimal("90"), Decimal("90"), Decimal("6"))


def test_merge_tick_in_a_new_bucket_starts_a_fresh_bar() -> None:
    bucket = _epoch(2026, 12, 12, 12, 0)
    bar = Candle(bucket, Decimal("100"), Decimal("105"), Decimal("95"), Decimal("101"), Decimal("3"))

    fresh = merge_tick(bar, bucket + 300, Decimal("99"), Decimal("1"))

    assert fresh == Candle(bucket + 300, Decimal("99"), Decimal("99"), Decimal("99"), Decimal("99"), Decimal("1"))


# Khối lượng sát trần NUMERIC(28,8): 20 chữ số nguyên và 8 chữ số lẻ, tức 28 chữ số có nghĩa.
NEAR_CEILING_VOLUME = "99999999999999999999.99999999"


def test_resample_sums_near_ceiling_volumes_without_precision_loss() -> None:
    start = _epoch(2026, 12, 12, 12, 0)
    minutes = [_candle(start + i * 60, "1", "1", "1", "1", NEAR_CEILING_VOLUME) for i in range(5)]

    bars = resample_candles(minutes, INTERVAL_SECONDS["5m"])

    assert len(bars) == 1
    assert format(bars[0].volume, "f") == "499999999999999999999.99999995"
    assert bars[0].volume == Decimal("499999999999999999999.99999995")


def test_merge_tick_adds_near_ceiling_volume_without_precision_loss() -> None:
    bucket = _epoch(2026, 12, 12, 12, 0)
    bar = Candle(bucket, Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1"), Decimal(NEAR_CEILING_VOLUME))

    merged = merge_tick(bar, bucket, Decimal("1"), Decimal(NEAR_CEILING_VOLUME))

    assert format(merged.volume, "f") == "199999999999999999999.99999998"
    assert merged.volume == Decimal("199999999999999999999.99999998")


def test_volume_addition_leaves_the_global_decimal_context_unchanged() -> None:
    start = _epoch(2026, 12, 12, 12, 0)
    minutes = [_candle(start + i * 60, "1", "1", "1", "1", NEAR_CEILING_VOLUME) for i in range(2)]
    before = getcontext().prec

    resample_candles(minutes, INTERVAL_SECONDS["5m"])
    merge_tick(None, start, Decimal("1"), Decimal(NEAR_CEILING_VOLUME))

    assert getcontext().prec == before
