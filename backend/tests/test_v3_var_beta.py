from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.analytics.risk import beta, historical_var


def test_historical_var_requires_60_observations() -> None:
    returns = [Decimal("-0.01") * ((i % 5) + 1) for i in range(59)]
    assert historical_var(returns) is None


def test_historical_var_100_returns_hand_calculated() -> None:
    # 100 lợi suất tăng dần từ -0.050 đến +0.049 bước 0.001.
    # Quy tắc phân vị nội suy tuyến tính trên pos = (1 - 0.95) * (100 - 1) = 4.95:
    # ordered[4] = -0.046, ordered[5] = -0.045 -> q = -0.046 + 0.95 * 0.001 = -0.04505 -> VaR = 0.04505.
    returns = [Decimal(i) / Decimal("1000") for i in range(-50, 50)]
    result = historical_var(returns, confidence=Decimal("0.95"))
    assert isinstance(result, Decimal)
    assert result == Decimal("0.04505")


def test_historical_var_clamps_positive_tail_to_zero() -> None:
    returns = [Decimal("0.002") for _ in range(60)]
    result = historical_var(returns)
    assert result == Decimal("0")


def test_beta_requires_60_pairs_and_handles_zero_variance() -> None:
    bench_59 = [Decimal("0.01") if i % 2 == 0 else Decimal("-0.005") for i in range(59)]
    port_59 = [x * Decimal("2") for x in bench_59]
    assert beta(port_59, bench_59) is None

    flat_60 = [Decimal("0.005") for _ in range(60)]
    port_60 = [Decimal("0.01") if i % 2 == 0 else Decimal("-0.005") for i in range(60)]
    assert beta(port_60, flat_60) is None


def test_beta_double_benchmark_returns_two() -> None:
    bench = [Decimal("0.012") if i % 2 == 0 else Decimal("-0.006") for i in range(60)]
    port = [x * Decimal("2") for x in bench]
    result = beta(port, bench)
    assert isinstance(result, Decimal)
    assert result == Decimal("2")


def test_beta_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        beta([Decimal("0.01")] * 60, [Decimal("0.01")] * 59)


def test_drawdown_series_downsample_keeps_260_cap_and_peak() -> None:
    from app.services.risk import format_drawdown_series

    start = date(2025, 1, 1)
    points: list[tuple[date, Decimal]] = []
    for i in range(300):
        # Đỉnh sụt giảm 0.35 ở chỉ số 143 (không rơi vào đầu/cuối)
        dd = Decimal("0.35") if i == 143 else Decimal("0.05") * Decimal(i % 4)
        points.append((start + timedelta(days=i), dd))

    sampled = format_drawdown_series(points, limit=260)
    assert len(sampled) == 260
    assert sampled[0].date == start
    assert sampled[-1].date == start + timedelta(days=299)
    assert any(item.value == "35.00" for item in sampled)
    assert [item.date for item in sampled] == sorted(item.date for item in sampled)
