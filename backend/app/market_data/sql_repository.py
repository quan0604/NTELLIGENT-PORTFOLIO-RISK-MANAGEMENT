"""Lớp lưu trữ PostgreSQL cho PriceHistoryRepository (T06 nối vào T02 ERD).

Ánh xạ symbol -> assets.id, rồi upsert theo khóa duy nhất uq_price_history_asset_session (asset_id, session_date).
Lớp này không tự commit và không tự rollback: app.market_data.service quản lý giao dịch, nên lỗi ở giữa lô
sẽ rollback cả lô.

Đếm kết quả theo PostgreSQL: RETURNING (xmax = 0) đánh dấu dòng thêm mới. Dòng bị cập nhật có RETURNING
với giá trị false. Dòng không khác gì (WHERE ... IS DISTINCT FROM) không được trả về, nên tính là unchanged.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from datetime import datetime

from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory
from app.market_data.types import PriceRecord, UpsertCounts

# ERD: close NUMERIC(24,8). Giá có nhiều hơn 8 chữ số thập phân bị từ chối, không làm tròn âm thầm.
MAX_PRICE_DECIMALS = 8


class UnknownAssetError(LookupError):
    """Có mã không tồn tại trong bảng assets. Phải nạp danh mục trước khi ghi giá."""


class AmbiguousSymbolError(LookupError):
    """Một mã có ở nhiều sàn (unique (symbol, exchange)). Giá theo mã phải chọn tài sản rõ ràng."""


class PricePrecisionError(ValueError):
    """Giá có nhiều chữ số thập phân hơn NUMERIC(24,8) cho phép."""


class SqlPriceHistoryRepository:
    def __init__(self, db: Session, *, sync_run_id: uuid.UUID | None, updated_at: datetime) -> None:
        self._db = db
        self._sync_run_id = sync_run_id
        self._updated_at = updated_at

    def upsert_by_symbol_and_session_date(self, records: Sequence[PriceRecord]) -> UpsertCounts:
        if not records:
            return UpsertCounts()
        for record in records:
            if -record.close.as_tuple().exponent > MAX_PRICE_DECIMALS:
                raise PricePrecisionError(
                    f"{record.symbol}/{record.session_date.isoformat()}: giá có nhiều hơn {MAX_PRICE_DECIMALS} chữ số thập phân"
                )
        assets = self._assets({record.symbol for record in records})

        inserted = updated = unchanged = 0
        for record in records:
            insert_stmt = pg_insert(PriceHistory).values(
                asset_id=assets[record.symbol][0],
                currency=assets[record.symbol][1],
                session_date=record.session_date,
                close=record.close,
                source=record.source,
                is_simulated=record.is_simulated,
                sync_run_id=self._sync_run_id,
                updated_at=self._updated_at,
                open=record.open,
                high=record.high,
                low=record.low,
                volume=record.volume,
            )
            excluded = insert_stmt.excluded
            stmt = (
                insert_stmt.on_conflict_do_update(
                    constraint="uq_price_history_asset_session",
                    set_={
                        "close": excluded.close,
                        "source": excluded.source,
                        "is_simulated": excluded.is_simulated,
                        "sync_run_id": excluded.sync_run_id,
                        "updated_at": excluded.updated_at,
                        **{
                            name: func.coalesce(getattr(excluded, name), getattr(PriceHistory, name))
                            for name in ("open", "high", "low", "volume")
                        },
                    },
                    where=or_(
                        PriceHistory.close.is_distinct_from(excluded.close),
                        PriceHistory.source.is_distinct_from(excluded.source),
                        PriceHistory.is_simulated.is_distinct_from(excluded.is_simulated),
                        *[
                            func.coalesce(getattr(excluded, name), getattr(PriceHistory, name)).is_distinct_from(
                                getattr(PriceHistory, name)
                            )
                            for name in ("open", "high", "low", "volume")
                        ],
                    ),
                )
                .returning(literal_column("(xmax = 0)").label("inserted"))
            )
            row = self._db.execute(stmt).first()
            if row is None:
                unchanged += 1
            elif row.inserted:
                inserted += 1
            else:
                updated += 1
        return UpsertCounts(inserted=inserted, updated=updated, unchanged=unchanged)

    def _assets(self, symbols: Iterable[str]) -> dict[str, tuple[int, str]]:
        """Ánh xạ symbol -> (assets.id, currency). Mã trùng ở nhiều sàn là lỗi, không chọn bừa một dòng."""
        wanted = set(symbols)
        rows = self._db.execute(
            select(Asset.symbol, Asset.id, Asset.currency).where(Asset.symbol.in_(wanted))
        ).all()
        found: dict[str, tuple[int, str]] = {}
        for symbol, asset_id, currency in rows:
            if symbol in found:
                raise AmbiguousSymbolError(f"Mã {symbol} có ở nhiều sàn; cần chọn tài sản theo sàn.")
            found[symbol] = (asset_id, currency)
        missing = sorted(wanted - found.keys())
        if missing:
            raise UnknownAssetError(f"Mã chưa có trong bảng assets: {', '.join(missing)}")
        return found
