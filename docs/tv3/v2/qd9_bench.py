#!/usr/bin/env python3
"""QĐ-9 v2 · đo hiệu năng tầng engine (không qua HTTP, không DB).

Tải theo T18/T12-R1: 500 giao dịch × 1.260 phiên, 3 mã trên 2 sàn; chiều đa tiền tệ thể hiện bằng 2 mức giá
(USD và VND, thang giá khác nhau) để phép tính chạm cả số lớn. Base USD. Đo đường engine nặng nhất mà API dùng:
`calculate_performance` (tái định giá từng phiên + TWR) rồi `calculate_risk_metrics` (volatility/Sharpe/MDD).

Quy trình: một lượt làm nóng + ít nhất 3 lượt đo tuần tự; báo mọi lượt và TRUNG VỊ (ngưỡng QĐ-9 ≤ 20 giây).

    cd backend
    $env:PYTHONPATH = "."
    uv run --locked python ../docs/tv3/v2/qd9_bench.py --runs 3

Ghi kết quả JSON ra --out nếu đặt. In bảng tóm tắt ra stdout.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.analytics.performance import calculate_performance
from app.analytics.risk import calculate_risk_metrics

SYMBOLS = [
    ("AAA", "XNAS", "USD", 0),
    ("BBB", "XNAS", "USD", 1),
    ("CCC", "XHOSE", "VND", 2),
]
SESSIONS = 1260
TRANSACTIONS = 500


def sessions_weekdays(count: int, start: date = date(2021, 1, 4)) -> list[date]:
    out: list[date] = []
    day = start
    while len(out) < count:
        if day.weekday() < 5:
            out.append(day)
        day += timedelta(days=1)
    return out


def close_cents(j: int, i: int, currency: str) -> Decimal:
    """Giá đóng cửa tất định theo công thức T18. VND dùng thang lớn hơn để chạm số nhiều chữ số."""
    base = 10000 if currency == "USD" else 250000
    value = base + 23 * j + i + (40 + j) * (((i * (j + 3)) % 17) - 8)
    return Decimal(value) if currency == "VND" else Decimal(value) / Decimal(100)


def build_prices(sessions: list[date]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for j, (symbol, _mic, currency, _idx) in enumerate(SYMBOLS):
        for i, session in enumerate(sessions):
            rows.append({"symbol": symbol, "session_date": session, "close": close_cents(j, i, currency)})
    return rows


def build_transactions(sessions: list[date], prices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    price_by = {(row["symbol"], row["session_date"]): row["close"] for row in prices}
    rows: list[dict[str, Any]] = [
        {"type": "deposit", "trade_date": sessions[0], "amount": Decimal("100000000"), "sequence": 1},
    ]
    # 499 giao dịch mua trải trên các phiên, mỗi mã một lượng nhỏ; tiền nạp lớn nên luôn đủ.
    for k in range(TRANSACTIONS - 1):
        symbol = SYMBOLS[k % len(SYMBOLS)][0]
        session = sessions[(7 * k + 1) % len(sessions)]
        rows.append({
            "type": "buy",
            "trade_date": session,
            "symbol": symbol,
            "quantity": Decimal("1"),
            "price": price_by[(symbol, session)],
            "fee": Decimal("0"),
            "sequence": k + 2,
        })
    return rows


def run_once(transactions: list[dict[str, Any]], prices: list[dict[str, Any]], sessions: list[date]) -> float:
    started = time.perf_counter()
    performance = calculate_performance(
        transactions,
        xnys_sessions=sessions,
        prices=prices,
        period_start=sessions[0],
        period_end=sessions[-1],
        as_of=sessions[-1],
    )
    calculate_risk_metrics(performance)
    return time.perf_counter() - started


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)

    sessions = sessions_weekdays(SESSIONS)
    prices = build_prices(sessions)
    transactions = build_transactions(sessions, prices)

    warm = run_once(transactions, prices, sessions)
    timings = [run_once(transactions, prices, sessions) for _ in range(max(3, args.runs))]
    median = statistics.median(timings)
    result = {
        "load": {
            "sessions": len(sessions),
            "symbols": len(SYMBOLS),
            "exchanges": len({s[1] for s in SYMBOLS}),
            "currencies": sorted({s[2] for s in SYMBOLS}),
            "transactions": len(transactions),
            "engine": ["calculate_performance", "calculate_risk_metrics"],
        },
        "warmup_s": round(warm, 6),
        "runs_s": [round(t, 6) for t in timings],
        "median_s": round(median, 6),
        "threshold_s": 20.0,
        "pass": median <= 20.0,
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))