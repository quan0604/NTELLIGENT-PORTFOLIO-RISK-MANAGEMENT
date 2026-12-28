"""Unit tests for multi-symbol Twelve Data Free live feed support."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from pydantic import SecretStr

from app.core.config import Settings
from app.feed.runner import FeedRunner, Registered
from app.feed.twelvedata_fx import TWELVEDATA_MAX_FREE_WS_SYMBOLS, TWELVEDATA_SYMBOL_MAP


def test_effective_twelvedata_symbols_defaults_and_backward_compat():
    default_s = Settings(eurusd_live=False, twelvedata_live_symbols="")
    assert default_s.effective_twelvedata_symbols() == ()

    legacy_s = Settings(eurusd_live=True, twelvedata_live_symbols="")
    assert legacy_s.effective_twelvedata_symbols() == ("EURUSD",)


def test_effective_twelvedata_symbols_normalizes_filters_and_caps_at_free_limit():
    mixed = Settings(
        eurusd_live=False,
        twelvedata_live_symbols=" eurusd , USDJPY, SPX, BTCUSDT, eurusd, gbpUSD ",
    )
    assert mixed.effective_twelvedata_symbols() == ("EURUSD", "USDJPY", "GBPUSD")

    with_legacy = Settings(eurusd_live=True, twelvedata_live_symbols="USDJPY,GBPUSD")
    assert with_legacy.effective_twelvedata_symbols() == ("EURUSD", "USDJPY", "GBPUSD")

    all_nine = ",".join(TWELVEDATA_SYMBOL_MAP.keys())
    capped = Settings(eurusd_live=False, twelvedata_live_symbols=all_nine)
    assert len(capped.effective_twelvedata_symbols()) == TWELVEDATA_MAX_FREE_WS_SYMBOLS == 8


def _make_stub_runner(
    *,
    symbols: str = "EURUSD,USDJPY,SPY",
    fx_rest_get=None,
    fx_reconcile_seconds: float = 600.0,
) -> FeedRunner:
    settings = Settings(
        feed_mode="live",
        eurusd_live=False,
        twelvedata_live_symbols=symbols,
        twelve_data_fx_api_key=SecretStr("demo-key"),
    )
    now = datetime(2026, 12, 28, 13, 0, 0, tzinfo=UTC)
    fake_db = MagicMock()
    fake_factory = MagicMock()
    fake_factory.return_value.__enter__.return_value = fake_db
    fake_factory.return_value.__exit__.return_value = False

    runner = FeedRunner(
        settings,
        fake_factory,
        clock=lambda: now,
        fx_rest_get=fx_rest_get,
        fx_reconcile_seconds=fx_reconcile_seconds,
        fx_rest_stagger_seconds=0.0,
    )
    runner._prepared = True
    for idx, sym in enumerate(settings.effective_twelvedata_symbols(), start=1):
        td_sym = TWELVEDATA_SYMBOL_MAP[sym]
        reg = Registered(idx, sym, "simulated", None)
        runner._registry[sym] = reg
        runner._by_source[("twelvedata", td_sym)] = reg
    return runner


def test_runner_subscribe_payload_and_reconcile_scaling():
    runner = _make_stub_runner(symbols="EURUSD,USDJPY,SPY")
    assert runner._fx_subscribe_payload() == {
        "action": "subscribe",
        "params": {"symbols": "EUR/USD,USD/JPY,SPY"},
    }
    assert runner._effective_fx_reconcile_seconds() == 600.0

    runner8 = _make_stub_runner(symbols="EURUSD,USDJPY,GBPUSD,AUDUSD,SPY,AAPL,NVDA,TSLA")
    assert runner8._effective_fx_reconcile_seconds() >= 1440.0


def test_runner_isolates_candle_builders_across_interleaved_symbols():
    runner = _make_stub_runner(symbols="EURUSD,USDJPY")
    upserted: list[tuple[int, Decimal, Decimal]] = []

    def fake_upsert(db, instrument_id, interval, bar, *, source, final, replace_final=False):
        upserted.append((instrument_id, bar.low, bar.high))

    with (
        patch("app.feed.runner.upsert_candle", side_effect=fake_upsert),
        patch("app.feed.runner.write_quote", return_value=True),
        patch.object(runner, "_publish"),
    ):
        assert runner.handle_twelvedata_message(
            json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1798462800, "price": 1.0850})
        )
        assert runner.handle_twelvedata_message(
            json.dumps({"event": "price", "symbol": "USD/JPY", "timestamp": 1798462800, "price": 155.20})
        )
        assert runner.handle_twelvedata_message(
            json.dumps({"event": "price", "symbol": "EUR/USD", "timestamp": 1798462800, "price": 1.0860})
        )

    eur_bars = [(lo, hi) for iid, lo, hi in upserted if iid == 1]
    jpy_bars = [(lo, hi) for iid, lo, hi in upserted if iid == 2]
    assert eur_bars[-1] == (Decimal("1.0850"), Decimal("1.0860"))
    assert jpy_bars[-1] == (Decimal("155.20"), Decimal("155.20"))


def test_runner_backfill_continues_when_one_symbol_fails():
    requested_urls: list[str] = []

    def fake_rest_get(url: str, headers: dict[str, str]) -> str:
        requested_urls.append(url)
        if "EUR%2FUSD" in url:
            return json.dumps({"status": "error", "message": "temporary"})
        return json.dumps(
            {
                "status": "ok",
                "values": [
                    {
                        "datetime": "2026-12-28 12:55:00",
                        "open": "155.10",
                        "high": "155.30",
                        "low": "155.00",
                        "close": "155.25",
                    }
                ],
            }
        )

    runner = _make_stub_runner(symbols="EURUSD,USDJPY", fx_rest_get=fake_rest_get)
    written_ids: list[int] = []

    def fake_upsert(db, instrument_id, interval, bar, *, source, final, replace_final=False):
        written_ids.append(instrument_id)

    with (
        patch("app.feed.runner.upsert_candle", side_effect=fake_upsert),
        patch.object(runner, "_fx_latest_final_open_time", return_value=None),
        patch.object(runner, "_fx_history_needs_bootstrap", return_value=False),
        patch.object(runner, "_publish"),
    ):
        total = asyncio.run(runner.backfill_twelvedata_async(600.0))

    assert len(requested_urls) == 2
    assert total == 1
    assert written_ids == [2]


def test_instruments_policy_supports_multi_symbol_twelvedata():
    from types import SimpleNamespace
    from app.services.instruments import (
        effective_source_policy,
        is_twelvedata_live_symbol,
        stored_interval_for_instrument,
    )

    live_syms = frozenset({"EURUSD", "USDJPY", "SPY"})
    usdjpy = SimpleNamespace(symbol="USDJPY", source="simulated")
    spx = SimpleNamespace(symbol="SPX", source="simulated")
    eurusd = SimpleNamespace(symbol="EURUSD", source="simulated")

    assert is_twelvedata_live_symbol("USDJPY", twelvedata_live_symbols=live_syms) is True
    assert is_twelvedata_live_symbol("SPX", twelvedata_live_symbols=live_syms) is False
    assert is_twelvedata_live_symbol("EURUSD", eurusd_live=True) is True

    assert effective_source_policy(usdjpy, eurusd_live=False, twelvedata_live_symbols=live_syms) == ("twelvedata", False)
    assert stored_interval_for_instrument(usdjpy, "1h", eurusd_live=False, twelvedata_live_symbols=live_syms) == "1m"

    assert effective_source_policy(spx, eurusd_live=False, twelvedata_live_symbols=live_syms) == ("simulated", True)
    assert stored_interval_for_instrument(spx, "1h", eurusd_live=False, twelvedata_live_symbols=live_syms) == "1h"

    assert effective_source_policy(eurusd, eurusd_live=True) == ("twelvedata", False)
    assert stored_interval_for_instrument(eurusd, "1h", eurusd_live=True) == "1m"
