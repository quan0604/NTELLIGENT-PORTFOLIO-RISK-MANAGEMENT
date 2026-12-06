"""Chỉ số tham chiếu và phân tích so sánh (V2B2 · E4, FX-5).

Lợi suất ngày của danh mục R_p lấy từ chuỗi TWR của analytics_v2 (cùng công thức với đường hiệu suất). Lợi suất
ngày của chỉ số R_b lấy từ giá đóng cửa của tài sản loại index. Chỉ giữ các ngày mà cả hai có lợi suất hợp lệ.

Công thức (02 §4), hiệp phương sai mẫu n−1, rf = 0:
- beta = Cov(R_p, R_b) / Var(R_b); n ≥ 20 cặp; Var(R_b) = 0 → beta `undefined/zero_variance`.
- alpha (năm hóa, Jensen) = (mean(R_p) − beta × mean(R_b)) × 252.
- tracking error (năm hóa) = stdev(R_p − R_b) × √252.
- information ratio = mean(R_p − R_b) × 252 / TE; TE = 0 → `undefined/zero_variance`.
- lợi suất vượt kỳ = TWR_p − TWR_b trên cùng các cặp ngày.

Chỉ số khác tiền cơ sở được quy đổi theo tỷ giá từng ngày. Dữ liệu mô phỏng, không gọi nhà cung cấp thật.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError, field_detail
from app.db.models import Asset, Benchmark, PriceHistory, Portfolio
from app.services import analytics_v2
from app.services.prices import load_asset_prices

ZERO = Decimal("0")
ONE = Decimal("1")
ANNUAL_DAYS = Decimal("252")
MIN_PAIRS = 20
DEFAULT_CODE_BY_BASE = {"VND": "VNINDEX", "USD": "SPX"}
PRICE_LOOKBACK_DAYS = 14
# Chuỗi danh sách chỉ số demo (mô phỏng, không dùng thương hiệu thật). Khóa là mã chỉ số.
DEMO_BENCHMARKS: tuple[dict[str, str], ...] = (
    {"code": "VNINDEX", "name": "VN-Index", "currency": "VND", "symbol": "VNINDEX", "exchange": "XSTC"},
    {"code": "VN30", "name": "VN30", "currency": "VND", "symbol": "VN30", "exchange": "XSTC"},
    {"code": "SPX", "name": "S&P 500", "currency": "USD", "symbol": "SPX", "exchange": "XNYS"},
)


def _q(value: Decimal, places: int) -> str:
    return format(value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), "f")


def _mean(values: list[Decimal]) -> Decimal:
    return sum(values, ZERO) / Decimal(len(values))


def _sample_variance(values: list[Decimal], mean: Decimal) -> Decimal:
    return sum(((value - mean) ** 2 for value in values), ZERO) / Decimal(len(values) - 1)


def _product(values: list[Decimal]) -> Decimal:
    result = ONE
    for value in values:
        result *= ONE + value
    return result


@dataclass
class BenchmarkMetrics:
    """Kết quả tính toán thuần, không phụ thuộc cơ sở dữ liệu. Các giá trị là Decimal chưa làm tròn."""

    observations: int
    beta: Decimal | None = None
    alpha: Decimal | None = None
    tracking_error: Decimal | None = None
    information_ratio: Decimal | None = None
    excess_return: Decimal | None = None
    twr_portfolio: Decimal | None = None
    twr_benchmark: Decimal | None = None
    status: str = "ok"
    reason: str | None = None
    statuses: dict[str, str] = field(default_factory=dict)
    reasons: dict[str, str | None] = field(default_factory=dict)


def compute_metrics(benchmark: list[Decimal], portfolio: list[Decimal]) -> BenchmarkMetrics:
    """Beta, alpha, TE, IR và lợi suất vượt kỳ trên các cặp đã căn ngày. Hai dãy phải cùng độ dài, đã căn ngày."""
    if len(benchmark) != len(portfolio):
        raise ValueError("benchmark và portfolio phải cùng số cặp")
    n = len(benchmark)
    if n < MIN_PAIRS:
        statuses = {key: "insufficient_data" for key in ("beta", "alpha", "tracking_error", "information_ratio", "excess_return")}
        reasons = {key: "insufficient_observations" for key in statuses}
        return BenchmarkMetrics(
            observations=n,
            status="insufficient_data",
            reason="insufficient_observations",
            statuses=statuses,
            reasons=reasons,
        )

    mean_b = _mean(benchmark)
    var_b = _sample_variance(benchmark, mean_b)
    mean_p = _mean(portfolio)
    covariance = sum(((x - mean_b) * (y - mean_p) for x, y in zip(benchmark, portfolio)), ZERO) / Decimal(n - 1)
    active = [p - b for b, p in zip(benchmark, portfolio)]
    mean_active = _mean(active)
    var_active = _sample_variance(active, mean_active)
    te = var_active.sqrt() * ANNUAL_DAYS.sqrt()
    ir = None if te == ZERO else mean_active * ANNUAL_DAYS / te
    twr_p = _product(portfolio) - ONE
    twr_b = _product(benchmark) - ONE
    excess = twr_p - twr_b

    te_status, te_reason = ("ok", None)
    ir_status, ir_reason = ("ok", None) if ir is not None else ("undefined", "zero_variance")
    if var_b == ZERO:
        return BenchmarkMetrics(
            observations=n,
            beta=None,
            alpha=None,
            tracking_error=te,
            information_ratio=ir,
            excess_return=excess,
            twr_portfolio=twr_p,
            twr_benchmark=twr_b,
            status="ok",
            reason=None,
            statuses={"beta": "undefined", "alpha": "undefined", "tracking_error": te_status,
                      "information_ratio": ir_status, "excess_return": "ok"},
            reasons={"beta": "zero_variance", "alpha": "zero_variance", "tracking_error": te_reason,
                     "information_ratio": ir_reason, "excess_return": None},
        )

    beta = covariance / var_b
    alpha = (mean_p - beta * mean_b) * ANNUAL_DAYS
    return BenchmarkMetrics(
        observations=n,
        beta=beta,
        alpha=alpha,
        tracking_error=te,
        information_ratio=ir,
        excess_return=excess,
        twr_portfolio=twr_p,
        twr_benchmark=twr_b,
        status="ok",
        reason=None,
        statuses={"beta": "ok", "alpha": "ok", "tracking_error": te_status,
                  "information_ratio": ir_status, "excess_return": "ok"},
        reasons={"beta": None, "alpha": None, "tracking_error": te_reason,
                 "information_ratio": ir_reason, "excess_return": None},
    )


def _format_metrics(metrics: BenchmarkMetrics) -> dict[str, str | None]:
    def fmt(value: Decimal | None) -> str | None:
        return None if value is None else _q(value, 8)

    return {
        "beta": fmt(metrics.beta),
        "alpha": fmt(metrics.alpha),
        "tracking_error": fmt(metrics.tracking_error),
        "information_ratio": fmt(metrics.information_ratio),
        "excess_return": fmt(metrics.excess_return),
        "twr_portfolio": fmt(metrics.twr_portfolio),
        "twr_benchmark": fmt(metrics.twr_benchmark),
    }


def list_benchmarks(db: Session) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Benchmark, Asset).join(Asset, Asset.id == Benchmark.asset_id).order_by(Benchmark.code)
    ).all()
    return [
        {
            "id": str(bench.id),
            "code": bench.code,
            "name": bench.name,
            "currency": bench.currency,
            "asset_id": str(bench.asset_id),
            "is_simulated": _asset_is_simulated(db, asset.id),
        }
        for bench, asset in rows
    ]


def _asset_is_simulated(db: Session, asset_id: int) -> bool:
    # Chỉ số là mô phỏng khi mọi giá đã nạp của nó là mô phỏng. Chưa có giá thì coi là mô phỏng (mặc định demo).
    flags = db.execute(select(PriceHistory.is_simulated).where(PriceHistory.asset_id == asset_id)).scalars().all()
    return all(flags) if flags else True


def seed_demo_benchmarks(db: Session) -> dict[str, int]:
    """Tạo tài sản loại index và dòng `benchmarks` cho các chỉ số demo. Chạy lại không tạo thêm dòng."""
    created = {"assets": 0, "benchmarks": 0}
    for item in DEMO_BENCHMARKS:
        asset = db.execute(
            select(Asset).where(Asset.symbol == item["symbol"], Asset.exchange == item["exchange"])
        ).scalar_one_or_none()
        if asset is None:
            asset = Asset(
                symbol=item["symbol"],
                name=item["name"],
                asset_type="index",
                currency=item["currency"],
                exchange=item["exchange"],
                is_active=True,
                lot_size=1,
            )
            db.add(asset)
            db.flush()
            created["assets"] += 1
        if db.execute(select(Benchmark.id).where(Benchmark.code == item["code"])).scalar_one_or_none() is None:
            db.add(
                Benchmark(
                    code=item["code"],
                    name=item["name"],
                    currency=item["currency"],
                    asset_id=asset.id,
                )
            )
            created["benchmarks"] += 1
    db.commit()
    return created


def _resolve_benchmark(db: Session, base: str, code: str | None) -> Benchmark:
    wanted = (code or DEFAULT_CODE_BY_BASE[base]).strip().upper()
    bench = db.execute(select(Benchmark).where(Benchmark.code == wanted)).scalar_one_or_none()
    if bench is None:
        raise ApiError(
            422,
            "validation_error",
            "Dữ liệu không hợp lệ.",
            details=[field_detail("code", "invalid_choice", "Chỉ số không có trong danh mục chỉ số.")],
        )
    return bench


def _benchmark_levels(
    db: Session, core: Any, bench: Benchmark
) -> tuple[dict[date, Decimal], bool]:
    """Mức chỉ số theo ngày, đã quy đổi về tiền cơ sở nếu khác tiền. Ngày thiếu tỷ giá không có mức."""
    start = core.start - timedelta(days=PRICE_LOOKBACK_DAYS)
    rows = load_asset_prices(db, [bench.asset_id], start, core.day)
    closes = {row.session_date: row.close for row in rows}
    simulated = all(row.is_simulated for row in rows) if rows else True
    converting = bench.currency != core.base
    levels: dict[date, Decimal] = {}
    for day, close in closes.items():
        if not converting:
            levels[day] = close
            continue
        rate = analytics_v2._rate(core.ledger, bench.currency, day)
        if rate is not None:
            levels[day] = close * rate
    return levels, simulated


def _bench_returns(levels: dict[date, Decimal]) -> dict[date, Decimal]:
    """Lợi suất giữa hai phiên liền kề của chỉ số. Chỉ tính khi cả hai ngày có mức."""
    out: dict[date, Decimal] = {}
    previous: date | None = None
    for day in sorted(levels):
        if previous is not None and levels[previous] > ZERO:
            out[day] = levels[day] / levels[previous] - ONE
        previous = day
    return out


REASON_METRICS = ("beta", "alpha", "tracking_error", "information_ratio", "excess_return")


def reason_fields(metrics: BenchmarkMetrics) -> dict[str, str | None]:
    """Lý do theo từng chỉ số (khóa `<chỉ số>_reason`), lấy từ `metrics.reasons`. None khi chỉ số tính được."""
    return {f"{key}_reason": metrics.reasons.get(key) for key in REASON_METRICS}


def benchmark_analytics(
    db: Session,
    *,
    portfolio: Portfolio,
    code: str | None,
    period: str | None,
    as_of: str | None,
    now: datetime,
) -> dict[str, Any]:
    bench = _resolve_benchmark(db, portfolio.base_currency, code)
    core = analytics_v2._core(db, portfolio=portfolio, period=period, as_of=as_of, now=now)
    levels, simulated = _benchmark_levels(db, core, bench)
    bench_returns = _bench_returns(levels)

    pairs: list[tuple[date, Decimal, Decimal]] = []
    for point, ret in zip(core.points, core.returns):
        if ret is not None and point.day in bench_returns:
            pairs.append((point.day, ret, bench_returns[point.day]))

    metrics = compute_metrics([b for _, _, b in pairs], [p for _, p, _ in pairs])
    formatted = _format_metrics(metrics)

    series: list[dict[str, str]] = []
    index_p, index_b = ONE, ONE
    for day, p_ret, b_ret in pairs:
        index_p *= ONE + p_ret
        index_b *= ONE + b_ret
        series.append({"date": day.isoformat(), "portfolio_index": _q(index_p, 2), "benchmark_index": _q(index_b, 2)})

    return {
        "portfolio_id": str(portfolio.id),
        "benchmark": bench.code,
        "as_of": core.day.isoformat(),
        "period": {"type": core.period_code, "start": core.start.isoformat(), "end": core.day.isoformat()},
        "base_currency": core.base,
        "status": metrics.status,
        "reason": metrics.reason,
        "observations": metrics.observations,
        **formatted,
        **reason_fields(metrics),
        "series": series,
        "converted_currency": bench.currency if bench.currency != core.base else None,
        "is_simulated": simulated,
        "beta_status": metrics.statuses["beta"],
        "alpha_status": metrics.statuses["alpha"],
        "tracking_error_status": metrics.statuses["tracking_error"],
        "information_ratio_status": metrics.statuses["information_ratio"],
        "excess_return_status": metrics.statuses["excess_return"],
    }
