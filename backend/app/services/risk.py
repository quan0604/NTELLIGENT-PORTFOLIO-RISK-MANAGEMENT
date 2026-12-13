"""API rủi ro (T14): dựng đầu vào bằng lớp T11 rồi gọi engine T12/T15, ánh xạ sang `RiskAnalytics`.

Không tính lại công thức nào ở đây. `performance_window` của T11 đã chọn `as_of`, kỳ, đọc sổ, giá và gọi engine
hiệu suất; module này thêm định giá tại `as_of` (cho tỷ trọng và thiếu giá), phân bổ, tương quan, rồi:
- gộp ba nguồn thiếu giá (định giá, chỉ số, ô tương quan), bỏ trùng, sắp theo ngày rồi mã, cắt 200;
- đổi Decimal thành chuỗi đúng hai chữ số, `ROUND_HALF_UP` đúng một lần, phần trăm nhân 100 trước khi làm tròn;
- chọn tối đa 20 mã cho ma trận (S9) và sắp `symbols` tăng dần.

Thứ tự kiểm tra ở route: xác thực (401), quyền sở hữu (404), rồi tham số (422). Module này không kiểm quyền.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics import (
    Concentration,
    MissingPrice,
    PearsonCell,
    RiskMetric,
    RiskMetrics,
    calculate_allocation,
    calculate_concentration,
    calculate_pearson,
    calculate_risk_metrics,
    calculate_valuation,
)
from app.analytics.risk import MIN_VAR_BETA_OBSERVATIONS, beta, historical_var
from app.core.errors import ApiError
from app.db.models import Benchmark, Portfolio
from app.schemas.analytics import MissingPriceOut, PeriodOut
from app.schemas.risk import (
    CorrelationCellOut,
    DrawdownPointOut,
    RiskAnalyticsOut,
    RiskConcentrationOut,
    RiskCorrelationOut,
    RiskMetricOut,
    RiskMetricsOut,
    RiskParametersOut,
    RiskSectorWeightOut,
    RiskWeightOut,
)
from app.services import analytics as analytics_service
from app.services.prices import load_asset_prices

CORRELATION_SYMBOLS_LIMIT = 20
NO_TRANSACTIONS = "no_transactions"
NO_POSITIONS = "no_positions"
# Thông điệp 422 của hợp đồng T14 cho tham số đường dẫn này (T11 dùng câu khác cho /performance và /allocation).
T14_MESSAGES = {
    ("as_of", "invalid_format"): "as_of phải có dạng YYYY-MM-DD.",
    ("as_of", "out_of_range"): "as_of không được trước 2015-01-01.",
    ("period", "invalid_choice"): "Kỳ phải là 1M, 3M, 6M, YTD, 1Y hoặc ALL.",
}


def _risk_message(exc: ApiError) -> ApiError:
    """Đổi câu thông điệp của lỗi tham số dùng chung T11 cho khớp ví dụ hợp đồng T14; giữ nguyên mã và trường."""
    if exc.status_code != 422 or exc.code != "validation_error" or not exc.details:
        return exc
    detail = dict(exc.details[0])
    message = T14_MESSAGES.get((str(detail.get("field")), str(detail.get("code"))))
    if message is None:
        return exc
    detail["message"] = message
    return ApiError(exc.status_code, exc.code, exc.message, details=[detail])


# ----------------------------------------------------------------- ánh xạ số
DRAWDOWN_SERIES_LIMIT = 260
RATIO6_STEP = Decimal("0.000001")
ZERO = Decimal("0")
ONE = Decimal("1")


def _ratio6(value: Decimal) -> str:
    with localcontext() as ctx:
        ctx.prec = 60
        rounded = value.quantize(RATIO6_STEP, rounding=ROUND_HALF_UP)
    return format(Decimal("0.000000") if rounded == 0 else rounded, "f")


def var_metric_out(returns: list[Decimal], *, period: PeriodOut, as_of: date) -> RiskMetricOut:
    """Tính VaR lịch sử 95% 1 ngày dưới dạng tỷ lệ (6 chữ số lẻ) với ngưỡng 60 quan sát."""
    obs = len(returns)
    value = historical_var(returns)
    if value is None:
        return RiskMetricOut(
            value=None,
            unit="ratio",
            as_of=as_of,
            period=period,
            status="insufficient_data",
            reason="insufficient_observations",
            observations=obs,
        )
    return RiskMetricOut(
        value=_ratio6(value),
        unit="ratio",
        as_of=as_of,
        period=period,
        status="ok",
        reason=None,
        observations=obs,
    )


def benchmark_beta_metric(
    db: Session,
    *,
    portfolio: Portfolio,
    portfolio_returns: list[tuple[date, Decimal]],
    period: PeriodOut,
    as_of: date,
    rate_lookup: Callable[[str, date], Decimal | None] | None = None,
) -> tuple[str | None, RiskMetricOut]:
    """Tính beta của danh mục theo chỉ số tham chiếu mặc định cùng cửa sổ ngày."""
    from app.services import benchmark as benchmark_service

    target_code = benchmark_service.DEFAULT_CODE_BY_BASE.get(portfolio.base_currency, "SPX")
    bench = db.execute(select(Benchmark).where(Benchmark.code == target_code)).scalar_one_or_none()
    if bench is None:
        return None, RiskMetricOut(
            value=None,
            unit="ratio",
            as_of=as_of,
            period=period,
            status="insufficient_data",
            reason="insufficient_observations",
            observations=0,
        )

    lookback_start = period.start - timedelta(days=benchmark_service.PRICE_LOOKBACK_DAYS)
    rows = load_asset_prices(db, [bench.asset_id], lookback_start, as_of)
    levels: dict[date, Decimal] = {}
    converting = bench.currency != portfolio.base_currency
    for row in rows:
        if not converting:
            levels[row.session_date] = row.close
        elif rate_lookup is not None:
            rate = rate_lookup(bench.currency, row.session_date)
            if rate is not None:
                levels[row.session_date] = row.close * rate

    bench_returns = benchmark_service._bench_returns(levels)
    pairs = [(p_ret, bench_returns[day]) for day, p_ret in portfolio_returns if day in bench_returns]
    obs = len(pairs)
    if obs < MIN_VAR_BETA_OBSERVATIONS:
        return bench.code, RiskMetricOut(
            value=None,
            unit="ratio",
            as_of=as_of,
            period=period,
            status="insufficient_data",
            reason="insufficient_observations",
            observations=obs,
        )

    beta_val = beta([p for p, _ in pairs], [b for _, b in pairs])
    if beta_val is None:
        return bench.code, RiskMetricOut(
            value=None,
            unit="ratio",
            as_of=as_of,
            period=period,
            status="undefined",
            reason="zero_variance",
            observations=obs,
        )
    return bench.code, RiskMetricOut(
        value=analytics_service.money(beta_val),
        unit="ratio",
        as_of=as_of,
        period=period,
        status="ok",
        reason=None,
        observations=obs,
    )


def format_drawdown_series(
    points: list[tuple[date, Decimal]],
    limit: int = DRAWDOWN_SERIES_LIMIT,
) -> list[DrawdownPointOut]:
    """Lấy mẫu chuỗi sụt giảm về tối đa `limit` điểm, giữ đầu, cuối và đỉnh sụt giảm."""
    if not points:
        return []
    if len(points) <= limit:
        chosen = points
    else:
        n = len(points)
        indices = [round(i * (n - 1) / (limit - 1)) for i in range(limit)]
        max_idx = max(range(n), key=lambda idx: points[idx][1])
        if max_idx not in indices and limit > 2:
            best_slot = min(range(1, limit - 1), key=lambda slot: abs(indices[slot] - max_idx))
            indices[best_slot] = max_idx
            indices.sort()
        chosen = [points[i] for i in indices]
    return [DrawdownPointOut(date=day, value=analytics_service.percent(dd)) for day, dd in chosen]


def _v1_drawdown_points(performance: Any, mdd_status: str) -> list[tuple[date, Decimal]]:
    if mdd_status != "ok":
        return []
    index_value = peak_value = ONE
    has_baseline = (
        performance.baseline is not None
        and performance.baseline.nav is not None
        and performance.baseline.nav > ZERO
    )
    points: list[tuple[date, Decimal]] = []
    for point in performance.series:
        if point.daily_return is None:
            if (
                not has_baseline
                and point.nav is not None
                and point.nav > ZERO
                and point.reason == "no_nav_baseline"
            ):
                has_baseline = True
                points.append((point.date, ZERO))
            continue
        if not has_baseline:
            has_baseline = True
            points.append((point.date, ZERO))
        index_value *= ONE + point.daily_return
        peak_value = max(peak_value, index_value)
        points.append((point.date, (peak_value - index_value) / peak_value))
    return points


def _metric_value(metric: RiskMetric) -> str | None:
    """Phần trăm nhân 100 trước khi làm tròn; tỷ số làm tròn trực tiếp."""
    if metric.unit == "percent":
        return analytics_service.percent_or_none(metric.value)
    return analytics_service.money_or_none(metric.value)


def _metric_out(metric: RiskMetric, *, period: PeriodOut, as_of: date) -> RiskMetricOut:
    return RiskMetricOut(
        value=_metric_value(metric),
        unit="percent" if metric.unit == "percent" else "ratio",
        as_of=as_of,
        period=period,
        status=metric.status,
        reason=metric.reason,
        observations=metric.observations,
    )


def _weight_out(metric: RiskMetric, *, period: PeriodOut, as_of: date) -> RiskMetricOut:
    """Tỷ trọng luôn là phần trăm, kể cả khi engine giữ đơn vị percent."""
    return _metric_out(replace(metric, unit="percent"), period=period, as_of=as_of)


# ----------------------------------------------------------------- chọn mã và ma trận
def _selected_symbols(held: dict[str, Any]) -> list[str]:
    """S9: mã có giá theo giá trị giảm dần (hòa theo mã tăng dần), mã chưa định giá sau theo mã; giữ 20.

    `symbols` của ma trận luôn sắp tăng dần, nên danh sách chọn được sắp lại sau khi cắt.
    """
    priced = sorted(
        ((symbol, position.market_value) for symbol, position in held.items() if position.market_value is not None),
        key=lambda item: (-item[1], item[0]),
    )
    unpriced = sorted(symbol for symbol, position in held.items() if position.market_value is None)
    ordered = [symbol for symbol, _value in priced] + unpriced
    return sorted(ordered[:CORRELATION_SYMBOLS_LIMIT])


def _pearson_matrix(
    symbols: list[str], *, window: analytics_service.PerformanceWindow, prices: list[dict[str, Any]]
) -> tuple[tuple[PearsonCell, ...], ...]:
    return analytics_service.engine_call(
        calculate_pearson,
        symbols=symbols,
        xnys_sessions=window.sessions,
        prices=prices,
        period_start=window.start,
        period_end=window.as_of,
    )


def _cell_missing(cell: PearsonCell, *, period_start: date) -> list[MissingPrice]:
    """Thiếu giá của ô chỉ tính phiên trong kỳ; phiên mốc trước kỳ không vào danh sách của ô.

    Engine cần giá phiên ngay trước kỳ để tính lợi suất đầu kỳ, nhưng hợp đồng T14 định nghĩa phạm vi thiếu giá
    của ô là "một phiên trong kỳ" (mục 9.1 nguồn 3). Thiếu giá ở phiên mốc vẫn vào danh sách cấp phản hồi qua
    nguồn 2 (chỉ số).
    """
    return [missing for missing in cell.missing_prices if missing.date >= period_start]


def _correlation_out(
    cells: tuple[tuple[PearsonCell, ...], ...],
    *,
    symbols: list[str],
    symbols_total: int,
    period: PeriodOut,
    as_of: date,
    reason_when_empty: str,
) -> RiskCorrelationOut:
    if not symbols:
        return RiskCorrelationOut(
            symbols=[],
            symbols_total=symbols_total,
            status="no_data",
            reason=reason_when_empty,
            matrix=[],
        )

    matrix = [
        [
            CorrelationCellOut(
                value=analytics_service.money_or_none(cell.value),
                as_of=as_of,
                period=period,
                status=cell.status,
                reason=cell.reason,
                observations=cell.observations,
                pair=[cell.symbols[0], cell.symbols[1]],
                missing_prices=[
                    MissingPriceOut(symbol=missing.symbol, date=missing.date)
                    for missing in _cell_missing(cell, period_start=period.start)
                ],
            )
            for cell in row
        ]
        for row in cells
    ]
    all_cells = [cell for row in cells for cell in row]
    if any(cell.status == "insufficient_data" for cell in all_cells):
        status, reason = "insufficient_data", "insufficient_observations"
    elif any(cell.status == "undefined" for cell in all_cells):
        status, reason = "undefined", "zero_variance"
    else:
        status, reason = "ok", None
    return RiskCorrelationOut(
        symbols=symbols,
        symbols_total=symbols_total,
        status=status,
        reason=reason,
        matrix=matrix,
    )


# ----------------------------------------------------------------- tập trung vốn
def _ordered_weights(metrics: dict[str, RiskMetric]) -> list[tuple[str, RiskMetric]]:
    """value giảm dần, hòa theo khóa tăng dần; value null xếp sau theo khóa."""
    return sorted(
        metrics.items(),
        key=lambda item: (
            item[1].value is None,
            -(item[1].value if item[1].value is not None else Decimal("0")),
            item[0],
        ),
    )


def _concentration_out(
    concentration: Concentration, *, allocation_nav: Decimal | None, period: PeriodOut, as_of: date
) -> RiskConcentrationOut:
    # NAV 0 hoặc không có vị thế: hợp đồng yêu cầu mảng rỗng, kể cả khi engine giữ phần tử null.
    empty_nav = allocation_nav is not None and allocation_nav <= 0
    by_symbol_items = [] if empty_nav else _ordered_weights(dict(concentration.by_symbol))
    by_sector_items = [] if empty_nav else _ordered_weights(dict(concentration.by_sector))
    return RiskConcentrationOut(
        largest_position=_metric_out(concentration.largest_position, period=period, as_of=as_of),
        cash_weight=_metric_out(concentration.cash_weight, period=period, as_of=as_of),
        largest_position_symbol=concentration.largest_position_symbol,
        by_symbol=[
            RiskWeightOut(
                symbol=symbol,
                **dict(_weight_out(metric, period=period, as_of=as_of)),
            )
            for symbol, metric in by_symbol_items
        ],
        by_sector=[
            RiskSectorWeightOut(
                sector=sector,
                **dict(_weight_out(metric, period=period, as_of=as_of)),
            )
            for sector, metric in by_sector_items
        ],
    )


# ----------------------------------------------------------------- thiếu giá và trạng thái
def _union_missing(
    performance_missing: tuple[MissingPrice, ...],
    valuation_missing: tuple[MissingPrice, ...],
    cells: tuple[tuple[PearsonCell, ...], ...],
    *,
    period_start: date,
) -> tuple[list[MissingPriceOut], int]:
    """Hợp ba nguồn thiếu giá, bỏ trùng, sắp theo ngày rồi mã; giữ 200 phần tử, tổng đủ."""
    pairs: set[tuple[str, date]] = {(missing.symbol, missing.date) for missing in performance_missing}
    pairs |= {(missing.symbol, missing.date) for missing in valuation_missing}
    for row in cells:
        for cell in row:
            pairs |= {(missing.symbol, missing.date) for missing in _cell_missing(cell, period_start=period_start)}
    ordered = sorted(pairs, key=lambda pair: (pair[1], pair[0]))
    listed = [MissingPriceOut(symbol=symbol, date=day) for symbol, day in ordered[: analytics_service.MISSING_PRICES_LIMIT]]
    return listed, len(ordered)


def _response_status(performance_status: str, performance_reason: str | None, missing_total: int) -> tuple[str, str | None]:
    # no_data chỉ khi sổ chưa có giao dịch đến as_of; no_nav_baseline của một kỳ vẫn để data_status ok.
    if performance_status == "no_data" and performance_reason == NO_TRANSACTIONS:
        return "no_data", NO_TRANSACTIONS
    if missing_total:
        return "missing_prices", "missing_prices"
    return "ok", None


# ----------------------------------------------------------------- điểm vào
def risk(
    db: Session, *, portfolio: Portfolio, period: str | None, as_of: str | None, now: datetime, since: date | None = None
) -> RiskAnalyticsOut:
    try:
        window = analytics_service.performance_window(
            db, portfolio=portfolio, period=period, as_of=as_of, now=now, since=since
        )
    except ApiError as exc:
        raise _risk_message(exc) from None
    performance = window.result
    price_rows = analytics_service.engine_prices(window.rows)
    no_transactions = performance.data_status == "no_data" and performance.data_reason == NO_TRANSACTIONS
    # Sổ chưa có giao dịch đến as_of: hợp đồng quy định period.start = period.end = as_of.
    period_start = performance.as_of if no_transactions else performance.period_start
    period_out = PeriodOut(type=window.period_code, start=period_start, end=performance.period_end)

    valuation = analytics_service.engine_call(
        calculate_valuation,
        transactions=window.ledger,
        xnys_sessions=window.sessions,
        prices=price_rows,
        as_of=window.as_of,
    )
    allocation = analytics_service.engine_call(
        calculate_allocation,
        transactions=window.ledger,
        xnys_sessions=window.sessions,
        prices=price_rows,
        assets=analytics_service.asset_metadata(db, window.ledger),
        as_of=window.as_of,
    )
    metrics: RiskMetrics = calculate_risk_metrics(performance)
    concentration = calculate_concentration(allocation)

    held = {
        symbol: position
        for symbol, position in valuation.positions.items()
        if position.quantity != 0
    }
    selected = _selected_symbols(held)
    cells = _pearson_matrix(selected, window=window, prices=price_rows)

    missing, missing_total = _union_missing(
        performance.missing_prices, valuation.missing_prices, cells, period_start=window.start
    )
    data_status, data_reason = _response_status(performance.data_status, performance.data_reason, missing_total)
    price_source, is_simulated = analytics_service.source_summary(window.used, window.index)
    reason_when_empty = NO_TRANSACTIONS if no_transactions else NO_POSITIONS

    portfolio_returns = [(point.date, point.daily_return) for point in performance.series if point.daily_return is not None]
    var_95_1d = var_metric_out(
        [ret for _, ret in portfolio_returns],
        period=period_out,
        as_of=performance.as_of,
    )
    benchmark_code, beta_benchmark = benchmark_beta_metric(
        db,
        portfolio=portfolio,
        portfolio_returns=portfolio_returns,
        period=period_out,
        as_of=performance.as_of,
    )
    drawdown_series = format_drawdown_series(_v1_drawdown_points(performance, metrics.max_drawdown.status))

    return RiskAnalyticsOut(
        portfolio_id=str(portfolio.id),
        as_of=performance.as_of,
        period=period_out,
        price_source=price_source,
        is_simulated=is_simulated,
        data_status=data_status,
        data_reason=data_reason,
        parameters=RiskParametersOut(),
        metrics=RiskMetricsOut(
            volatility=_metric_out(metrics.volatility, period=period_out, as_of=performance.as_of),
            sharpe=_metric_out(metrics.sharpe, period=period_out, as_of=performance.as_of),
            max_drawdown=_metric_out(metrics.max_drawdown, period=period_out, as_of=performance.as_of),
            var_95_1d=var_95_1d,
            beta_benchmark=beta_benchmark,
        ),
        concentration=_concentration_out(
            concentration, allocation_nav=allocation.nav, period=period_out, as_of=performance.as_of
        ),
        correlation=_correlation_out(
            cells,
            symbols=selected,
            symbols_total=len(held),
            period=period_out,
            as_of=performance.as_of,
            reason_when_empty=reason_when_empty,
        ),
        benchmark_code=benchmark_code,
        drawdown_series=drawdown_series,
        missing_prices=missing,
        missing_prices_total=missing_total,
    )
