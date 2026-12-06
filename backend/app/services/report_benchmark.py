"""Dòng của mục "So sánh chỉ số" trong báo cáo định kỳ (V2 đợt 2 · E6, benchmark/beta).

Chỉ số chuẩn mặc định theo tiền cơ sở lấy từ `benchmark.DEFAULT_CODE_BY_BASE` (VND → VNINDEX, USD → SPX). Tiền cơ sở
khác thì ghi rõ là không có chỉ số chuẩn mặc định, không đoán.

Số liệu dùng CÙNG hàm và công thức với `benchmark_analytics` (`compute_metrics`, `_format_metrics`, `_bench_returns`,
`_benchmark_levels`). API không có tham số khóa đầu kỳ tùy chọn, nên kỳ của báo cáo (`period_start`..`period_end`) được
dựng bằng `analytics_v2._core(..., since=period_start)`, cùng cơ chế với mục Hiệu suất. Khi `period_start` là ngày đầu
của danh mục, kết quả trùng với API `period=ALL` cùng `as_of`.

Khi không tính được, ô ghi trạng thái và lý do từ kết quả thuần, không điền số 0 hay số ước lượng.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.services import analytics_v2
from app.services import benchmark as benchmark_service

REPORT_BENCHMARK_BY_BASE: dict[str, str] = benchmark_service.DEFAULT_CODE_BY_BASE
SECTION_TITLE = "So sánh chỉ số"
NO_DEFAULT_TEXT = "không có chỉ số chuẩn mặc định cho tiền cơ sở {base}"

# (nhãn, khóa kết quả, mã trường trong sổ, khóa trạng thái trong kết quả thuần của benchmark_analytics)
_ROWS: tuple[tuple[str, str, str, str], ...] = (
    ("Số cặp quan sát", "observations", "benchmark.observations", "status"),
    ("TWR danh mục (tỷ lệ, theo cặp quan sát)", "twr_portfolio", "benchmark.twr_portfolio", "status"),
    ("Lợi suất chỉ số (tỷ lệ, theo cặp quan sát)", "twr_benchmark", "benchmark.twr_benchmark", "status"),
    ("Lợi suất vượt kỳ (tỷ lệ)", "excess_return", "benchmark.excess_return", "excess_return"),
    ("Beta", "beta", "benchmark.beta", "beta"),
    ("Alpha (năm hóa)", "alpha", "benchmark.alpha", "alpha"),
    ("Sai số theo dõi (năm hóa)", "tracking_error", "benchmark.tracking_error", "tracking_error"),
    ("Tỷ lệ thông tin", "information_ratio", "benchmark.information_ratio", "information_ratio"),
)


def _compute(
    db: Session, *, portfolio: Any, code: str, period_start: date, period_end: date, now: datetime
) -> tuple[Any, Any, dict[str, str | None]]:
    """Cùng luồng với `benchmark_analytics`, chỉ khác mốc đầu kỳ (`since`) lấy từ báo cáo."""
    bench = benchmark_service._resolve_benchmark(db, portfolio.base_currency, code)
    core = analytics_v2._core(
        db, portfolio=portfolio, period=None, as_of=period_end.isoformat(), now=now, since=period_start
    )
    levels, _simulated = benchmark_service._benchmark_levels(db, core, bench)
    bench_returns = benchmark_service._bench_returns(levels)
    pairs: list[tuple[date, Any, Any]] = []
    for point, ret in zip(core.points, core.returns):
        if ret is not None and point.day in bench_returns:
            pairs.append((point.day, ret, bench_returns[point.day]))
    metrics = benchmark_service.compute_metrics([b for _, _, b in pairs], [p for _, p, _ in pairs])
    return bench, metrics, benchmark_service._format_metrics(metrics)


def _value_text(value: str | None, status: str | None, reason: str | None) -> str:
    if value is not None:
        return value
    detail = status or "chưa đủ dữ liệu"
    if reason:
        detail = f"{detail}, {reason}"
    return f"không tính được ({detail})"


def benchmark_rows(
    db: Session | None,
    *,
    portfolio: Any,
    period_start: date,
    period_end: date,
    now: datetime,
) -> tuple[list[tuple[str, str]], list[str | None]]:
    """Trả về (dòng, mã trường) cho mục so sánh chỉ số, song song với nhau như `ReportSection`."""
    base = portfolio.base_currency
    code = REPORT_BENCHMARK_BY_BASE.get(base)
    if code is None:
        return [("Chỉ số chuẩn", NO_DEFAULT_TEXT.format(base=base))], [None]
    try:
        _bench, metrics, formatted = _compute(
            db, portfolio=portfolio, code=code, period_start=period_start, period_end=period_end, now=now
        )
    except ApiError as exc:
        return [("Chỉ số chuẩn", code), ("Trạng thái", f"không tính được ({exc.code})")], [None, None]

    rows: list[tuple[str, str]] = [("Chỉ số chuẩn", code), ("Trạng thái tổng", metrics.status)]
    fields: list[str | None] = [None, None]
    for label, key, field_id, status_key in _ROWS:
        if key == "observations":
            value = str(metrics.observations)
        else:
            value = formatted[key]
        status = metrics.statuses.get(status_key) if key not in ("twr_portfolio", "twr_benchmark") else metrics.status
        reason = metrics.reasons.get(status_key) if key not in ("twr_portfolio", "twr_benchmark") else metrics.reason
        if key == "observations":
            rows.append((label, value))
        else:
            rows.append((label, _value_text(value, status, reason)))
        fields.append(field_id)
    return rows, fields
