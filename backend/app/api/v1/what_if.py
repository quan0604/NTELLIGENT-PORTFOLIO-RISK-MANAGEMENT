"""Thử trước khi mua (v3). Chủ danh mục gọi, kèm CSRF. Chỉ tính toán, không ghi dữ liệu."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import ReadOnlyCsrfAuth
from app.api.v1.transactions import owned_portfolio
from app.core.clock import get_now
from app.db.models import Portfolio
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.what_if import WhatIfRequest, WhatIfResult
from app.services import what_if as what_if_service

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["analytics"])
DbSession = Annotated[Session, Depends(get_db)]


def owned_portfolio_read_only(portfolio_id: str, auth: ReadOnlyCsrfAuth, db: DbSession) -> Portfolio:
    """Tra danh mục theo chủ sở hữu bằng đúng logic của route giao dịch, với xác thực chỉ đọc (không làm mới phiên)."""
    return owned_portfolio(portfolio_id, auth, db)


OwnedPortfolioReadOnly = Annotated[Portfolio, Depends(owned_portfolio_read_only)]


@router.post(
    "/what-if",
    response_model=WhatIfResult,
    operation_id="previewWhatIf",
    responses={
        401: error_response("Chưa đăng nhập hoặc phiên hết hạn."),
        403: error_response("Thiếu hoặc sai `X-CSRF-Token`."),
        404: error_response("Không có danh mục này."),
        409: error_response("Không đủ tiền (`insufficient_cash`) hoặc không đủ số lượng (`insufficient_quantity`)."),
        422: error_response("Dữ liệu không hợp lệ, thiếu tỷ giá hoặc mã chưa có giá."),
    },
)
def preview_what_if(
    body: WhatIfRequest,
    auth: ReadOnlyCsrfAuth,
    portfolio: OwnedPortfolioReadOnly,
    db: DbSession,
    now: Annotated[datetime, Depends(get_now)],
) -> WhatIfResult:
    return what_if_service.preview(db, portfolio=portfolio, body=body, now=now)
