"""Chuẩn bị phép đo QĐ-9 v2 với sổ hai tiền và hai sàn.

Từ backend, đặt PYTHONPATH=. rồi chạy:
    uv run --locked python ../docs/tv3/v2/qd9_multicurrency.py --runs 3

Chế độ --smoke chỉ kiểm đường chạy của script. Đo HTTP và sinh báo cáo
thuộc lượt tích hợp với gói T38 và được ghi riêng.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from app.analytics.fees_vn import FeeSchedule
from app.analytics.fx_convert import FxRate
from app.analytics.multicurrency import Book, Event, Listing

D = Decimal


def build_workload(session_count, transaction_count):
    first = date(2021, 1, 4)
    sessions = []
    day = first
    while len(sessions) < session_count:
        if day.weekday() < 5:
            sessions.append(day)
        day += timedelta(days=1)

    listings = {"VMOCK": Listing("VMOCK", "XSTC", "VND"), "UMOCK": Listing("UMOCK", "XNYS", "USD")}
    trading = {mic: frozenset(sessions) for mic in ("XSTC", "XNYS")}
    fees = [FeeSchedule("XSTC", "DEMO", D(".0015"), D(".0015"), D(0), D(".001"), first)]
    rates = [FxRate("USD", "VND", first + timedelta(days=offset), D(25_000 + offset % 41))
             for offset in range(0, (sessions[-1] - first).days + 1, 5)]
    prices = {}
    for step, session in enumerate(sessions):
        prices[("VMOCK", session)] = D(23_000 + step % 180)
        prices[("UMOCK", session)] = D(95 + step % 20)
    events = [
        Event(1, first, "deposit", currency="VND", amount=D(1_000_000_000)),
        Event(2, first, "deposit", currency="USD", amount=D(100_000)),
    ]
    for index in range(transaction_count - 2):
        price_day = sessions[index * (session_count - 1) // (transaction_count - 2)]
        symbol = "VMOCK" if index % 2 == 0 else "UMOCK"
        quantity = D(100) if symbol == "VMOCK" else D(1)
        events.append(Event(index + 3, price_day, "buy", symbol=symbol,
                            quantity=quantity, price=prices[(symbol, price_day)]))
    return sessions, listings, trading, fees, rates, prices, events


def run_engine(workload):
    sessions, listings, trading, fees, rates, prices, events = workload
    cutoff = 0
    first_nav = last_nav = peak = None
    max_drawdown = D(0)
    for day in sessions:
        while cutoff < len(events) and events[cutoff].trade_date <= day:
            cutoff += 1
        book = Book("VND", listings, fees, rates, trading).replay(events[:cutoff])
        snapshot = book.valuate(day, prices)
        if snapshot.status != "ok" or snapshot.nav is None or snapshot.nav <= 0:
            raise RuntimeError(f"NAV không hợp lệ tại {day}")
        last_nav = snapshot.nav
        if first_nav is None:
            first_nav = last_nav
        peak = last_nav if peak is None else max(peak, last_nav)
        max_drawdown = max(max_drawdown, (peak - last_nav) / peak)
    assert first_nav is not None and last_nav is not None
    return {"nav_close": str(last_nav), "twr": str(last_nav / first_nav - 1), "mdd": str(max_drawdown)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.runs < 3:
        parser.error("--runs must be at least 3")
    session_count, transaction_count = (20, 12) if args.smoke else (1260, 500)
    workload = build_workload(session_count, transaction_count)
    started = perf_counter()
    expected = run_engine(workload)
    warmup = perf_counter() - started
    runs = []
    for _ in range(args.runs):
        started = perf_counter()
        actual = run_engine(workload)
        runs.append(round(perf_counter() - started, 6))
        if actual != expected:
            raise RuntimeError("Ket qua engine thay doi giua cac luot")
    middle = median(runs)
    result = {
        "scope": "smoke" if args.smoke else "qd9_v2_engine",
        "sessions": session_count, "transactions": transaction_count,
        "exchanges": ["XSTC", "XNYS"], "currencies": ["VND", "USD"], "warmup_s": round(warmup, 6),
        "runs_s": runs, "median_s": middle, "threshold_s": None if args.smoke else 20,
        "passed": None if args.smoke else middle <= 20, "checkpoints": expected,
    }
    if args.out:
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 1 if not args.smoke and middle > 20 else 0


if __name__ == "__main__":
    raise SystemExit(main())
