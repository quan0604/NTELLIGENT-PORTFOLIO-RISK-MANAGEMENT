"""Danh mục mã dùng chung (T08): tìm kiếm cho API và nạp hàng loạt bằng lệnh seed-assets.

Tìm kiếm khớp chuỗi thường (strpos), nên % và _ trong q là ký tự thường, không phải ký tự đại diện.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import Asset
from app.market_data.catalog import EXCHANGE_ALIASES


class AssetSeed(BaseModel):
    """Một mã trong tệp danh mục. Khóa khác (như catalog_version, price_source của TV3) bị bỏ qua."""

    model_config = ConfigDict(extra="ignore")

    symbol: str
    name: str
    asset_type: Literal["stock", "etf", "gold_etf"]
    sector: str | None
    currency: Literal["USD", "VND"]
    exchange: str
    lot_size: int = Field(default=1, ge=1, le=1_000_000)


class AssetSeedFile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    assets: list[AssetSeed]


class SeedError(ValueError):
    """Tệp danh mục không hợp lệ. Thông điệp không in giá trị đầu vào."""


class AmbiguousSymbol(LookupError):
    """Mã có ở nhiều sàn đang hoạt động (unique (symbol, exchange)). Phải gửi asset_id."""

    def __init__(self, candidates: list[Asset]) -> None:
        super().__init__("ambiguous_symbol")
        self.candidates = candidates


# Chỉ số tham chiếu (asset_type = index) không cho phép giao dịch (kiến trúc v2, bảng assets).
TRADABLE = Asset.asset_type != "index"


def is_tradable(asset: Asset | None) -> bool:
    return asset is not None and asset.is_active and asset.asset_type != "index"


def find_active_asset_by_symbol(db: Session, symbol: str) -> Asset | None:
    """Tra một tài sản giao dịch được theo mã. None nếu không có; AmbiguousSymbol nếu trùng ở nhiều sàn."""
    rows = list(
        db.scalars(
            select(Asset)
            .where(Asset.symbol == symbol, Asset.is_active.is_(True), TRADABLE)
            .order_by(Asset.exchange, Asset.id)
        )
    )
    if len(rows) > 1:
        raise AmbiguousSymbol(rows)
    return rows[0] if rows else None


def list_assets(db: Session, *, q: str | None, asset_type: str | None) -> list[Asset]:
    # Chỉ mục tham chiếu (asset_type = index) không thuộc enum AssetType của hợp đồng nên không liệt kê.
    stmt = select(Asset).where(Asset.is_active.is_(True), Asset.asset_type != "index")
    if q:
        needle = q.lower()
        stmt = stmt.where(
            or_(
                func.strpos(func.lower(Asset.symbol), needle) > 0,
                func.strpos(func.lower(Asset.name), needle) > 0,
            )
        )
    if asset_type:
        stmt = stmt.where(Asset.asset_type == asset_type)
    return list(db.scalars(stmt.order_by(Asset.symbol)))


def load_seed_file(path: Path) -> list[AssetSeed]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SeedError("Không đọc được tệp danh mục dạng JSON UTF-8.") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        raise SeedError("Tệp danh mục không đúng định dạng JSON.") from None
    except ValueError:
        # Python giới hạn số chữ số khi chuyển số nguyên sang chuỗi (mặc định 4300). Tệp có số nguyên
        # quá dài rơi vào đây; không in thân tệp hay giá trị số, chỉ báo lỗi gọn để CLI thoát mã 1.
        raise SeedError(
            "Tệp danh mục có số nguyên quá dài (vượt giới hạn chuyển đổi số của Python)."
        ) from None
    try:
        parsed = AssetSeedFile.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first["loc"])
        raise SeedError(f"Tệp danh mục không hợp lệ tại {location}: {first['type']}.") from None
    symbols = [item.symbol for item in parsed.assets]
    for symbol in symbols:
        if symbol != symbol.upper() or not symbol:
            raise SeedError("Mã trong danh mục phải viết hoa và không rỗng.")
    if len(set(symbols)) != len(symbols):
        raise SeedError("Danh mục có mã trùng lặp.")
    # Tên sàn hiển thị (v1, ví dụ "NYSE Arca") đổi sang MIC trước khi ghi, vì assets.exchange là khóa ngoại tới exchanges.mic.
    return [
        item.model_copy(update={"exchange": EXCHANGE_ALIASES.get(item.exchange, item.exchange)})
        for item in parsed.assets
    ]


def upsert_assets(db: Session, items: list[AssetSeed]) -> int:
    """Nạp hoặc cập nhật theo symbol. Chạy lại nhiều lần vẫn an toàn (idempotent)."""
    for item in items:
        stmt = pg_insert(Asset).values(
            symbol=item.symbol,
            name=item.name,
            asset_type=item.asset_type,
            sector=item.sector,
            currency=item.currency,
            exchange=item.exchange,
            is_active=True,
            lot_size=item.lot_size,
        )
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=[Asset.symbol, Asset.exchange],
                set_={
                    "name": stmt.excluded.name,
                    "asset_type": stmt.excluded.asset_type,
                    "sector": stmt.excluded.sector,
                    "currency": stmt.excluded.currency,
                    "exchange": stmt.excluded.exchange,
                    "is_active": stmt.excluded.is_active,
                    "lot_size": stmt.excluded.lot_size,
                },
            )
        )
    return len(items)
