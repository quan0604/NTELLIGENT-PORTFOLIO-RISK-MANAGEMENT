"""Danh sách theo dõi và bộ lọc mã (V2B2 · E7).

Thứ tự: phiên (401), CSRF với thao tác ghi (403), quyền sở hữu (404), rồi tham số (422).
Ghi nhận giới hạn 10 danh sách và 100 mã trong service; vi phạm trả 422 `validation_error`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.api.v1.analytics import AsOfQuery
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.watchlist import (
    QuoteListOut,
    QuoteOut,
    ScreenerResultOut,
    WatchlistCreateIn,
    WatchlistItemCreateIn,
    WatchlistItemOut,
    WatchlistListOut,
    WatchlistOut,
)
from app.services import watchlists as watchlist_service

router = APIRouter(tags=["watchlists"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


@router.get("/watchlists", response_model=WatchlistListOut, operation_id="listWatchlists")
def list_watchlists(auth: CurrentAuth, db: DbSession) -> WatchlistListOut:
    rows = watchlist_service.list_watchlists(db, user_id=auth.user.id)
    return WatchlistListOut(items=[WatchlistOut(**row) for row in rows])


@router.post("/watchlists", response_model=WatchlistOut, status_code=201, operation_id="createWatchlist")
def create_watchlist(body: WatchlistCreateIn, auth: CsrfAuth, db: DbSession, now: Now) -> WatchlistOut:
    return WatchlistOut(**watchlist_service.create_watchlist(db, user_id=auth.user.id, name=body.name, now=now))


@router.patch("/watchlists/{watchlist_id}", response_model=WatchlistOut, operation_id="updateWatchlist")
def update_watchlist(
    watchlist_id: str, body: WatchlistCreateIn, auth: CsrfAuth, db: DbSession, now: Now
) -> WatchlistOut:
    row = watchlist_service.rename_watchlist(
        db, user_id=auth.user.id, watchlist_id=watchlist_id, name=body.name, now=now
    )
    return WatchlistOut(**row)


@router.delete("/watchlists/{watchlist_id}", status_code=204, operation_id="deleteWatchlist")
def delete_watchlist(watchlist_id: str, auth: CsrfAuth, db: DbSession) -> Response:
    watchlist_service.delete_watchlist(db, user_id=auth.user.id, watchlist_id=watchlist_id)
    return Response(status_code=204)


@router.post(
    "/watchlists/{watchlist_id}/items",
    response_model=WatchlistItemOut,
    status_code=201,
    operation_id="addWatchlistItem",
)
def add_watchlist_item(
    watchlist_id: str, body: WatchlistItemCreateIn, auth: CsrfAuth, db: DbSession, now: Now
) -> WatchlistItemOut:
    row = watchlist_service.add_item(
        db, user_id=auth.user.id, watchlist_id=watchlist_id, asset_id=body.asset_id, now=now
    )
    return WatchlistItemOut(**row)


@router.delete("/watchlists/{watchlist_id}/items", status_code=204, operation_id="removeWatchlistItem")
def remove_watchlist_item(
    watchlist_id: str,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
    asset_id: Annotated[str, Query(min_length=1, max_length=20)],
) -> Response:
    watchlist_service.remove_item(db, user_id=auth.user.id, watchlist_id=watchlist_id, asset_id=asset_id, now=now)
    return Response(status_code=204)


@router.get("/watchlists/{watchlist_id}/quotes", response_model=QuoteListOut, operation_id="getWatchlistQuotes")
def get_watchlist_quotes(
    watchlist_id: str, auth: CurrentAuth, db: DbSession, now: Now, as_of: AsOfQuery = None
) -> QuoteListOut:
    rows = watchlist_service.quotes(db, user_id=auth.user.id, watchlist_id=watchlist_id, as_of=as_of, now=now)
    return QuoteListOut(quotes=[QuoteOut(**row) for row in rows])


@router.get("/screener", response_model=ScreenerResultOut, operation_id="screenAssets")
def screen_assets(
    auth: CurrentAuth,
    db: DbSession,
    now: Now,
    exchange: Annotated[str | None, Query(max_length=10)] = None,
    asset_type: Annotated[str | None, Query(max_length=20)] = None,
    sector: Annotated[str | None, Query(max_length=100)] = None,
    price_min: Annotated[str | None, Query(max_length=32)] = None,
    price_max: Annotated[str | None, Query(max_length=32)] = None,
    change_days: Annotated[str | None, Query(max_length=8)] = None,
    change_min: Annotated[str | None, Query(max_length=32)] = None,
    change_max: Annotated[str | None, Query(max_length=32)] = None,
    sort: Annotated[str | None, Query(max_length=16)] = None,
    page: Annotated[str | None, Query(max_length=8)] = None,
    page_size: Annotated[str | None, Query(max_length=8)] = None,
) -> ScreenerResultOut:
    filters = watchlist_service.parse_screen_filters(
        exchange=exchange,
        asset_type=asset_type,
        sector=sector,
        price_min=price_min,
        price_max=price_max,
        change_days=change_days,
        change_min=change_min,
        change_max=change_max,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ScreenerResultOut(**watchlist_service.screen(db, filters=filters, now=now))
