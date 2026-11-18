"""Giao dịch và nắm giữ của một danh mục (listTransactions, createTransaction, getHoldings).

Danh mục của người khác trả 404 trước khi kiểm tra đầu vào. Thứ tự: phiên (401), CSRF (403), quyền sở hữu (404),
đầu vào (422), rồi khóa và ghi trong service.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import WithJsonSchema
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.models import Portfolio
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.transaction import HoldingsOut, TransactionCreate, TransactionListOut, TransactionOut
from app.services import portfolio as portfolio_service
from app.services import transactions as transaction_service

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["transactions"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]

# Khai báo mã lỗi theo openapi.yaml (test_openapi_runtime_t08.py so khớp từng mã).
UNAUTHENTICATED = error_response("Chưa đăng nhập (`unauthenticated`) hoặc phiên hết hạn (`session_expired`).")
NOT_FOUND = error_response("Không tồn tại hoặc không thuộc về bạn (`not_found`). Hai trường hợp không phân biệt.")
VALIDATION_ERROR = error_response("Dữ liệu không hợp lệ. `details` liệt kê từng trường.")


def owned_portfolio(portfolio_id: str, auth: CurrentAuth, db: DbSession) -> Portfolio:
    return portfolio_service.get_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)


OwnedPortfolio = Annotated[Portfolio, Depends(owned_portfolio)]


@router.get(
    "/transactions",
    response_model=TransactionListOut,
    operation_id="listTransactions",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def list_transactions(
    portfolio: OwnedPortfolio,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=100000000)] = 0,
) -> TransactionListOut:
    total, items = transaction_service.list_transactions(db, portfolio_id=portfolio.id, limit=limit, offset=offset)
    return TransactionListOut(total=total, limit=limit, offset=offset, items=items)


@router.post(
    "/transactions",
    status_code=201,
    response_model=TransactionOut,
    operation_id="createTransaction",
    responses={
        201: {
            "headers": {
                "Idempotent-Replayed": {
                    "description": "`true` khi là kết quả gửi lại của cùng `Idempotency-Key` và cùng nội dung.",
                    "schema": {"type": "string", "enum": ["true"]},
                }
            }
        },
        401: UNAUTHENTICATED,
        403: error_response("Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`)."),
        404: NOT_FOUND,
        409: error_response(
            "Không ghi vì làm lịch sử vi phạm số dư (`insufficient_cash`, `insufficient_quantity`) hoặc "
            "`Idempotency-Key` đã dùng cho nội dung khác (`idempotency_key_reused`)."
        ),
        422: VALIDATION_ERROR,
    },
)
def create_transaction(
    auth: CsrfAuth,
    portfolio: OwnedPortfolio,
    body: TransactionCreate,
    request: Request,
    response: Response,
    db: DbSession,
    now: Now,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TransactionOut:
    result = transaction_service.create_transaction(
        db,
        portfolio_id=portfolio.id,
        user_id=auth.user.id,
        body=body,
        idempotency_key=idempotency_key,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    if result.replayed:
        response.headers["Idempotent-Replayed"] = "true"
    return transaction_service.to_transaction_out(result.transaction, result.symbol)


@router.get(
    "/holdings",
    response_model=HoldingsOut,
    operation_id="getHoldings",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_holdings(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    # Khớp components.parameters.HoldingsAsOf của hợp đồng: chuỗi ngày, không nullable. WithJsonSchema chỉ đổi schema
    # công bố; ngày sai vẫn đi qua validate_as_of và trả 422 như trước.
    as_of: Annotated[
        str | None,
        Query(),
        WithJsonSchema({"type": "string", "format": "date"}),
    ] = None,
) -> HoldingsOut:
    day = transaction_service.validate_as_of(as_of, now=now)
    return transaction_service.holdings(db, portfolio_id=portfolio.id, as_of=day, now=now)
