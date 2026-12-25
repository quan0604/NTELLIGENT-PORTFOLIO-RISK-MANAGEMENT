"""Tests for 24 standardized technical indicators, intraday 1m/5m/15m intervals,
performance_anchors, and the shared golden fixture (Task 1)."""

from __future__ import annotations

import json
import math
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import get_args

import pytest

from app.analytics.bars import Bar, performance, performance_anchors
from app.analytics.indicators import (
    MOVING_AVERAGE,
    OSCILLATOR,
    cci,
    technical_summary,
)
from app.api.v1.instruments import TechnicalsInterval as ApiTechnicalsInterval
from app.schemas.instruments import InstrumentStatsOut, InstrumentTechnicalsOut
from app.services.instrument_analysis import TechnicalsInterval as ServiceTechnicalsInterval

GOLDEN_PATH = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "fixtures-v3" / "technicals_golden.json"

EXPECTED_OSCILLATORS = [
    "rsi14",
    "stoch14",
    "cci20",
    "willr14",
    "ao",
    "momentum10",
    "macd",
    "stoch_rsi",
    "bbp13",
    "adx14",
]
EXPECTED_MOVING_AVERAGES = [
    "sma10",
    "ema10",
    "sma20",
    "ema20",
    "sma30",
    "ema30",
    "sma50",
    "ema50",
    "sma100",
    "ema100",
    "sma200",
    "ema200",
    "vwma20",
    "hma9",
]


def _make_trending_bars(count: int = 250, *, volume_base: int = 1000) -> list[Bar]:
    """Deterministic oscillating-uptrend series with realistic pullbacks."""
    start = date(2025, 1, 1)
    bars: list[Bar] = []
    for i in range(count):
        wave = Decimal(str(round(math.sin(i / 4.0) * 3.5 + math.cos(i / 9.0) * 2.0, 2)))
        base = Decimal("100") + Decimal(i) * Decimal("0.35") + wave
        o = base - Decimal("0.40")
        c = base + Decimal(str(round(math.sin(i / 2.5) * 1.2, 2)))
        h = max(o, c) + Decimal("1.10")
        l = min(o, c) - Decimal("0.95")
        v = 0 if volume_base == 0 else volume_base + (i % 17) * 85
        bars.append(Bar(start + timedelta(days=i), o, h, l, c, v))
    return bars


