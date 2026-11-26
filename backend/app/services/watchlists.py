"""Danh sách theo dõi và bộ lọc mã (V2B2 · E7).

Giới hạn: tối đa 10 danh sách mỗi người dùng, tối đa 100 mã mỗi danh sách. Mã định danh là asset_id, nên hai
niêm yết cùng symbol ở hai sàn là hai dòng khác nhau. Không có trường khuyến nghị nào (không "nên mua").

Giá lấy từ `price_history` (qua load_asset_prices). Thay đổi là phần trăm giữa phiên `as_of` và phiên trước đó
(hoặc N phiên trước với bộ lọc). Mã không có giá trên hoặc trước `as_of` không xuất hiện trong kết quả lọc và
không có báo giá. Dữ liệu có nhãn nguồn và nhãn mô phỏng.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError, field_detail
from app.db.models import Asset, Watchlist, WatchlistItem
from app.services import analytics as analytics_service
from app.services import analytics_v2
from app.services.prices import AssetPriceRow, load_asset_prices

MAX_WATCHLISTS = 10
MAX_ITEMS = 100
LOOKBACK_DAYS = 400
SCREENER_ASSET_TYPES = ("stock", "etf", "gold_etf")
SORT_FIELDS = ("symbol", "price", "change")
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
MAX_CHANGE_DAYS = 252


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=[field_detail(field, code, message)])


def _owned(db: Session, user_id: Any, watchlist_id: str) -> Watchlist:
    try:
        wid = int(watchlist_id)
    except (TypeError, ValueError):
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.") from None
    row = db.execute(select(Watchlist).where(Watchlist.id == wid, Watchlist.user_id == user_id)).scalar_one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.")
    return row


def _items_of(db: Session, watchlist_id: int) -> list[tuple[WatchlistItem, Asset]]:
    return list(
        db.execute(
            select(WatchlistItem, Asset)
            .join(Asset, Asset.id == WatchlistItem.asset_id)
            .where(WatchlistItem.watchlist_id == watchlist_id)
            .order_by(Asset.symbol, Asset.exchange)
        ).all()
    )


def _clean_name(raw: str) -> str:
    name = raw.strip()
    if not name:
        raise _invalid("name", "blank", "Tên danh sách không được để trống.")
    if len(name) > 100:
        raise _invalid("name", "too_long", "Tên danh sách tối đa 100 ký tự.")
    return name


def _ensure_unique_name(db: Session, user_id: Any, name: str, *, except_id: int | None = None) -> None:
    query = select(Watchlist.id).where(Watchlist.user_id == user_id, func.lower(Watchlist.name) == name.lower())
    if except_id is not None:
        query = query.where(Watchlist.id != except_id)
    if db.execute(query).first() is not None:
        raise _invalid("name", "duplicate", "Đã có danh sách cùng tên.")


def list_watchlists(db: Session, *, user_id: Any) -> list[dict[str, Any]]:
    rows = db.execute(select(Watchlist).where(Watchlist.user_id == user_id).order_by(Watchlist.id)).scalars().all()
    return [watchlist_out(db, row) for row in rows]


def watchlist_out(db: Session, row: Watchlist) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "name": row.name,
        "items": [
            {"asset_id": str(asset.id), "symbol": asset.symbol, "exchange": asset.exchange, "added_at": item.created_at}
            for item, asset in _items_of(db, row.id)
        ],
    }


def create_watchlist(db: Session, *, user_id: Any, name: str, now: datetime) -> dict[str, Any]:
    clean = _clean_name(name)
    count = db.execute(select(func.count()).select_from(Watchlist).where(Watchlist.user_id == user_id)).scalar_one()
    if count >= MAX_WATCHLISTS:
        raise _invalid("name", "limit_reached", f"Tối đa {MAX_WATCHLISTS} danh sách mỗi người dùng.")
    _ensure_unique_name(db, user_id, clean)
    row = Watchlist(user_id=user_id, name=clean, created_at=now, updated_at=now)
    db.add(row)
    db.commit()
    return watchlist_out(db, row)


def rename_watchlist(db: Session, *, user_id: Any, watchlist_id: str, name: str, now: datetime) -> dict[str, Any]:
    row = _owned(db, user_id, watchlist_id)
    clean = _clean_name(name)
    _ensure_unique_name(db, user_id, clean, except_id=row.id)
    row.name = clean
    row.updated_at = now
    db.commit()
    return watchlist_out(db, row)


def delete_watchlist(db: Session, *, user_id: Any, watchlist_id: str) -> None:
    row = _owned(db, user_id, watchlist_id)
    db.delete(row)
    db.commit()


def add_item(db: Session, *, user_id: Any, watchlist_id: str, asset_id: str, now: datetime) -> dict[str, Any]:
    row = _owned(db, user_id, watchlist_id)
    try:
        aid = int(asset_id)
    except (TypeError, ValueError):
        raise _invalid("asset_id", "invalid", "Mã tài sản không hợp lệ.") from None
    asset = db.get(Asset, aid)
    if asset is None or not asset.is_active:
        raise _invalid("asset_id", "unknown_asset", "Không có mã tài sản này.")
    existing = db.execute(
        select(WatchlistItem).where(WatchlistItem.watchlist_id == row.id, WatchlistItem.asset_id == aid)
    ).scalar_one_or_none()
    if existing is not None:
        return {"asset_id": str(aid), "symbol": asset.symbol, "exchange": asset.exchange, "added_at": existing.created_at}
    count = db.execute(
        select(func.count()).select_from(WatchlistItem).where(WatchlistItem.watchlist_id == row.id)
    ).scalar_one()
    if count >= MAX_ITEMS:
        raise _invalid("asset_id", "limit_reached", f"Tối đa {MAX_ITEMS} mã mỗi danh sách.")
    item = WatchlistItem(watchlist_id=row.id, asset_id=aid, created_at=now)
    db.add(item)
    row.updated_at = now
    db.commit()
    return {"asset_id": str(aid), "symbol": asset.symbol, "exchange": asset.exchange, "added_at": now}


def remove_item(db: Session, *, user_id: Any, watchlist_id: str, asset_id: str, now: datetime) -> None:
    row = _owned(db, user_id, watchlist_id)
    try:
        aid = int(asset_id)
    except (TypeError, ValueError):
        raise ApiError(404, "not_found", "Không có mã này trong danh sách.") from None
    item = db.execute(
        select(WatchlistItem).where(WatchlistItem.watchlist_id == row.id, WatchlistItem.asset_id == aid)
    ).scalar_one_or_none()
    if item is None:
        raise ApiError(404, "not_found", "Không có mã này trong danh sách.")
    db.delete(item)
    row.updated_at = now
    db.commit()


# ------------------------------------------------------------------ giá và thay đổi
@dataclass(frozen=True)
class Snapshot:
    asset: Asset
    latest: AssetPriceRow
    change_pct: Decimal | None


def _series(db: Session, asset_ids: list[int], end: date) -> dict[int, list[AssetPriceRow]]:
    grouped: dict[int, list[AssetPriceRow]] = {}
    for row in load_asset_prices(db, asset_ids, end - timedelta(days=LOOKBACK_DAYS), end):
        grouped.setdefault(row.asset_id, []).append(row)
    for rows in grouped.values():
        rows.sort(key=lambda item: item.session_date)
    return grouped


def _change_pct(rows: list[AssetPriceRow], sessions: int) -> Decimal | None:
    """Phần trăm thay đổi giữa phiên mới nhất và phiên cách đó `sessions` phiên. None khi thiếu dữ liệu."""
    if len(rows) < sessions + 1:
        return None
    latest, prior = rows[-1].close, rows[-1 - sessions].close
    if prior <= 0:
        return None
    return (latest / prior - Decimal("1")) * Decimal("100")


def _percent_text(value: Decimal | None) -> str | None:
    """Phần trăm đã là điểm phần trăm (0,50 nghĩa là 0,50%), làm tròn hai chữ số."""
    return None if value is None else analytics_service.money(value)


def _quote_out(asset: Asset, row: AssetPriceRow, change: Decimal | None) -> dict[str, Any]:
    return {
        "symbol": asset.symbol,
        "exchange": asset.exchange,
        "as_of": row.session_date.isoformat(),
        "close": analytics_v2.amount_text(row.close, asset.currency),
        "change_percent": _percent_text(change),
        "price_source": row.source,
        "is_simulated": bool(row.is_simulated),
        "currency": asset.currency,
    }


def quotes(db: Session, *, user_id: Any, watchlist_id: str, as_of: str | None, now: datetime) -> list[dict[str, Any]]:
    row = _owned(db, user_id, watchlist_id)
    day = analytics_service.resolve_as_of(db, as_of, now=now)
    items = _items_of(db, row.id)
    series = _series(db, [asset.id for _, asset in items], day)
    out: list[dict[str, Any]] = []
    for _, asset in items:
        rows = series.get(asset.id, [])
        if not rows:
            continue
        out.append(_quote_out(asset, rows[-1], _change_pct(rows, 1)))
    return out


# ------------------------------------------------------------------ bộ lọc mã
def _decimal_param(field: str, raw: str | None) -> Decimal | None:
    if raw is None or raw == "":
        return None
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        raise _invalid(field, "invalid", "Phải là số thập phân.") from None
    if not value.is_finite():
        raise _invalid(field, "invalid", "Phải là số hữu hạn.")
    return value


def _int_param(field: str, raw: str | None, default: int, low: int, high: int) -> int:
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise _invalid(field, "invalid", "Phải là số nguyên.") from None
    if not low <= value <= high:
        raise _invalid(field, "out_of_range", f"Phải nằm trong [{low}, {high}].")
    return value


@dataclass(frozen=True)
class ScreenFilters:
    exchange: str | None
    asset_type: str | None
    sector: str | None
    price_min: Decimal | None
    price_max: Decimal | None
    change_days: int
    change_min: Decimal | None
    change_max: Decimal | None
    sort_field: str
    descending: bool
    page: int
    page_size: int


def parse_screen_filters(
    *,
    exchange: str | None,
    asset_type: str | None,
    sector: str | None,
    price_min: str | None,
    price_max: str | None,
    change_days: str | None,
    change_min: str | None,
    change_max: str | None,
    sort: str | None,
    page: str | None,
    page_size: str | None,
) -> ScreenFilters:
    if asset_type is not None and asset_type not in SCREENER_ASSET_TYPES:
        raise _invalid("asset_type", "invalid_choice", "Loại tài sản không hợp lệ.")
    raw_sort = sort or "symbol"
    descending = raw_sort.startswith("-")
    sort_field = raw_sort[1:] if descending else raw_sort
    if sort_field not in SORT_FIELDS:
        raise _invalid("sort", "invalid_choice", "Chỉ nhận symbol, price, change; thêm dấu - để giảm dần.")
    pmin = _decimal_param("price_min", price_min)
    pmax = _decimal_param("price_max", price_max)
    if pmin is not None and pmax is not None and pmin > pmax:
        raise _invalid("price_min", "out_of_range", "price_min không được lớn hơn price_max.")
    cmin = _decimal_param("change_min", change_min)
    cmax = _decimal_param("change_max", change_max)
    if cmin is not None and cmax is not None and cmin > cmax:
        raise _invalid("change_min", "out_of_range", "change_min không được lớn hơn change_max.")
    return ScreenFilters(
        exchange=exchange.strip().upper() if exchange else None,
        asset_type=asset_type,
        sector=sector.strip() if sector else None,
        price_min=pmin,
        price_max=pmax,
        change_days=_int_param("change_days", change_days, 1, 1, MAX_CHANGE_DAYS),
        change_min=cmin,
        change_max=cmax,
        sort_field=sort_field,
        descending=descending,
        page=_int_param("page", page, 1, 1, 10_000),
        page_size=_int_param("page_size", page_size, DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE),
    )


def screen(db: Session, *, filters: ScreenFilters, now: datetime) -> dict[str, Any]:
    day = analytics_service.resolve_as_of(db, None, now=now)
    query = select(Asset).where(Asset.is_active.is_(True), Asset.asset_type != "index")
    if filters.exchange:
        query = query.where(Asset.exchange == filters.exchange)
    if filters.asset_type:
        query = query.where(Asset.asset_type == filters.asset_type)
    if filters.sector:
        query = query.where(func.lower(Asset.sector) == filters.sector.lower())
    assets = db.execute(query).scalars().all()
    series = _series(db, [asset.id for asset in assets], day)

    snapshots: list[Snapshot] = []
    for asset in assets:
        rows = [row for row in series.get(asset.id, []) if row.session_date <= day]
        if not rows:
            continue
        latest = rows[-1]
        if filters.price_min is not None and latest.close < filters.price_min:
            continue
        if filters.price_max is not None and latest.close > filters.price_max:
            continue
        change = _change_pct(rows, filters.change_days)
        if filters.change_min is not None and (change is None or change < filters.change_min):
            continue
        if filters.change_max is not None and (change is None or change > filters.change_max):
            continue
        snapshots.append(Snapshot(asset=asset, latest=latest, change_pct=change))

    def key(snap: Snapshot) -> tuple[Any, ...]:
        if filters.sort_field == "price":
            primary: Any = snap.latest.close
        elif filters.sort_field == "change":
            primary = snap.change_pct if snap.change_pct is not None else Decimal("-Infinity")
        else:
            primary = snap.asset.symbol
        return (primary, snap.asset.symbol, snap.asset.exchange)

    ordered = sorted(snapshots, key=key, reverse=filters.descending)
    total = len(ordered)
    start = (filters.page - 1) * filters.page_size
    page_items = ordered[start : start + filters.page_size]
    return {
        "items": [
            {
                "symbol": snap.asset.symbol,
                "name": snap.asset.name,
                "exchange": snap.asset.exchange,
                "asset_type": snap.asset.asset_type,
                "sector": snap.asset.sector,
                "close": analytics_v2.amount_text(snap.latest.close, snap.asset.currency),
                "change_pct": _percent_text(snap.change_pct),
                "change_percent": _percent_text(snap.change_pct),
                "price": analytics_v2.amount_text(snap.latest.close, snap.asset.currency),
                "currency": snap.asset.currency,
                "as_of": snap.latest.session_date.isoformat(),
                "price_source": snap.latest.source,
                "is_simulated": bool(snap.latest.is_simulated),
            }
            for snap in page_items
        ],
        "total": total,
        "page": filters.page,
        "page_size": filters.page_size,
    }
