"""V2B2 · FX-5 (phần thuần): beta, alpha, TE, IR và các ca phẳng, ít hơn 20 cặp. Không cần PostgreSQL.

Đáp án lấy từ docs/tv3/v2/fixtures/fx5_benchmark.json. Dữ liệu mô phỏng.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.benchmark import MIN_PAIRS, _format_metrics, compute_metrics

FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures" / "fx5_benchmark.json"


@pytest.fixture(scope="module")
def fx5() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _dec(values: list[str]) -> list[Decimal]:
    return [Decimal(item) for item in values]


def test_fx5_numbers_are_exact(fx5: dict) -> None:
    metrics = compute_metrics(_dec(fx5["benchmark"]["returns"]), _dec(fx5["portfolio_returns"]))
    formatted = _format_metrics(metrics)
    expect = fx5["expect"]
    assert metrics.observations == expect["observations"] == 25
    assert metrics.status == "ok" and metrics.reason is None
    # Đáp án trong fixture ghi ngắn (1.2, 0.00504); so theo giá trị, còn chuỗi trả API có 8 chữ số thập phân.
    assert Decimal(formatted["beta"]) == Decimal(expect["beta"]) == Decimal("1.2")
    assert Decimal(formatted["alpha"]) == Decimal(expect["alpha_annualized"]) == Decimal("0.00504")
    assert Decimal(formatted["tracking_error"]) == Decimal(expect["tracking_error_annualized"])
    assert Decimal(formatted["information_ratio"]) == Decimal(expect["information_ratio"])
    assert formatted["beta"] == "1.20000000"
    assert formatted["alpha"] == "0.00504000"
    assert formatted["tracking_error"] == "0.03549648"
    assert formatted["information_ratio"] == "0.14198591"
    assert formatted["excess_return"] == "-0.00003996"
    assert formatted["twr_portfolio"] == "-0.00123930"
    assert formatted["twr_benchmark"] == "-0.00119934"
    assert all(status == "ok" for status in metrics.statuses.values())
    assert len(fx5["flat"]["benchmark_returns"]) == len(fx5["flat"]["portfolio_returns"]) == 25


def test_flat_benchmark_gives_undefined_beta_and_ok_response(fx5: dict) -> None:
    flat = fx5["flat"]
    metrics = compute_metrics(_dec(flat["benchmark_returns"]), _dec(flat["portfolio_returns"]))
    formatted = _format_metrics(metrics)
    assert metrics.status == "ok"
    assert metrics.statuses["beta"] == "undefined"
    assert metrics.reasons["beta"] == "zero_variance"
    assert formatted["beta"] is None and formatted["alpha"] is None
    assert formatted["tracking_error"] == "0.00000000"
    assert metrics.statuses["tracking_error"] == "ok"
    assert metrics.statuses["information_ratio"] == "undefined"
    assert metrics.reasons["information_ratio"] == "zero_variance"


def test_short_series_is_insufficient_data(fx5: dict) -> None:
    short = fx5["short"]
    metrics = compute_metrics(_dec(short["benchmark_returns"]), _dec(short["portfolio_returns"]))
    assert len(short["benchmark_returns"]) == 19 == len(short["portfolio_returns"]) and 19 < MIN_PAIRS
    assert metrics.status == "insufficient_data"
    assert metrics.reason == "insufficient_observations"
    assert set(metrics.statuses.values()) == {"insufficient_data"}
    assert all(value is None for value in _format_metrics(metrics).values())


def test_mismatched_lengths_are_rejected() -> None:
    with pytest.raises(ValueError):
        compute_metrics([Decimal("0.01")], [Decimal("0.01"), Decimal("0.02")])


def test_reason_fields_expose_each_metric_reason(fx5: dict) -> None:
    from app.services.benchmark import reason_fields

    main = compute_metrics(_dec(fx5["benchmark"]["returns"]), _dec(fx5["portfolio_returns"]))
    assert reason_fields(main) == {"beta_reason": None, "alpha_reason": None, "tracking_error_reason": None,
                                   "information_ratio_reason": None, "excess_return_reason": None}
    flat = fx5["flat"]
    flat_fields = reason_fields(compute_metrics(_dec(flat["benchmark_returns"]), _dec(flat["portfolio_returns"])))
    assert flat_fields["beta_reason"] == flat_fields["information_ratio_reason"] == "zero_variance"
    assert flat_fields["tracking_error_reason"] is None
    short = fx5["short"]
    short_fields = reason_fields(compute_metrics(_dec(short["benchmark_returns"]), _dec(short["portfolio_returns"])))
    assert set(short_fields.values()) == {"insufficient_observations"}
