"""Thử trước khi mua (v3): phần tính thuần, không đụng database.

Kiểm: lợi suất trên ngày chung, biến động theo tỷ trọng (tiền mặt có lợi suất 0), và điều kiện thiếu số phiên.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal as D

from app.analytics.what_if import aligned_returns, weighted_volatility

R = [D("0.01"), D("-0.01")] * 10


def test_two_identical_assets_have_the_volatility_of_one():
    one = weighted_volatility({"a": R}, {"a": D(1)})
    two = weighted_volatility({"a": R, "b": R}, {"a": D("0.5"), "b": D("0.5")})
    assert one == two and one > 0


def test_half_in_cash_halves_volatility():
    full = weighted_volatility({"a": R}, {"a": D(1)})
    half = weighted_volatility({"a": R}, {"a": D("0.5")})
    assert abs(half * 2 - full) <= D("0.01")


def test_too_few_returns_is_none_and_all_cash_is_zero():
    assert weighted_volatility({"a": [D("0.01")] * 19}, {"a": D(1)}) is None
    assert weighted_volatility({}, {}) == D("0.00")


def test_returns_use_only_common_days():
    start = date(2026, 1, 1)
    a = {start + timedelta(days=i): D(100 + i) for i in range(100)}
    b = {start + timedelta(days=i): D(50 + i) for i in range(0, 100, 2)}
    got = aligned_returns({"a": a, "b": b})
    assert len(got["a"]) == len(got["b"]) == 49
    assert len(aligned_returns({"a": a})["a"]) == 60 and aligned_returns({}) == {}
