"""Lệnh quản trị từ dòng lệnh (D18).

    uv run --locked python -m app.cli create-admin --email <email>

    uv run --locked python -m app.cli import-prices --file <đường dẫn csv> [--simulated]

    uv run --locked python -m app.cli seed-assets --file <đường dẫn json>

    uv run --locked python -m app.cli seed-instruments

    uv run --locked python -m app.cli match-paper-orders [--as-of YYYY-MM-DD]

    uv run --locked python -m app.cli evaluate-alerts [--as-of YYYY-MM-DD] [--observations <tệp json>]

Nạp danh mục mã dùng chung (bảng assets) từ tệp JSON có khóa assets[], idempotent. Chạy trước import-prices.
match-paper-orders và evaluate-alerts chạy lại an toàn: không ghi trùng lệnh, sổ hay thư. Tệp --observations
đánh dấu dữ liệu là mô phỏng (is_simulated).

Nạp CSV giá lịch sử T06 vào PostgreSQL (DATABASE_URL). --simulated đánh dấu is_simulated = true,
bắt buộc cho dòng source=fixture. Mã thoát: 0 success, 1 partial hoặc failed, 2 cấu hình, 3 lỗi ghi.

Mật khẩu đọc từ biến môi trường ADMIN_PASSWORD, nếu không có thì nhắc nhập (không hiển thị).
Không nhận mật khẩu qua tham số dòng lệnh và không in mật khẩu ra màn hình.
Không có tài khoản hay mật khẩu quản trị mặc định.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import uuid
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.clock import get_now
from app.core.config import ConfigurationError, get_settings
from app.core.errors import ApiError
from app.core.security import hash_password
from app.services import benchmark as benchmark_service
from app.services import imports as import_service
from app.services.economic_calendar import seed_economic_events
from app.db.models import User
from app.db.session import session_factory_for
from app.market_data.calendar import load_demo_calendar
from app.market_data.catalog import DATA_DIR as MARKET_DATA_DIR
from app.market_data import instruments as instrument_seed
from app.market_data.catalog import load_demo_catalog
from app.market_data.service import run_csv_import
from app.market_data.synthetic import seed_market_history
from app.market_data.types import PriceKey
from app.services import alerts as alerts_service
from app.services import assets as assets_service
from app.services import demo_benchmark_seed
from app.services import markets as markets_service
from app.services.auth import default_display_name, normalize_email, password_policy_details


def create_admin(email: str) -> int:
    normalized = normalize_email(email)
    password = os.environ.get("ADMIN_PASSWORD")
    if password is None:
        password = getpass.getpass("Mật khẩu quản trị viên (không hiển thị): ")

    details = password_policy_details(password, normalized)
    if details:
        for item in details:
            print(f"Mật khẩu không hợp lệ: {item['message']}", file=sys.stderr)
        return 1

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        factory = session_factory_for(url)
        with factory() as db:
            exists = db.scalar(select(User.id).where(func.lower(User.email) == normalized))
            if exists is not None:
                print("Email này đã có tài khoản. Không thay đổi tài khoản hiện có.", file=sys.stderr)
                return 1
            now = get_now()
            db.add(
                User(
                    id=uuid.uuid4(),
                    email=normalized,
                    password_hash=hash_password(password),
                    display_name=default_display_name(normalized),
                    role="admin",
                    is_active=True,
                    failed_login_count=0,
                    locked_until=None,
                    last_login_at=None,
                    created_at=now,
                    updated_at=now,
                )
            )
            db.commit()
    except SQLAlchemyError:
        # Không in lỗi SQLAlchemy: thông điệp có thể chứa tham số câu lệnh (QA-202).
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(f"Đã tạo tài khoản quản trị viên: {normalized}")
    return 0


def import_prices(path: str, *, simulated: bool) -> int:
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        csv_text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        print("Không đọc được tệp CSV (cần mã hóa UTF-8).", file=sys.stderr)
        return 2

    catalog = load_demo_catalog()
    calendar = load_demo_calendar()
    expected = [
        PriceKey(symbol=symbol, session_date=session)
        for symbol in catalog
        for session in sorted(calendar.sessions)
    ]
    try:
        with session_factory_for(url)() as db:
            report = run_csv_import(
                db,
                csv_text=csv_text,
                catalog=catalog,
                calendar=calendar,
                is_simulated=simulated,
                expected_pairs=expected,
            )
    except (SQLAlchemyError, ValueError, LookupError) as exc:
        # Chỉ in tên loại lỗi: thông điệp SQLAlchemy có thể chứa tham số câu lệnh.
        print(f"Không nạp được giá ({type(exc).__name__}). Xem bảng price_sync_runs.", file=sys.stderr)
        return 3

    counts = report.counts
    print(
        f"run_id={report.run_id} status={report.status} inserted={counts.inserted} "
        f"updated={counts.updated} unchanged={counts.unchanged} rejected_lines={report.rejected_lines} "
        f"missing={len(report.missing)}"
    )
    for issue in report.rejected_issues:
        print(f"  dòng {issue.line_number}: {issue.code}: {issue.message}")
    for pair in report.missing:
        print(f"  thiếu: {pair.symbol} {pair.session_date.isoformat()}")
    return 0 if report.status == "success" else 1


def seed_assets(path: Path) -> int:
    try:
        items = assets_service.load_seed_file(path)
    except assets_service.SeedError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        with session_factory_for(url)() as db:
            count = assets_service.upsert_assets(db, items)
            db.commit()
    except SQLAlchemyError:
        # Không in lỗi SQLAlchemy: thông điệp có thể chứa tham số câu lệnh (QA-202).
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(f"Đã nạp {count} mã vào danh mục tài sản.")
    return 0


def seed_markets(now_override: object | None = None) -> int:
    """Nạp lịch VN, biểu phí, 20 mã VN và giá fixture (đều mô phỏng). Idempotent."""
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        with session_factory_for(url)() as db:
            now = now_override or get_now()
            counts = markets_service.seed_market_demo(db, now=now)
            db.commit()
            templates = import_service.seed_import_templates(db)
            benchmarks = benchmark_service.seed_demo_benchmarks(db)
            benchmark_prices = demo_benchmark_seed.seed_benchmark_prices(db, now=now)
            db.commit()
    except (SQLAlchemyError, ValueError, LookupError):
        print("Không nạp được dữ liệu thị trường demo. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(
        f"Đã nạp lịch {counts['trading_calendars']} dòng, biểu phí {counts['fee_schedules']} dòng, "
        f"{counts['assets']} mã, giá {counts['price_inserted']} thêm mới, {counts['price_updated']} cập nhật, "
        f"{counts['price_unchanged']} không đổi; mẫu nhập {templates['templates']} thêm mới; "
        f"chỉ số mô phỏng {benchmarks['benchmarks']} thêm mới, {benchmark_prices} giá chỉ số thêm mới."
    )
    return 0


def sync_fx(path: Path | None, as_of: date | None) -> int:
    """Chạy đồng bộ tỷ giá một lượt từ fixture. Mã thoát: 0 success, 1 partial hoặc failed, 2 cấu hình, 3 lỗi ghi, 4 đang chạy."""
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    provider = markets_service.FixtureFxProvider(path or markets_service.FX_RATES_PATH)
    day = as_of or get_now().date()
    try:
        with session_factory_for(url)() as db:
            result = markets_service.run_fx_sync(db, provider, as_of=day)
            db.commit()
    except markets_service.FxSyncBusy:
        print("Đang có một lượt đồng bộ tỷ giá khác (sync_already_running).", file=sys.stderr)
        return 4
    except (SQLAlchemyError, ValueError) as exc:
        print(f"Không ghi được tỷ giá ({type(exc).__name__}). Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(
        f"run_id={result.run_id} status={result.status} as_of={result.as_of.isoformat()} "
        f"inserted={result.inserted} updated={result.updated} unchanged={result.unchanged} "
        f"rejected={result.rejected}"
    )
    return 0 if result.status == "success" else 1


def run_product_job(job: str, *, as_of: date | None, observations: Path | None) -> int:
    """Chạy khớp lệnh giấy hoặc đánh giá cảnh báo một lượt. Mã thoát: 0 success, 1 failed, 2 cấu hình/đầu vào, 3 lỗi ghi."""
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    from app.worker import run_once

    try:
        result = run_once(job=job, as_of=as_of, feed_path=observations, database_url=url)
    except (ValueError, OSError) as exc:
        # Lỗi đầu vào (tệp quan sát sai, không có phiên để chốt): chỉ in thông điệp đã được kiểm soát.
        print(f"Đầu vào không hợp lệ: {exc}", file=sys.stderr)
        return 2
    except ApiError:
        print("Không chạy được tác vụ: kiểm tra sàn giấy XSTC và lịch phiên đã được nạp.", file=sys.stderr)
        return 2
    except SQLAlchemyError:
        # Không in lỗi SQLAlchemy: thông điệp có thể chứa tham số câu lệnh (QA-202).
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0 if result["status"] == "success" else 1


def build_report(
    *, portfolio_id: str, period_kind: str, period_start: date, period_end: date, fmt: str
) -> int:
    """Dựng một báo cáo định kỳ đồng bộ (V2B4 · E6). Mã thoát: 0 done, 1 failed, 2 cấu hình/đầu vào."""
    import uuid
    from datetime import UTC, datetime

    from pydantic import ValidationError

    from app.db.models import Portfolio, ReportJob
    from app.db.session import session_factory_for
    from app.core.version import API_VERSION
    from app.schemas.report import ReportCreate
    from app.services import reports as report_service

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        body = ReportCreate.model_validate(
            {"period_kind": period_kind, "period_start": period_start, "period_end": period_end, "format": fmt}
        )
        pid = uuid.UUID(portfolio_id)
    except (ValidationError, ValueError) as exc:
        print(f"Đầu vào không hợp lệ: {exc.__class__.__name__}", file=sys.stderr)
        return 2
    factory = session_factory_for(url)
    now = datetime.now(UTC)
    with factory() as db:
        portfolio = db.get(Portfolio, pid)
        if portfolio is None:
            print("Không tìm thấy danh mục.", file=sys.stderr)
            return 2
        job = report_service.create_job(
            db,
            portfolio=portfolio,
            created_by=portfolio.user_id,
            period_kind=body.period_kind,
            period_start=body.period_start,
            period_end=body.period_end,
            fmt=body.format,
            include_ai_summary=False,
            now=now,
        )
        job_id = job.id
        bind = db.get_bind()
    report_dir = get_settings().report_dir
    report_service.run_job(job_id, bind=bind, report_dir=report_dir, now=now, iprm_version=API_VERSION)
    with factory() as db:
        done = db.get(ReportJob, job_id)
        result = {
            "job_id": str(job_id),
            "status": done.status,
            "format": done.format,
            "file_sha256": done.file_sha256,
            "error_code": done.error_code,
            "file": str(Path(report_dir) / done.file_path) if done.file_path else None,
        }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "done" else 1


def seed_demo_news(db: Session, *, now: datetime) -> int:
    """Tin mô phỏng cho news_items (is_simulated = true), nạp từ market_data/data/news_demo_v2.json.

    Khóa trùng là content_sha256 (băm của source_url): chạy lại không nhân đôi. Trả về số dòng thêm mới.
    """
    import hashlib
    from datetime import timedelta

    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from app.db.models import NewsItem

    payload = json.loads((MARKET_DATA_DIR / "news_demo_v2.json").read_text(encoding="utf-8"))
    if payload.get("is_simulated") is not True:
        raise ValueError("Tin demo phải có nhãn mô phỏng.")
    inserted = 0
    for item in payload["items"]:
        url = item["source_url"]
        stmt = pg_insert(NewsItem).values(
            source=item["source"],
            source_url=url,
            published_at=now - timedelta(days=int(item["days_ago"])),
            title=item["title"],
            body_excerpt=item["body_excerpt"],
            symbols=item["symbols"],
            language=item["language"],
            is_simulated=True,
            content_sha256=hashlib.sha256(url.encode("utf-8")).hexdigest(),
        ).on_conflict_do_nothing(index_elements=["content_sha256"])
        inserted += db.execute(stmt).rowcount
    return inserted


def seed_demo_v2(email: str) -> int:
    """Seed bộ v2 cho bàn giao (idempotent): tỷ giá USD/VND, mã ABC/XSTC, danh mục VN, danh mục đa tiền,
    nhóm lớp giấy (cửa sổ theo ngày chạy), quy tắc cảnh báo in_app và email, tin mô phỏng.

    Chạy lại không nhân đôi: danh mục/nhóm/quy tắc tìm theo tên hoặc khóa nghiệp vụ; tỷ giá dùng ON CONFLICT;
    mã ABC dùng ON CONFLICT; tin dùng content_sha256. Nhóm lớp đã có thì giữ ID, chỉ đưa ngày về cửa sổ hợp lệ.
    Mã thoát: 0 thành công, 2 cấu hình/đầu vào.
    """
    import hashlib
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import text
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from app.db.models import (
        AlertRule,
        Asset,
        NewsItem,
        PaperGroup,
        PaperGroupMember,
        Portfolio,
        PriceHistory,
        Transaction,
    )

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    factory = session_factory_for(url)
    now = datetime.now(UTC)
    today = now.date()
    normalized = normalize_email(email)
    first_day, last_day = date(2026, 10, 12), date(2026, 10, 23)
    trade_day = date(2026, 10, 13)
    fx_rate = 25400
    # Cửa sổ nhóm lớp theo đồng hồ của lệnh: bắt đầu 30 ngày trước, kết thúc 90 ngày sau.
    group_start, group_end = today - timedelta(days=30), today + timedelta(days=90)

    with factory() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == normalized))
        if user is None:
            print(f"Không tìm thấy người dùng {normalized}. Chạy create-admin trước.", file=sys.stderr)
            return 2
        user_id = user.id
        is_admin = user.role == "admin"

        # Tỷ giá USD/VND cho cửa sổ demo (idempotent).
        day = first_day
        while day <= last_day:
            db.execute(
                text("INSERT INTO fx_rates (base, quote, rate_date, rate) VALUES ('USD','VND',:d,:r)"
                     " ON CONFLICT DO NOTHING"),
                {"d": day, "r": fx_rate},
            )
            day += timedelta(days=1)
        db.commit()

        # Mã ABC trên XSTC cho bài nhập FX-4 (VND, lô 100, cổ phiếu). Chỉ thêm khi chưa có.
        db.execute(
            pg_insert(Asset).values(
                symbol="ABC", name="ABC demo", asset_type="stock", currency="VND", exchange="XSTC",
                is_active=True, lot_size=100,
            ).on_conflict_do_nothing(constraint="uq_assets_symbol_exchange")
        )
        db.commit()

        def asset_id(symbol: str) -> int | None:
            return db.scalar(select(Asset.id).where(Asset.symbol == symbol))

        def close_on(symbol: str, day: date) -> object:
            aid = asset_id(symbol)
            if aid is None:
                return None
            return db.scalar(
                select(PriceHistory.close).where(PriceHistory.asset_id == aid, PriceHistory.session_date == day)
            ) or db.scalar(
                select(PriceHistory.close).where(PriceHistory.asset_id == aid).order_by(PriceHistory.session_date).limit(1)
            )

        msa, aapl = asset_id("MSA"), asset_id("AAPL")
        if msa is None or aapl is None:
            print("Thiếu asset MSA/AAPL. Chạy seed-markets/seed-assets trước.", file=sys.stderr)
            return 2
        msa_price = close_on("MSA", trade_day)
        if msa_price is None:
            print("Thiếu giá MSA cho ngày demo.", file=sys.stderr)
            return 2

        def find_portfolio(name: str) -> Portfolio | None:
            return db.scalar(
                select(Portfolio).where(Portfolio.user_id == user_id, func.lower(Portfolio.name) == name.lower())
            )

        def make_portfolio(name: str, currency: str, txns: list[dict]) -> tuple[Portfolio, bool]:
            existing = find_portfolio(name)
            if existing is not None:
                return existing, False
            portfolio = Portfolio(
                id=uuid.uuid4(), user_id=user_id, name=name, description="Seed v2 demo (idempotent)",
                base_currency=currency, last_sequence=len(txns), kind="real", created_at=now, updated_at=now,
            )
            db.add(portfolio)
            db.flush()
            for seq, body in enumerate(txns, start=1):
                db.add(Transaction(
                    id=uuid.uuid4(), portfolio_id=portfolio.id, sequence=seq, trade_date=body["trade_date"],
                    type=body["type"], asset_id=body.get("asset_id"), quantity=body.get("quantity"),
                    price=body.get("price"), amount=body.get("amount"), fee=body.get("fee", 0),
                    currency=body.get("currency", currency), fx_rate=body.get("fx_rate"),
                    fx_to_currency=body.get("fx_to_currency"), fx_to_amount=body.get("fx_to_amount"),
                    tax=0, created_by=user_id, source="manual",
                ))
            db.commit()
            return portfolio, True

        vn, vn_new = make_portfolio("Danh mục VN mẫu 2026", "VND", [
            {"type": "deposit", "trade_date": first_day, "amount": 500_000_000, "currency": "VND"},
            {"type": "buy", "trade_date": trade_day, "asset_id": msa, "quantity": 1000, "price": msa_price, "currency": "VND"},
        ])
        multi, multi_new = make_portfolio("Danh mục đa tiền mẫu 2026", "VND", [
            {"type": "deposit", "trade_date": first_day, "amount": 300_000_000, "currency": "VND"},
            {"type": "fx_exchange", "trade_date": trade_day, "amount": 25_400_000, "currency": "VND",
             "fx_rate": fx_rate, "fx_to_currency": "USD", "fx_to_amount": 1000},
            {"type": "buy", "trade_date": trade_day, "asset_id": aapl, "quantity": 5, "price": 100, "currency": "USD"},
        ])

        try:
            comparison_close = demo_benchmark_seed.seed_comparison_inputs(db, msa, now=now)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        comparison_start = demo_benchmark_seed.DEMO_START
        comparison, comparison_new = make_portfolio(demo_benchmark_seed.DEMO_NAME, "VND", [
            {"type": "deposit", "trade_date": comparison_start, "amount": 100_000_000, "currency": "VND"},
            {"type": "buy", "trade_date": comparison_start, "asset_id": msa, "quantity": 1000,
             "price": comparison_close, "currency": "VND"},
        ])
        db.commit()

        # Nhóm lớp học (giao dịch giấy) + danh mục giấy của chủ nhóm + tiền khởi điểm (idempotent theo tên).
        group_name = "Nhóm lớp V2B5 2026"
        group = db.scalar(select(PaperGroup).where(PaperGroup.owner_user_id == user_id, PaperGroup.name == group_name))
        group_new = False
        if group is not None and not (group.start_date < today and group.end_date >= today + timedelta(days=60)):
            # Nhóm cũ còn ngày cố định đã qua: đưa về cửa sổ tương đối, giữ nguyên ID.
            group.start_date, group.end_date = group_start, group_end
            db.commit()
        if group is None:
            digest = hashlib.sha256(group_name.encode("utf-8")).hexdigest().upper()
            join_code = "".join(ch for ch in digest if ch.isalnum())[:8]
            group = PaperGroup(
                id=uuid.uuid4(), name=group_name, owner_user_id=user_id, join_code=join_code,
                start_cash=100_000_000, currency="VND", start_date=group_start, end_date=group_end,
                created_at=now,
            )
            db.add(group)
            db.flush()
            paper_portfolio = Portfolio(
                id=uuid.uuid4(), user_id=user_id, name=f"{group_name} — danh mục giấy",
                description="Seed v2 demo (idempotent)", base_currency="VND", last_sequence=1, kind="paper",
                paper_group_id=group.id, created_at=now, updated_at=now,
            )
            db.add(paper_portfolio)
            db.flush()
            db.add(PaperGroupMember(group_id=group.id, user_id=user_id, portfolio_id=paper_portfolio.id, joined_at=now))
            db.add(Transaction(
                id=uuid.uuid4(), portfolio_id=paper_portfolio.id, sequence=1, trade_date=first_day,
                type="deposit", amount=100_000_000, fee=0, currency="VND", tax=0, created_by=user_id, source="paper",
            ))
            db.commit()
            group_new = True

        # Quy tắc cảnh báo in_app cho MSA (idempotent theo user + kind + asset + kênh). price_change chỉ có asset_id.
        rule = next(
            (
                item
                for item in db.scalars(select(AlertRule).where(
                    AlertRule.user_id == user_id, AlertRule.kind == "price_change", AlertRule.asset_id == msa,
                ))
                if list(item.channels) == ["in_app"]
            ),
            None,
        )
        rule_new = False
        if rule is not None and rule.portfolio_id is not None:
            # Dòng do bản seed cũ ghi kèm portfolio_id, trái phạm vi của services/alerts: sửa tại chỗ, giữ ID.
            rule.portfolio_id = None
            db.commit()
        if rule is None:
            db.add(AlertRule(
                user_id=user_id, portfolio_id=None, asset_id=msa, kind="price_change", threshold=5,
                window_days=1, channels=["in_app"], is_active=True, cooldown_hours=24, armed=True,
                created_at=now, updated_at=now,
            ))
            db.commit()
            rule_new = True

        # Quy tắc cảnh báo kênh email cho MSA. Tạo qua services.alerts để đúng ràng buộc phạm vi
        # (price_change chỉ nhận asset_id, không nhận portfolio_id). Chỉ tạo khi chưa có quy tắc email như vậy.
        email_rule_new = False
        email_rules = [
            r for r in db.scalars(select(AlertRule).where(
                AlertRule.user_id == user_id, AlertRule.kind == "price_change", AlertRule.asset_id == msa,
            )).all()
            if list(r.channels) == ["email"]
        ]
        if not email_rules:
            try:
                alerts_service.create_rule(
                    db,
                    user_id=user_id,
                    is_admin=is_admin,
                    body={
                        "kind": "price_change", "asset_id": str(msa), "threshold": "5", "window_days": 1,
                        "channels": ["email"], "cooldown_hours": 24, "enabled": True,
                    },
                    now=now,
                    ip_address=None,
                    request_id=None,
                )
            except ApiError as exc:
                print(f"Không tạo được quy tắc email demo: {exc}", file=sys.stderr)
                return 2
            email_rule_new = True

        # Tin mô phỏng (news_items), chạy lại không nhân đôi.
        news_new = seed_demo_news(db, now=now)
        db.commit()

        # Số liệu tổng hợp để đối chứng hai lần chạy.
        totals = {
            "portfolios": db.scalar(select(func.count()).select_from(Portfolio).where(Portfolio.user_id == user_id)),
            "transactions_vn": db.scalar(select(func.count()).select_from(Transaction).where(Transaction.portfolio_id == vn.id)),
            "transactions_multi": db.scalar(select(func.count()).select_from(Transaction).where(Transaction.portfolio_id == multi.id)),
            "paper_groups": db.scalar(select(func.count()).select_from(PaperGroup).where(PaperGroup.owner_user_id == user_id)),
            "alert_rules": db.scalar(select(func.count()).select_from(AlertRule).where(AlertRule.user_id == user_id)),
            "assets": db.scalar(select(func.count()).select_from(Asset)),
            "news_items": db.scalar(select(func.count()).select_from(NewsItem)),
            "fx_usdvnd": db.execute(text("select count(*) from fx_rates where base='USD' and quote='VND'")).scalar(),
        }
        result = {
            "email": normalized,
            "created": {
                "vn_portfolio": vn_new, "multi_portfolio": multi_new, "benchmark_portfolio": comparison_new,
                "paper_group": group_new, "alert_rule": rule_new, "email_alert_rule": email_rule_new,
                "news_items": news_new,
            },
            "ids": {
                "vn": str(vn.id), "multi": str(multi.id), "benchmark": str(comparison.id),
                "paper_group": str(group.id),
            },
            "totals": totals,
        }
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0


def seed_history(start: date, end: date | None) -> int:
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    with session_factory_for(url)() as db:
        result = seed_market_history(db, start=start, end=end)
        db.commit()
    print(json.dumps({"inserted": result.inserted, "filled": result.filled}))
    return 0


def seed_events() -> int:
    """Nạp lịch kinh tế mô phỏng; giờ công bố tính từ lúc chạy. Chạy lại không nhân đôi."""
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    try:
        with session_factory_for(url)() as db:
            count = seed_economic_events(db, now=get_now())
            db.commit()
    except SQLAlchemyError:
        print("Không nạp được lịch kinh tế. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(json.dumps({"events": count}))
    return 0


def seed_instruments_command() -> int:
    """Seed nến lưu sẵn cho 16 mã của bàn biểu đồ (mô phỏng, idempotent). Mã thoát: 0 ok, 2 cấu hình, 3 lỗi ghi."""
    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        with session_factory_for(url)() as db:
            stats = instrument_seed.seed_instruments(db, now=get_now())
            db.commit()
    except SQLAlchemyError:
        # Không in lỗi SQLAlchemy: thông điệp có thể chứa tham số câu lệnh (QA-202).
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(f"instruments_inserted={stats.instruments} candles_inserted={stats.candles}")
    return 0


def seed_instrument_news_command() -> int:
    """Seed tin tức mô phỏng theo từng nhóm mã cho bàn biểu đồ (idempotent). Mã thoát: 0 ok, 2 cấu hình, 3 lỗi ghi."""
    from app.services import instrument_analysis

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        with session_factory_for(url)() as db:
            stats = instrument_analysis.seed_instrument_news(db, now=get_now())
            db.commit()
    except SQLAlchemyError:
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(f"news_inserted={stats['inserted']} groups={stats['groups']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Lệnh quản trị ứng dụng.")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="Tạo tài khoản quản trị viên.")
    admin.add_argument("--email", required=True, help="Email đăng nhập của quản trị viên.")
    prices = commands.add_parser("import-prices", help="Nạp CSV giá lịch sử T06 vào PostgreSQL.")
    prices.add_argument("--file", required=True, help="Đường dẫn CSV (symbol,session_date,close,source).")
    prices.add_argument("--simulated", action="store_true", help="Đánh dấu dữ liệu mô phỏng (is_simulated).")
    seed = commands.add_parser("seed-assets", help="Nạp danh mục mã từ tệp JSON (idempotent).")
    seed.add_argument("--file", required=True, help="Đường dẫn tệp JSON có khóa assets[].")
    commands.add_parser(
        "seed-markets",
        help="Nạp lịch VN, biểu phí, 20 mã VN, giá fixture, mẫu nhập và chỉ số mô phỏng (mô phỏng, idempotent).",
    )
    seed_v2 = commands.add_parser(
        "seed-demo-v2",
        help="Seed bộ v2 (idempotent): tỷ giá USD/VND, danh mục VN, danh mục đa tiền, nhóm lớp giấy, quy tắc cảnh báo.",
    )
    seed_v2.add_argument("--email", required=True, help="Email người dùng sở hữu dữ liệu seed (thường là admin).")
    fx = commands.add_parser("sync-fx", help="Đồng bộ tỷ giá một lượt từ fixture (mô phỏng).")
    fx.add_argument("--file", default=None, help="Tệp JSON fixture tỷ giá (mặc định: tệp demo trong app).")
    fx.add_argument("--as-of", type=date.fromisoformat, default=None, help="Ngày chốt YYYY-MM-DD (mặc định: hôm nay UTC).")
    job = commands.add_parser("run-job", help="Chạy một lượt worker mẫu và ghi job_runs trên DB QA.")
    job.add_argument("--job", default="sample", help="Tên tác vụ mẫu.")
    job.add_argument("--as-of", type=date.fromisoformat, default=None, help="Ngày chốt YYYY-MM-DD.")
    job.add_argument("--schema", default="qa", help="Schema QA cho job_runs (mặc định qa).")
    job.add_argument("--fail", action="store_true", help="Mô phỏng tác vụ lỗi.")
    job.add_argument("--sql-error", action="store_true", help="Mô phỏng lỗi SQL để kiểm rollback.")
    paper = commands.add_parser("match-paper-orders", help="Khớp lệnh giấy đang chờ đến ngày chốt (idempotent).")
    paper.add_argument("--as-of", type=date.fromisoformat, default=None, help="Ngày chốt YYYY-MM-DD (mặc định: hôm nay theo XSTC).")
    alerts = commands.add_parser("evaluate-alerts", help="Đánh giá cảnh báo một lượt (idempotent, không gửi trùng).")
    alerts.add_argument("--as-of", type=date.fromisoformat, default=None, help="Ngày chốt YYYY-MM-DD (mặc định: hôm nay theo XSTC).")
    alerts.add_argument("--observations", default=None, help="Tệp JSON quan sát mô phỏng (is_simulated). Bỏ trống: đọc DB.")
    report = commands.add_parser("build-report", help="Dựng một báo cáo định kỳ PDF/XLSX đồng bộ (V2B4 · E6).")
    report.add_argument("--portfolio-id", required=True, help="UUID danh mục.")
    report.add_argument("--period-kind", required=True, choices=["month", "quarter", "year", "custom"])
    report.add_argument("--period-start", type=date.fromisoformat, required=True, help="YYYY-MM-DD.")
    report.add_argument("--period-end", type=date.fromisoformat, required=True, help="YYYY-MM-DD.")
    report.add_argument("--format", required=True, choices=["pdf", "xlsx"])
    history = commands.add_parser("seed-market-history", help="Sinh lịch sử giá mô phỏng (chạy lại không đổi gì).")
    history.add_argument("--from", dest="start", type=date.fromisoformat, default=date(2022, 1, 3))
    history.add_argument("--to", dest="end", type=date.fromisoformat, default=None, help="Mặc định: phiên mới nhất.")
    commands.add_parser(
        "seed-economic-events",
        help="Nạp lịch kinh tế mô phỏng; giờ công bố tính từ lúc chạy (mô phỏng, idempotent).",
    )
    commands.add_parser(
        "seed-instruments",
        help="Seed nến mô phỏng đã đóng cho 16 mã của bàn biểu đồ (mô phỏng, idempotent, không ghi đè nến cũ).",
    )
    commands.add_parser(
        "seed-instrument-news",
        help="Seed tin tức mô phỏng theo từng nhóm mã cho bàn biểu đồ (idempotent theo content_sha256).",
    )
    args = parser.parse_args(argv)
    if args.command == "seed-instruments":
        return seed_instruments_command()
    if args.command == "seed-instrument-news":
        return seed_instrument_news_command()
    if args.command == "seed-economic-events":
        return seed_events()
    if args.command == "create-admin":
        return create_admin(args.email)
    if args.command == "seed-market-history":
        return seed_history(args.start, args.end)
    if args.command == "import-prices":
        return import_prices(args.file, simulated=args.simulated)
    if args.command == "seed-assets":
        return seed_assets(Path(args.file))
    if args.command == "seed-markets":
        return seed_markets()
    if args.command == "seed-demo-v2":
        return seed_demo_v2(args.email)
    if args.command == "sync-fx":
        return sync_fx(Path(args.file) if args.file else None, args.as_of)
    if args.command == "match-paper-orders":
        return run_product_job("match-paper-orders", as_of=args.as_of, observations=None)
    if args.command == "evaluate-alerts":
        observations = Path(args.observations) if args.observations else None
        return run_product_job("evaluate-alerts", as_of=args.as_of, observations=observations)
    if args.command == "build-report":
        return build_report(
            portfolio_id=args.portfolio_id,
            period_kind=args.period_kind,
            period_start=args.period_start,
            period_end=args.period_end,
            fmt=args.format,
        )
    if args.command == "run-job":
        from app.worker import run_once

        result = run_once(job=args.job, as_of=args.as_of, schema=args.schema, fail=args.fail, sql_error=args.sql_error)
        print(
            f"run_id={result['run_id']} job={result['job']} as_of={result['as_of']} "
            f"schema={result['schema']} status={result['status']}"
        )
        return 0 if result["status"] == "success" else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
