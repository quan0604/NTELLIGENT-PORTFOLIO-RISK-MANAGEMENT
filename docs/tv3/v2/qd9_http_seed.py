"""Nạp dữ liệu QĐ-9 v2 cho phép đo HTTP: một người dùng thử, một danh mục đa tiền hai sàn.

Tải lấy nguyên từ `qd9_multicurrency.build_workload(1260, 500)`: 2 mã VMOCK (XSTC/VND) và UMOCK (XNYS/USD),
1.260 phiên giá cho mỗi mã, tỷ giá USD/VND mỗi 5 ngày, 500 giao dịch (nạp VND, nạp USD, 498 mua).
Dữ liệu là MÔ PHỎNG (source='fixture', is_simulated=true). Không có dữ liệu thật.

Khác biệt có chủ đích so với engine-level (ghi rõ trong hồ sơ):
- Phí mua của VMOCK được tính lúc ghi theo cùng công thức engine (fees_vn), vì `_event_of` đọc phí đã lưu.
- Lịch XSTC là các ngày thường (như engine). Lịch XNYS trong HTTP là lịch thật (exchange_calendars), nên một lệnh
  mua UMOCK rơi vào ngày nghỉ của Mỹ được dời sang phiên XNYS kế tiếp (giữ nguyên giá); số lệnh bị dời được in ra.

Idempotent: chạy lại không nhân đôi dữ liệu. Chạy trong backend với DATABASE_URL trỏ vào DB thử:

    cd backend
    $env:PYTHONPATH = "."
    uv run --locked python ../docs/tv3/v2/qd9_http_seed.py

Mật khẩu người dùng thử đọc từ biến môi trường QD9_HTTP_PASSWORD (chỉ dùng khi tạo người dùng; không in ra).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from qd9_multicurrency import build_workload  # noqa: E402

from app.analytics.fees_vn import FeeScheduleNotFound, broker_fee, round_api, select_schedule  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import (  # noqa: E402
    Asset,
    FeeSchedule,
    FxRate,
    PriceHistory,
    Portfolio,
    Transaction,
    TradingCalendar,
    User,
)
from app.db.session import session_factory_for  # noqa: E402
from app.services import analytics_v2, benchmark as benchmark_service, demo_benchmark_seed  # noqa: E402
from app.services.calendar import xnys_sessions_through  # noqa: E402

DEFAULT_EMAIL = "qd9-http-user@example.com"
PORTFOLIO_NAME = "QĐ-9 HTTP đa tiền (mô phỏng)"
SESSIONS, TRANSACTIONS = 1260, 500
CHUNK = 500


def _insert_ignore(db, model, rows: list[dict], index_elements: list[str]) -> None:
    for start in range(0, len(rows), CHUNK):
        stmt = pg_insert(model).values(rows[start : start + CHUNK])
        db.execute(stmt.on_conflict_do_nothing(index_elements=index_elements))


def _asset(db, *, symbol: str, name: str, mic: str, currency: str, lot: int) -> Asset:
    asset = db.scalar(select(Asset).where(Asset.symbol == symbol, Asset.exchange == mic))
    if asset is None:
        asset = Asset(
            symbol=symbol,
            name=name,
            asset_type="stock",
            currency=currency,
            exchange=mic,
            is_active=True,
            lot_size=lot,
        )
        db.add(asset)
        db.flush()
    return asset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", default=DEFAULT_EMAIL)
    args = parser.parse_args()

    url = get_settings().require_database_url()
    sessions, _listings, _trading, fees, rates, prices, events = build_workload(SESSIONS, TRANSACTIONS)
    first, last = sessions[0], sessions[-1]
    now = datetime.now(UTC)
    xnys_days = set(xnys_sessions_through(last, now))
    xnys_sorted = sorted(xnys_days)

    summary: dict = {"sessions": len(sessions), "transactions_target": TRANSACTIONS}
    factory = session_factory_for(url)
    with factory() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == args.email.lower()))
        if user is None:
            password = os.environ.get("QD9_HTTP_PASSWORD", "")
            if len(password) < 12:
                raise SystemExit("Thiếu QD9_HTTP_PASSWORD (từ 12 ký tự) để tạo người dùng thử.")
            user = User(
                email=args.email,
                password_hash=hash_password(password),
                display_name="QĐ-9 HTTP (mô phỏng)",
                role="user",
                is_active=True,
            )
            db.add(user)
            db.flush()
            summary["user"] = "created"
        else:
            summary["user"] = "exists"

        vmock = _asset(db, symbol="VMOCK", name="Mã mô phỏng VN (QĐ-9 HTTP)", mic="XSTC", currency="VND", lot=100)
        umock = _asset(db, symbol="UMOCK", name="Mã mô phỏng Mỹ (QĐ-9 HTTP)", mic="XNYS", currency="USD", lot=1)
        asset_of = {"VMOCK": vmock, "UMOCK": umock}

        _insert_ignore(
            db,
            TradingCalendar,
            [{"calendar_id": "XSTC", "session_date": day, "is_half_day": False} for day in sessions],
            ["calendar_id", "session_date"],
        )
        _insert_ignore(
            db,
            FeeSchedule,
            [
                {
                    "exchange_mic": item.exchange_mic,
                    "broker_code": item.broker_code,
                    "buy_fee_rate": item.buy_rate,
                    "sell_fee_rate": item.sell_rate,
                    "min_fee": item.min_fee,
                    "sell_tax_rate": item.sell_tax_rate,
                    "effective_from": item.effective_from,
                    "is_simulated": True,
                }
                for item in fees
            ],
            ["exchange_mic", "broker_code", "effective_from"],
        )
        _insert_ignore(
            db,
            FxRate,
            [
                {
                    "base": rate.base,
                    "quote": rate.quote,
                    "rate_date": rate.rate_date,
                    "rate": rate.rate,
                    "source": "fixture",
                    "is_simulated": True,
                }
                for rate in rates
            ],
            ["base", "quote", "rate_date"],
        )
        _insert_ignore(
            db,
            PriceHistory,
            [
                {
                    "asset_id": asset_of[symbol].id,
                    "session_date": day,
                    "close": close,
                    "source": "fixture",
                    "is_simulated": True,
                    "currency": asset_of[symbol].currency,
                }
                for (symbol, day), close in prices.items()
            ],
            ["asset_id", "session_date"],
        )
        summary["calendar_rows"] = len(sessions)
        summary["fee_rows_seeded"] = len(fees)
        summary["fx_rows"] = len(rates)
        summary["price_rows"] = len(prices)

        portfolio = db.scalar(
            select(Portfolio).where(Portfolio.user_id == user.id, func.lower(Portfolio.name) == PORTFOLIO_NAME.lower())
        )
        if portfolio is None:
            portfolio = Portfolio(
                user_id=user.id,
                name=PORTFOLIO_NAME,
                description="Dữ liệu mô phỏng cho phép đo QĐ-9 v2 (HTTP).",
                base_currency="VND",
                kind="real",
                last_sequence=0,
                created_at=now,
                updated_at=now,
            )
            db.add(portfolio)
            db.flush()

        existing = db.scalar(select(func.count(Transaction.id)).where(Transaction.portfolio_id == portfolio.id))
        if existing == 0:
            shifted = 0
            rows: list[Transaction] = []
            for seq, event in enumerate(events, start=1):
                if event.type == "deposit":
                    rows.append(
                        Transaction(
                            portfolio_id=portfolio.id,
                            sequence=seq,
                            trade_date=event.trade_date,
                            type="deposit",
                            amount=event.amount,
                            fee=Decimal("0"),
                            tax=Decimal("0"),
                            currency=event.currency,
                            created_by=user.id,
                            source="manual",
                            note="QĐ-9 HTTP nạp",
                        )
                    )
                    continue
                asset = asset_of[event.symbol]
                trade_date = event.trade_date
                if asset.exchange == "XNYS" and trade_date not in xnys_days:
                    trade_date = next(day for day in xnys_sorted if day >= trade_date)
                    shifted += 1
                gross = event.quantity * event.price
                schedule = _schedule_or_none(fees, asset.exchange, event.trade_date)
                fee = round_api(broker_fee(gross, schedule, sell=False), asset.currency) if schedule else Decimal("0")
                rows.append(
                    Transaction(
                        portfolio_id=portfolio.id,
                        sequence=seq,
                        trade_date=trade_date,
                        type="buy",
                        asset_id=asset.id,
                        quantity=event.quantity,
                        price=event.price,
                        fee=fee,
                        tax=Decimal("0"),
                        currency=asset.currency,
                        created_by=user.id,
                        source="manual",
                        note="QĐ-9 HTTP mua",
                    )
                )
            db.add_all(rows)
            db.flush()
            portfolio.last_sequence = len(rows)
            summary["transactions_inserted"] = len(rows)
            summary["buys_shifted_to_xnys_session"] = shifted
        elif existing == TRANSACTIONS:
            summary["transactions_inserted"] = 0
            summary["transactions_existing"] = existing
        else:
            raise SystemExit(f"Danh mục có {existing} giao dịch, không khớp {TRANSACTIONS}. Dọn DB thử rồi chạy lại.")

        # Chỉ số so sánh (mô phỏng) cho endpoint /benchmark. Dùng đúng hai hàm benchmark của seed-markets, không chạm
        # biểu phí hay lịch khác. Giá chỉ số cao hơn ngày chốt đo nên mọi phép đo truyền as_of tường minh.
        summary["benchmark_assets"] = benchmark_service.seed_demo_benchmarks(db)
        summary["benchmark_price_rows_inserted"] = demo_benchmark_seed.seed_benchmark_prices(db, now=now)

        summary["portfolio_id"] = str(portfolio.id)
        summary["base_currency"] = portfolio.base_currency
        summary["uses_v2_read"] = analytics_v2.uses_v2_read(db, portfolio)
        if not summary["uses_v2_read"]:
            db.rollback()
            raise SystemExit("uses_v2_read = false: danh mục không chọn đường v2.")
        db.commit()

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _schedule_or_none(fees, mic: str, trade_date: date):
    try:
        return select_schedule(fees, trade_date, exchange_mic=mic)
    except FeeScheduleNotFound:  # engine coi như không có biểu phí (fee = 0)
        return None


if __name__ == "__main__":
    raise SystemExit(main())
