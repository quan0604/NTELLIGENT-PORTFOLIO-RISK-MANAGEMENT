#!/usr/bin/env python3
"""QĐ-9 v2 · chốt điểm mở 1: đối chiếu NAV/TWR/MDD của HTTP với engine độc lập trên CÙNG dữ liệu trong DB.

Engine ở đây là `app.analytics.multicurrency.Book` dựng lại từ các dòng giao dịch, giá, tỷ giá và biểu phí đọc
trực tiếp từ DB thử (không dùng checkpoint của `qd9_multicurrency.py`, vì checkpoint đó dùng lịch ngày thường và
không dời 8 lệnh UMOCK). Không gọi API, không đọc số đo HTTP ở đây; so sánh làm ở bước sau.

Ba lượt tính, tất cả đọc từ cùng DB hoặc từ bộ dựng checkpoint:
- A (chính): sự kiện trong DB (đã dời 8 lệnh mua UMOCK sang phiên XNYS kế tiếp), lịch = hợp của phiên XSTC và
  XNYS, cùng tập ngày mà HTTP dùng cho chuỗi NAV. So với HTTP.
- B: cùng sự kiện trong DB, lịch ngày thường (như engine). Tách ảnh hưởng của lịch.
- C: bộ dựng checkpoint `build_workload(1260, 500)` (không đọc DB), lịch ngày thường. Phải khớp checkpoint
  `qd9-engine-v2-raw.json` để chứng minh khung chạy đúng.

Chỉ số: NAV cuối, TWR = NAV cuối / NAV đầu − 1, MDD trên đường NAV theo ngày. Cũng tính MDD theo chuỗi lợi suất
ngày (công thức của `analytics_v2._max_drawdown`) để kiểm đồng nhất.

Chạy từ backend, sau khi nạp DB (đặt DATABASE_URL trong môi trường, không ghi vào Git):
    $env:PYTHONPATH = "."
    uv run --locked python ../docs/tv3/v2/qd9_chot_doi_chieu.py --portfolio-id <uuid> --out ../docs/tv3/v2/nghiem-thu/qd9-chot-doi-chieu-raw.json
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from qd9_multicurrency import build_workload, run_engine  # noqa: E402

from app.analytics.fees_vn import FeeSchedule as EngineFee  # noqa: E402
from app.analytics.fx_convert import FxRate as EngineRate  # noqa: E402
from app.analytics.multicurrency import Book, Event, Listing  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.models import Asset, FeeSchedule, FxRate, PriceHistory, Portfolio, Transaction, TradingCalendar  # noqa: E402
from app.db.session import session_factory_for  # noqa: E402
from app.services.calendar import xnys_sessions_through  # noqa: E402

AS_OF = date(2025, 10, 31)
FIRST = date(2021, 1, 4)
HTTP_VALUES = {"nav_close": "3564026833", "twr_percent": "1.83", "mdd_percent": "3.26"}


def _q(value: Decimal, currency: str) -> Decimal:
    """Đưa số về đúng số chữ số thập phân của tiền (VND 0, USD 2) để sổ không từ chối vì số 0 thừa trong DB."""
    if value == value.to_integral_value() and currency == "VND":
        return value.quantize(Decimal("1"))
    return value.quantize(Decimal("0.01")) if currency == "USD" else value


def _weekdays(first: date, last: date) -> frozenset[date]:
    out, day = [], first
    while day <= last:
        if day.weekday() < 5:
            out.append(day)
        day += timedelta(days=1)
    return frozenset(out)


def _metrics(navs: list[Decimal]) -> dict[str, str]:
    """NAV cuối, TWR, MDD theo đường NAV và MDD theo chuỗi lợi suất ngày (như analytics_v2)."""
    first, last = navs[0], navs[-1]
    peak = navs[0]
    mdd_path = Decimal(0)
    for nav in navs:
        peak = max(peak, nav)
        mdd_path = max(mdd_path, (peak - nav) / peak)
    index = peak_r = Decimal(1)
    dd_chain = Decimal(0)
    for prev, cur in zip(navs, navs[1:]):
        index *= cur / prev
        peak_r = max(peak_r, index)
        dd_chain = max(dd_chain, (peak_r - index) / peak_r)
    return {
        "nav_close": str(last),
        "twr": str(last / first - 1),
        "mdd_path": str(mdd_path),
        "mdd_chain": str(dd_chain),
        "valuation_days": len(navs),
    }


def _run_book(days, events, listings, fee_schedules, rates, prices, sessions) -> list[Decimal]:
    """Đúng khuôn của `run_engine`: mỗi ngày dựng lại sổ từ các sự kiện đến ngày đó (theo ngày giao dịch, số thứ tự)."""
    ordered = sorted(events, key=lambda e: (e.trade_date, e.sequence))
    navs: list[Decimal] = []
    for day in days:
        cut = [e for e in ordered if e.trade_date <= day]
        book = Book("VND", listings, fee_schedules, rates, sessions).replay(cut)
        snap = book.valuate(day, prices)
        if snap.status != "ok" or snap.nav is None or snap.nav <= 0:
            raise RuntimeError(f"NAV không hợp lệ tại {day}: {snap.status} {snap.reason}")
        navs.append(snap.nav)
    return navs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--portfolio-id", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    url = get_settings().require_database_url()
    factory = session_factory_for(url)
    now = datetime.now(UTC)
    with factory() as db:
        pf = db.get(Portfolio, uuid.UUID(args.portfolio_id))
        if pf is None:
            raise SystemExit("Không thấy danh mục.")
        assets = {a.id: a for a in db.scalars(select(Asset))}
        listings = {a.symbol: Listing(a.symbol, a.exchange, a.currency) for a in assets.values()}
        txs = list(db.scalars(select(Transaction).where(Transaction.portfolio_id == pf.id).order_by(Transaction.sequence)))
        events, stored_fee_sum = [], Decimal(0)
        for t in txs:
            if t.type == "deposit":
                events.append(Event(t.sequence, t.trade_date, "deposit", currency=t.currency, amount=_q(Decimal(t.amount), t.currency)))
                continue
            a = assets[t.asset_id]
            qty = Decimal(t.quantity)
            events.append(Event(t.sequence, t.trade_date, "buy", symbol=a.symbol,
                                quantity=qty.quantize(Decimal("1")) if qty == qty.to_integral_value() else qty,
                                price=_q(Decimal(t.price), a.currency)))
            stored_fee_sum += Decimal(t.fee)
        fee_schedules = [
            EngineFee(r.exchange_mic, r.broker_code, Decimal(r.buy_fee_rate), Decimal(r.sell_fee_rate),
                      Decimal(r.min_fee), Decimal(r.sell_tax_rate), r.effective_from)
            for r in db.scalars(select(FeeSchedule))
        ]
        rates = [EngineRate(r.base, r.quote, r.rate_date, Decimal(r.rate)) for r in db.scalars(select(FxRate))]
        prices = {}
        for p in db.scalars(select(PriceHistory).where(PriceHistory.session_date <= AS_OF)):
            prices[(assets[p.asset_id].symbol, p.session_date)] = _q(Decimal(p.close), assets[p.asset_id].currency)
        xstc = frozenset(
            r for r in db.scalars(select(TradingCalendar.session_date).where(TradingCalendar.calendar_id == "XSTC"))
            if FIRST <= r <= AS_OF
        )
    xnys = frozenset(d for d in xnys_sessions_through(AS_OF, now) if FIRST <= d <= AS_OF)
    union_days = sorted(xstc | xnys)
    weekdays = sorted(_weekdays(FIRST, AS_OF))
    sessions_db = {"XSTC": xstc, "XNYS": xnys}
    sessions_week = {"XSTC": frozenset(weekdays), "XNYS": frozenset(weekdays)}

    navs_a = _run_book(union_days, events, listings, fee_schedules, rates, prices, sessions_db)
    run_a = _metrics(navs_a)
    navs_b = _run_book(weekdays, events, listings, fee_schedules, rates, prices, sessions_week)
    run_b = _metrics(navs_b)

    cw = build_workload(1260, 500)
    checkpoint = run_engine(cw)
    sessions_c, listings_c, trading_c, fees_c, rates_c, prices_c, events_c = cw
    navs_c = _run_book(sessions_c, events_c, listings_c, fees_c, rates_c, prices_c, trading_c)
    run_c = _metrics(navs_c)

    # Lệch giữa sổ DB (đã dời lệnh) và checkpoint, theo từng ngày trên cùng lịch ngày thường.
    by_seq = {e.sequence: e for e in events_c}
    moved = [
        {"sequence": e.sequence, "symbol": e.symbol, "checkpoint_date": by_seq[e.sequence].trade_date.isoformat(),
         "db_date": e.trade_date.isoformat(), "price": str(e.price)}
        for e in events if e.type == "buy" and by_seq[e.sequence].trade_date != e.trade_date
    ]
    diff_days = [
        (day, a, c) for day, a, c in zip(weekdays, navs_b, navs_c) if a != c
    ]
    daily_diff = {
        "moved_buys": moved,
        "days_compared": len(weekdays),
        "days_with_nav_diff": len(diff_days),
        "first_diff_day": diff_days[0][0].isoformat() if diff_days else None,
        "last_diff_day": diff_days[-1][0].isoformat() if diff_days else None,
        "max_abs_diff_vnd": str(max((abs(a - c) for _, a, c in diff_days), default=Decimal(0))),
        "nav_first_db": str(navs_b[0]),
        "nav_first_checkpoint": str(navs_c[0]),
    }

    def pct(text: str) -> str:
        return str((Decimal(text) * 100).quantize(Decimal("0.01")))

    compare = {
        "http": HTTP_VALUES,
        "run_a_db_union": {
            "nav_close_rounded_vnd": str(Decimal(run_a["nav_close"]).quantize(Decimal("1"))),
            "nav_diff_vnd": str(Decimal(run_a["nav_close"]).quantize(Decimal("1")) - Decimal(HTTP_VALUES["nav_close"])),
            "twr_percent_2dp": pct(run_a["twr"]),
            "mdd_percent_2dp": pct(run_a["mdd_path"]),
            "mdd_chain_percent_2dp": pct(run_a["mdd_chain"]),
            "twr_diff_percent_2dp": str(Decimal(pct(run_a["twr"])) - Decimal(HTTP_VALUES["twr_percent"])),
            "mdd_diff_percent_2dp": str(Decimal(pct(run_a["mdd_path"])) - Decimal(HTTP_VALUES["mdd_percent"])),
        },
    }
    out = {
        "scope": "qd9_v2_chot_doi_chieu",
        "as_of": AS_OF.isoformat(),
        "first_day": FIRST.isoformat(),
        "is_simulated": True,
        "db_events": {
            "transactions": len(txs),
            "buys": sum(1 for t in txs if t.type == "buy"),
            "stored_fee_sum": str(stored_fee_sum),
        },
        "calendar_days": {"union": len(union_days), "xstc": len(xstc), "xnys": len(xnys), "weekday": len(weekdays)},
        "run_a_db_union": run_a,
        "run_b_db_weekday": run_b,
        "run_c_checkpoint_builder": run_c,
        "daily_diff_db_vs_checkpoint": daily_diff,
        "checkpoint_run_engine": checkpoint,
        "compare_to_http": compare,
        "generated_at": now.isoformat(timespec="seconds"),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(compare, indent=2, ensure_ascii=False))
    print(json.dumps({"run_b": run_b, "run_c": run_c, "checkpoint": checkpoint,
                      "daily_diff": {k: v for k, v in daily_diff.items() if k != "moved_buys"},
                      "moved_buys": moved}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