def _round2(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def test_24_indicators_structure_and_votes():
    bars = _make_trending_bars(250, volume_base=1000)
    summary = technical_summary(bars)

    assert len(summary.indicators) == 24
    oscs = [i for i in summary.indicators if i.group == OSCILLATOR]
    mas = [i for i in summary.indicators if i.group == MOVING_AVERAGE]
    assert [i.key for i in oscs] == EXPECTED_OSCILLATORS
    assert [i.key for i in mas] == EXPECTED_MOVING_AVERAGES
    assert all(i.value is not None and i.vote is not None for i in summary.indicators)
    assert summary.oscillators.up + summary.oscillators.neutral + summary.oscillators.down == 10
    assert summary.moving_averages.up + summary.moving_averages.neutral + summary.moving_averages.down == 14
    assert summary.overall.up + summary.overall.neutral + summary.overall.down == 24
    assert summary.overall.label in {"Giảm mạnh", "Nghiêng giảm", "Trung tính", "Nghiêng tăng", "Tăng mạnh"}


def test_cci20_thresholds_and_willr14_thresholds():
    # Steady uptrend produces strongly positive CCI (>= 50 -> up) and high Will%R (>= -40 -> up)
    up_bars = [
        Bar(date(2025, 1, 1) + timedelta(days=i), Decimal(100 + i), Decimal(102 + i), Decimal(99 + i), Decimal(101 + i), 1000)
        for i in range(60)
    ]
    up_summary = technical_summary(up_bars)
    by_key = {i.key: i for i in up_summary.indicators}
    assert by_key["cci20"].value is not None and by_key["cci20"].value >= 50
    assert by_key["cci20"].vote == "up"
    assert by_key["willr14"].value is not None and by_key["willr14"].value >= -40
    assert by_key["willr14"].vote == "up"

    # Steady downtrend produces strongly negative CCI (<= -50 -> down) and low Will%R (<= -60 -> down)
    dn_bars = [
        Bar(date(2025, 1, 1) + timedelta(days=i), Decimal(300 - i), Decimal(301 - i), Decimal(298 - i), Decimal(299 - i), 1000)
        for i in range(60)
    ]
    dn_summary = technical_summary(dn_bars)
    by_key_dn = {i.key: i for i in dn_summary.indicators}
    assert by_key_dn["cci20"].value is not None and by_key_dn["cci20"].value <= -50
    assert by_key_dn["cci20"].vote == "down"
    assert by_key_dn["willr14"].value is not None and by_key_dn["willr14"].value <= -60
    assert by_key_dn["willr14"].vote == "down"


def test_zero_volume_returns_null_vwma20_safely():
    bars = _make_trending_bars(250, volume_base=0)
    summary = technical_summary(bars)
    by_key = {i.key: i for i in summary.indicators}

    assert by_key["vwma20"].value is None
    assert by_key["vwma20"].vote is None
    assert summary.up_volume_share is None
    for key, ind in by_key.items():
        if key != "vwma20":
            assert ind.value is not None and ind.vote is not None
    assert summary.moving_averages.up + summary.moving_averages.neutral + summary.moving_averages.down == 13
    assert summary.overall.up + summary.overall.neutral + summary.overall.down == 23


def test_flat_bars_no_zero_division_or_nan():
    flat_bars = [
        Bar(date(2025, 1, 1) + timedelta(days=i), Decimal("1.1000"), Decimal("1.1000"), Decimal("1.1000"), Decimal("1.1000"), 100)
        for i in range(60)
    ]
    assert cci(flat_bars, 20) is None
    summary = technical_summary(flat_bars)
    by_key = {i.key: i for i in summary.indicators}
    assert by_key["cci20"].value is None
    assert by_key["cci20"].vote is None
    assert by_key["willr14"].value == Decimal("-50")
    assert by_key["stoch14"].value == Decimal("50")
    assert by_key["adx14"].value == Decimal("0")
    assert by_key["adx14"].vote == "neutral"
    assert by_key["stoch_rsi"].value == Decimal("50")


def test_short_history_returns_null_overall_label():
    bars = [
        Bar(date(2026, 1, 1), Decimal("10"), Decimal("11"), Decimal("9"), Decimal("10.5"), 100),
        Bar(date(2026, 1, 2), Decimal("10.5"), Decimal("12"), Decimal("10"), Decimal("11.5"), 120),
    ]
    summary = technical_summary(bars)
    assert len(summary.indicators) == 24
    assert summary.overall.label is None
    assert summary.oscillators.label is None
    assert summary.moving_averages.label is None


def test_performance_anchors_match_performance():
    bars = _make_trending_bars(400, volume_base=500)
    perf = performance(bars)
    anchors = performance_anchors(bars)
    last_close = bars[-1].close

    assert set(anchors.keys()) == {"1W", "1M", "3M", "6M", "YTD", "1Y"}
    for key, anchor in anchors.items():
        assert anchor is not None
        expected_pct = ((last_close / anchor - 1) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert perf[key] == expected_pct

    empty_anchors = performance_anchors([])
    assert empty_anchors == dict.fromkeys(("1W", "1M", "3M", "6M", "YTD", "1Y"))


def test_intraday_intervals_and_anchor_closes_schema():
    expected_intervals = ("1m", "5m", "15m", "hour", "4hour", "day", "week", "month")
    assert get_args(ApiTechnicalsInterval) == expected_intervals
    assert get_args(ServiceTechnicalsInterval) == expected_intervals
    assert get_args(InstrumentTechnicalsOut.model_fields["interval"].annotation) == expected_intervals

    stats_default = InstrumentStatsOut(
        instrument_id=1,
        symbol="EURUSD",
        day_low="1.0",
        day_high="1.1",
        low_52w="0.9",
        high_52w="1.2",
        volume="0",
        performance={"1w": None, "1m": None, "3m": None, "6m": None, "ytd": None, "1y": None},
        is_simulated=True,
    )
    assert stats_default.anchor_closes == {}


def test_golden_fixture_matches_technical_summary():
    assert GOLDEN_PATH.exists(), f"Missing golden fixture at {GOLDEN_PATH}"
    fixture = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    assert len(fixture["cases"]) == 2

    for case in fixture["cases"]:
        bars = [
            Bar(
                day=date(2025, 1, 1) + timedelta(days=idx),
                open=Decimal(b["o"]),
                high=Decimal(b["h"]),
                low=Decimal(b["l"]),
                close=Decimal(b["c"]),
                volume=int(b["v"]),
            )
            for idx, b in enumerate(case["bars"])
        ]
        summary = technical_summary(bars)
        expected = case["expected"]

        assert len(summary.indicators) == 24
        actual_indicators = [
            {
                "key": i.key,
                "label": i.label,
                "group": i.group,
                "value": _round2(i.value),
                "vote": i.vote,
            }
            for i in summary.indicators
        ]
        assert actual_indicators == expected["indicators"], f"Mismatch in case {case['name']}"
        assert {
            "up": summary.oscillators.up,
            "neutral": summary.oscillators.neutral,
            "down": summary.oscillators.down,
            "label": summary.oscillators.label,
        } == expected["oscillators"]
        assert {
            "up": summary.moving_averages.up,
            "neutral": summary.moving_averages.neutral,
            "down": summary.moving_averages.down,
            "label": summary.moving_averages.label,
        } == expected["moving_averages"]
        assert {
            "up": summary.overall.up,
            "neutral": summary.overall.neutral,
            "down": summary.overall.down,
            "label": summary.overall.label,
        } == expected["overall"]
        assert (None if summary.up_volume_share is None else str(summary.up_volume_share)) == expected["up_volume_share"]
