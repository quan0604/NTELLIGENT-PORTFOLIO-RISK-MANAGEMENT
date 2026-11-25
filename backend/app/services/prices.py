"""Truy cập dữ liệu giá lịch sử và trạng thái đồng bộ (T11, đọc từ bảng T06).

Ba hàm đọc: giá theo tập mã và khoảng phiên, phiên có giá mới nhất cùng nguồn, lần đồng bộ gần nhất.
Không có hàm ghi ở đây. Nạp giá vẫn thuộc app.market_data (T06) và lệnh CLI import-prices.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory, PriceSyncRun


@dataclass(frozen=True, slots=True)
class PriceRow:
    symbol: str
    session_date: date
    close: Decimal  # giữ nguyên độ chính xác từ NUMERIC(24,8)
    source: str
    is_simulated: bool


def load_prices(db: Session, symbols: Iterable[str], start: date, end: date) -> list[PriceRow]:
    """Giá đóng cửa của các mã trong khoảng phiên [start, end], gồm hai biên. Không có mã thì không truy vấn."""
    wanted = sorted(set(symbols))
    if not wanted or start > end:
        return []
    stmt = (
        select(Asset.symbol, PriceHistory.session_date, PriceHistory.close, PriceHistory.source, PriceHistory.is_simulated)
        .join(Asset, Asset.id == PriceHistory.asset_id)
        .where(Asset.symbol.in_(wanted))
        .where(PriceHistory.session_date >= start, PriceHistory.session_date <= end)
        .order_by(PriceHistory.session_date, Asset.symbol)
    )
    return [
        PriceRow(symbol=row.symbol, session_date=row.session_date, close=row.close, source=row.source, is_simulated=row.is_simulated)
        for row in db.execute(stmt).all()
    ]


def latest_price_session(db: Session) -> date | None:
    """Phiên có giá mới nhất trong toàn kho (không theo danh mục). None khi kho chưa có giá."""
    return db.scalar(select(func.max(PriceHistory.session_date)))


def sources_at(db: Session, session: date) -> list[str]:
    """Các nguồn khác nhau của giá tại một phiên, sắp theo tên nguồn."""
    rows = db.scalars(select(PriceHistory.source).where(PriceHistory.session_date == session).distinct()).all()
    return sorted(rows)


def last_sync_run(db: Session) -> PriceSyncRun | None:
    """Lần đồng bộ gần nhất theo started_at. None khi chưa có lần nào."""
    return db.scalar(select(PriceSyncRun).order_by(PriceSyncRun.started_at.desc(), PriceSyncRun.id.desc()).limit(1))


@dataclass(frozen=True, slots=True)
class AssetPriceRow:
    """Giá đóng cửa theo khóa tài sản (asset_id). Dùng cho đường đa tiền tệ, nơi hai mã trùng symbol ở hai sàn là hai dòng."""

    asset_id: int
    symbol: str
    exchange: str
    session_date: date
    close: Decimal
    source: str
    is_simulated: bool


def load_asset_prices(db: Session, asset_ids: Iterable[int], start: date, end: date) -> list[AssetPriceRow]:
    """Giá theo asset_id trong [start, end], hai biên gồm. Không truy vấn khi không có mã hoặc khoảng rỗng."""
    wanted = sorted(set(asset_ids))
    if not wanted or start > end:
        return []
    stmt = (
        select(
            PriceHistory.asset_id,
            Asset.symbol,
            Asset.exchange,
            PriceHistory.session_date,
            PriceHistory.close,
            PriceHistory.source,
            PriceHistory.is_simulated,
        )
        .join(Asset, Asset.id == PriceHistory.asset_id)
        .where(PriceHistory.asset_id.in_(wanted))
        .where(PriceHistory.session_date >= start, PriceHistory.session_date <= end)
        .order_by(PriceHistory.session_date, PriceHistory.asset_id)
    )
    return [
        AssetPriceRow(
            asset_id=row.asset_id,
            symbol=row.symbol,
            exchange=row.exchange,
            session_date=row.session_date,
            close=row.close,
            source=row.source,
            is_simulated=row.is_simulated,
        )
        for row in db.execute(stmt).all()
    ]
