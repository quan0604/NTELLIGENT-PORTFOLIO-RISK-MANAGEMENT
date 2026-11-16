"""Danh mục mã dùng chung (listAssets). Chỉ đọc, mọi người dùng đã đăng nhập đều thấy cùng một danh mục."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentAuth
from app.db.session import get_db
from app.schemas.transaction import AssetListOut, AssetOut, AssetType
from app.services import assets as assets_service

router = APIRouter(prefix="/assets", tags=["assets"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=AssetListOut)
def list_assets(
    auth: CurrentAuth,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=50)] = None,
    asset_type: Annotated[AssetType | None, Query()] = None,
) -> AssetListOut:
    rows = assets_service.list_assets(db, q=q, asset_type=asset_type)
    return AssetListOut(
        items=[
            AssetOut(
                symbol=row.symbol,
                name=row.name,
                asset_type=row.asset_type,  # type: ignore[arg-type]
                sector=row.sector,
                currency="USD",
                exchange=row.exchange,
            )
            for row in rows
        ]
    )
