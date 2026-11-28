"""Lệnh giấy (V2B3 · E8, FX-6): đặt lệnh và xem lệnh của chính mình trong danh mục giấy của nhóm.

Thứ tự: phiên (401), CSRF với thao tác ghi (403), quyền sở hữu và danh mục giấy (404), rồi tham số (422).
Lệnh sai lô được ghi với `status: rejected` và trả 201, theo hợp đồng. Khớp lệnh chạy ở job `match-paper-orders`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.session import get_db
from app.schemas.errors import error_response
from app.services import paper_trading

router = APIRouter(tags=["paper"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
CSRF_OR_FORBIDDEN = error_response("Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`).")


class PaperOrderCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str
    side: str
    quantity: str


@router.post(
    "/portfolios/{portfolio_id}/paper-orders",
    status_code=201,
    operation_id="createPaperOrder",
    responses={401: UNAUTHENTICATED, 403: CSRF_OR_FORBIDDEN, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def create_paper_order(
    portfolio_id: str,
    body: PaperOrderCreateIn,
    request: Request,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> dict[str, Any]:
    order = paper_trading.create_order(
        db,
        user_id=auth.user.id,
        portfolio_id=portfolio_id,
        asset_id=body.asset_id,
        side=body.side,
        quantity=body.quantity,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return paper_trading.order_out(db, order)


@router.get(
    "/portfolios/{portfolio_id}/paper-orders",
    operation_id="listPaperOrders",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND},
)
def list_paper_orders(portfolio_id: str, auth: CurrentAuth, db: DbSession) -> dict[str, Any]:
    portfolio, _group = paper_trading.owned_paper_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)
    return {"items": [paper_trading.order_out(db, order) for order in paper_trading.list_orders(db, portfolio=portfolio)]}
