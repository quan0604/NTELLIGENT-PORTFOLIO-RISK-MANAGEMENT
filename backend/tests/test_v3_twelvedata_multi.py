"""Unit tests for multi-symbol Twelve Data Free live feed support."""

from __future__ import annotations

from app.core.config import Settings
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
