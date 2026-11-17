"""Nạp CSV T06 vào PostgreSQL và ghi lượt nhập vào price_sync_runs (ERD T02).

Luồng một lượt:
1. Parse và kiểm tra CSV (importer, không đụng DB).
2. Ghi một dòng price_sync_runs ở trạng thái running, commit ngay để lượt nhập còn lại dấu vết.
3. Trong MỘT giao dịch: nạp assets từ danh mục, upsert các dòng giá hợp lệ, cập nhật dòng price_sync_runs.
4. Nếu bất kỳ lỗi nào xảy ra ở bước 3: rollback cả giao dịch (không dòng giá nào của lô được giữ), rồi
   ghi status = failed và last_error vào price_sync_runs. Lỗi được ném lại cho người gọi.

Ghi vào price_sync_runs:
- records_upserted = inserted + updated. Dòng giữ nguyên (unchanged) không lưu, vì ERD không có cột này.
- records_rejected = số dòng CSV bị từ chối (đếm theo số dòng, không đếm theo số lỗi).
- missing = [{"symbol": ..., "date": "YYYY-MM-DD"}] cho các cặp kỳ vọng không có dòng giá hợp lệ.
- last_error = tóm tắt mã lỗi dòng (chỉ mã và số lần, không có giá trị dữ liệu), hoặc tên loại lỗi ghi DB.
  Chi tiết từng dòng lỗi được trả về trong ImportRunReport và in ở CLI. ERD không có cột lưu chi tiết này.
"""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.clock import get_now
from app.db.models import Asset, PriceSyncRun
from app.market_data.calendar import SessionCalendar
from app.market_data.catalog import Asset as CatalogAsset
from app.market_data.csv_importer import ParsedPriceBatch, parse_price_csv
from app.market_data.sql_repository import SqlPriceHistoryRepository
from app.market_data.types import ImportIssue, PriceKey, UpsertCounts


@dataclass(frozen=True, slots=True)
class ImportRunReport:
    run_id: uuid.UUID
    status: str
    counts: UpsertCounts
    symbols_requested: int
    rejected_lines: int
    rejected_issues: tuple[ImportIssue, ...]
    missing: tuple[PriceKey, ...]
    last_error: str | None


def ensure_catalog_assets(db: Session, catalog: Mapping[str, CatalogAsset]) -> None:
    """Nạp hoặc cập nhật danh mục vào bảng assets. Gọi lại nhiều lần vẫn an toàn."""
    for asset in catalog.values():
        stmt = pg_insert(Asset).values(
            symbol=asset.symbol,
            name=asset.name,
            asset_type=asset.asset_type,
            sector=asset.sector,
            currency=asset.currency,
            exchange=asset.exchange,
            is_active=True,
        )
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=[Asset.symbol],
                set_={
                    "name": stmt.excluded.name,
                    "asset_type": stmt.excluded.asset_type,
                    "sector": stmt.excluded.sector,
                    "currency": stmt.excluded.currency,
                    "exchange": stmt.excluded.exchange,
                    "is_active": stmt.excluded.is_active,
                },
            )
        )


def _status_for(batch: ParsedPriceBatch) -> str:
    # Giống quy tắc của import_price_csv: đủ dòng và không lỗi thì success; có dòng hợp lệ thì partial.
    has_gaps = bool(batch.errors or batch.missing_prices)
    if not has_gaps:
        return "success"
    return "partial" if batch.records else "failed"


def _rejection_summary(issues: Iterable[ImportIssue]) -> str | None:
    codes = Counter(issue.code for issue in issues)
    if not codes:
        return None
    parts = ", ".join(f"{code} x{count}" for code, count in sorted(codes.items()))
    return f"Từ chối dòng: {parts}"


def run_csv_import(
    db: Session,
    *,
    csv_text: str,
    catalog: Mapping[str, CatalogAsset],
    calendar: SessionCalendar,
    is_simulated: bool,
    expected_pairs: Iterable[PriceKey] = (),
    source: str = "csv",
    triggered_by: uuid.UUID | None = None,
) -> ImportRunReport:
    """Nạp một CSV. Trả báo cáo khi xong. Khi lỗi ghi: rollback, ghi failed, rồi ném lại lỗi."""
    expected = tuple(expected_pairs)
    batch = parse_price_csv(
        csv_text,
        catalog=catalog,
        calendar=calendar,
        is_simulated=is_simulated,
        expected_pairs=expected,
    )
    symbols_requested = len({pair.symbol for pair in expected})
    started_at = get_now()
    run = PriceSyncRun(
        id=uuid.uuid4(),
        trigger="manual_csv",
        source=source,
        status="running",
        started_at=started_at,
        symbols_requested=symbols_requested,
        records_upserted=0,
        records_rejected=0,
        missing=[],
        last_error=None,
        triggered_by=triggered_by,
    )
    db.add(run)
    db.commit()
    run_id = run.id

    try:
        ensure_catalog_assets(db, catalog)
        repository = SqlPriceHistoryRepository(db, sync_run_id=run_id, updated_at=get_now())
        counts = repository.upsert_by_symbol_and_session_date(batch.records)
        rejected_lines = len({issue.line_number for issue in batch.errors})
        status = _status_for(batch)
        last_error = _rejection_summary(batch.errors)
        run.status = status
        run.records_upserted = counts.records_upserted
        run.records_rejected = rejected_lines
        run.missing = [{"symbol": pair.symbol, "date": pair.session_date.isoformat()} for pair in batch.missing_prices]
        run.last_error = last_error
        run.finished_at = get_now()
        db.commit()
    except Exception as exc:
        db.rollback()
        failed = db.get(PriceSyncRun, run_id)
        if failed is not None:
            failed.status = "failed"
            failed.records_upserted = 0
            # Chỉ ghi tên loại lỗi, không ghi thông điệp: thông điệp SQLAlchemy có thể chứa tham số câu lệnh.
            failed.last_error = f"Lỗi khi nạp giá: {type(exc).__name__}"
            failed.finished_at = get_now()
            db.commit()
        raise

    return ImportRunReport(
        run_id=run_id,
        status=status,
        counts=counts,
        symbols_requested=symbols_requested,
        rejected_lines=rejected_lines,
        rejected_issues=batch.errors,
        missing=batch.missing_prices,
        last_error=last_error,
    )
