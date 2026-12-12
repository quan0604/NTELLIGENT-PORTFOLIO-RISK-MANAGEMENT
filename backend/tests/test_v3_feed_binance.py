"""Phân tích thông điệp kline Binance và địa chỉ luồng (v3 Task 20). Không mạng, không cơ sở dữ liệu.

Hai tệp mẫu là thông điệp thật đã nhận từ luồng công khai (spot BTCUSDT, futures XAUUSDT, khung 1m/1h/1d).
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.feed.binance import (
    BASE_INTERVALS,
    KlineEvent,
    parse_kline_message,
    parse_rest_klines,
    stream_name,
    stream_url,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _messages(name: str) -> list[str]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))["messages"]


def _pick(messages: list[str], stream: str) -> str:
    for raw in messages:
        if json.loads(raw)["stream"] == stream:
            return raw
    raise AssertionError(f"thiếu thông điệp {stream}")


def _direct(raw: str) -> str:
    """Dạng không ghép: chỉ lấy phần `data` của thông điệp ghép."""
    return json.dumps(json.loads(raw)["data"])


SPOT = _messages("binance_kline_spot.json")
GOLD = _messages("binance_kline_gold.json")


def test_spot_combined_1m_message_gives_close_final_flag_and_epoch_seconds() -> None:
    raw = _pick(SPOT, "btcusdt@kline_1m")
    data = json.loads(raw)["data"]
    k = data["k"]

    event = parse_kline_message(raw)

    assert event is not None
    assert event.source_symbol == "BTCUSDT"
    assert event.interval == "1m"
    assert event.close == Decimal(k["c"])
    assert event.open == Decimal(k["o"])
    assert event.high == Decimal(k["h"])
    assert event.low == Decimal(k["l"])
    assert event.volume == Decimal(k["v"])
    assert event.is_final is False
    assert event.open_time == k["t"] // 1000
    assert event.event_time == data["E"]


def test_direct_payload_gives_the_same_event_as_combined_payload() -> None:
    raw = _pick(SPOT, "btcusdt@kline_1h")

    assert parse_kline_message(_direct(raw)) == parse_kline_message(raw)


def test_futures_gold_combined_message_maps_source_symbol_and_interval() -> None:
    raw = _pick(GOLD, "xauusdt@kline_1m")
    k = json.loads(raw)["data"]["k"]

    event = parse_kline_message(raw)

    assert event is not None
    assert event.source_symbol == "XAUUSDT"
    assert event.interval == "1m"
    assert event.close == Decimal(k["c"])


def test_spot_fixture_covers_the_three_base_intervals() -> None:
    intervals = {parse_kline_message(raw).interval for raw in SPOT if parse_kline_message(raw) is not None}  # type: ignore[union-attr]

    assert intervals == set(BASE_INTERVALS) == {"1m", "1h", "1d"}


def test_payloads_that_are_broken_or_not_klines_return_none_and_never_raise() -> None:
    good = json.loads(_pick(SPOT, "btcusdt@kline_1m"))
    bad_price = json.loads(json.dumps(good))
    bad_price["data"]["k"]["c"] = "0"
    not_decimal = json.loads(json.dumps(good))
    not_decimal["data"]["k"]["o"] = "abc"
    low_above_high = json.loads(json.dumps(good))
    low_above_high["data"]["k"]["l"] = "999999999"
    negative_volume = json.loads(json.dumps(good))
    negative_volume["data"]["k"]["v"] = "-1"
    other_interval = json.loads(json.dumps(good))
    other_interval["data"]["k"]["i"] = "5m"
    no_kline = {"stream": "btcusdt@trade", "data": {"e": "trade", "s": "BTCUSDT"}}
    no_k_field = {"stream": "btcusdt@kline_1m", "data": {"e": "kline", "s": "BTCUSDT"}}
    cases: list[Any] = [
        "",
        "{",
        "[]",
        "null",
        json.dumps(no_kline),
        json.dumps(no_k_field),
        json.dumps(bad_price),
        json.dumps(not_decimal),
        json.dumps(low_above_high),
        json.dumps(negative_volume),
        json.dumps(other_interval),
    ]

    for raw in cases:
        assert parse_kline_message(raw) is None, raw


def test_two_messages_in_the_same_second_keep_millisecond_event_order() -> None:
    raw = json.loads(_pick(SPOT, "btcusdt@kline_1m"))
    earlier = json.loads(json.dumps(raw))
    later = json.loads(json.dumps(raw))
    earlier["data"]["E"] = 1_797_062_560_041
    later["data"]["E"] = 1_797_062_560_999

    first = parse_kline_message(json.dumps(earlier))
    second = parse_kline_message(json.dumps(later))

    assert first is not None and second is not None
    assert second.event_time > first.event_time
    assert first.open_time == second.open_time


def test_stream_names_are_lowercase_and_joined_with_slash() -> None:
    assert stream_name("BTCUSDT", "1m") == "btcusdt@kline_1m"
    assert stream_url("wss://example.test/stream?streams=", ["BTCUSDT", "ETHUSDT"], ["1m"]) == (
        "wss://example.test/stream?streams=btcusdt@kline_1m/ethusdt@kline_1m"
    )


def test_stream_url_defaults_to_the_three_base_intervals() -> None:
    url = stream_url("wss://example.test/stream?streams=", ["xauusdt"])

    assert url == (
        "wss://example.test/stream?streams=xauusdt@kline_1m/xauusdt@kline_1h/xauusdt@kline_1d"
    )


def test_rest_klines_keep_only_closed_candles_and_skip_broken_rows() -> None:
    now_ms = 1_000_000_000_000
    payload = json.dumps(
        [
            [now_ms - 120_000, "1.0", "2.0", "0.5", "1.5", "10", now_ms - 60_001, "0", 1, "0", "0", "0"],
            [now_ms - 60_000, "1.5", "1.8", "1.4", "1.6", "4", now_ms + 5_000, "0", 1, "0", "0", "0"],
            ["broken"],
            [now_ms - 180_000, "x", "2.0", "0.5", "1.5", "10", now_ms - 120_001, "0", 1, "0", "0", "0"],
        ]
    )

    events = parse_rest_klines(payload, source_symbol="BTCUSDT", interval="1m", now_ms=now_ms)

    assert len(events) == 1
    assert events[0].is_final is True
    assert events[0].close == Decimal("1.5")
    assert events[0].open_time == (now_ms - 120_000) // 1000
