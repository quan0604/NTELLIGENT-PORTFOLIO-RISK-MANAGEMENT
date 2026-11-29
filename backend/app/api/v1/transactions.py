"""Giao dịch và nắm giữ của một danh mục (listTransactions, createTransaction, getHoldings).

Danh mục của người khác trả 404 trước khi kiểm tra đầu vào. Thứ tự: phiên (401), CSRF (403), quyền sở hữu (404),
đầu vào (422), rồi khóa và ghi trong service.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Union

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Discriminator, Tag, WithJsonSchema
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.models import Portfolio
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.transaction import HoldingsOut, TransactionCreate, TransactionListOut, TransactionOut
from app.schemas.transaction_v2 import V2_ONLY_FIELDS, V2_ONLY_TYPES, TransactionCreateV2
from app.services import paper_groups
from app.services import portfolio as portfolio_service
from app.services import analytics_v2
from app.services import portfolio_v2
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


def _body_contract(value: Any) -> str:
    """v2 khi thân có trường chỉ có ở v2 hoặc loại chỉ có ở v2 (LĐ-V2-01). Còn lại đi qua schema v1, giữ nguyên lỗi v1."""
    if isinstance(value, TransactionCreateV2):
        return "v2"
    if isinstance(value, TransactionCreate):
        return "v1"
    if isinstance(value, dict) and (V2_ONLY_FIELDS.intersection(value) or value.get("type") in V2_ONLY_TYPES):
        return "v2"
    return "v1"


CreateBody = Annotated[
    Union[Annotated[TransactionCreate, Tag("v1")], Annotated[TransactionCreateV2, Tag("v2")]],
    Discriminator(_body_contract),
]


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
) -> TransactionListOut | JSONResponse:
    if analytics_v2.uses_v2_read(db, portfolio):
        # Danh mục đa tiền tệ: mỗi dòng theo bộ định dạng v2 (tiền theo đồng tiền, fx_exchange, stock_dividend), như
        # đường tạo giao dịch v2 và báo cáo. Schema v1 không biểu diễn được các loại này.
        total, rows = transaction_service.list_transaction_rows(db, portfolio_id=portfolio.id, limit=limit, offset=offset)
        items = [portfolio_v2.to_out(db, row).model_dump(mode="json") for row in rows]
        return JSONResponse(content={"total": total, "limit": limit, "offset": offset, "items": items})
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
        403: error_response(
            "Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`), hoặc danh mục là danh mục giấy của nhóm, chỉ nhận ghi từ "
            "vốn ban đầu và khớp lệnh (`forbidden`)."
        ),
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
    body: CreateBody,
    request: Request,
    response: Response,
    db: DbSession,
    now: Now,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TransactionOut | JSONResponse:
    paper_groups.reject_manual_write(portfolio)
    if isinstance(body, TransactionCreateV2):
        # Thân v2 chưa có schema phản hồi trong hợp đồng (chờ DO), nên trả JSON trực tiếp; schema v1 không đổi.
        v2 = portfolio_v2.create_transaction_v2(
            db,
            portfolio_id=portfolio.id,
            user_id=auth.user.id,
            body=body,
            idempotency_key=idempotency_key,
            now=now,
            ip_address=client_ip(request),
            request_id=request_id_of(request),
        )
        headers = {"Idempotent-Replayed": "true"} if v2.replayed else {}
        payload = portfolio_v2.to_out(db, v2.transaction).model_dump(mode="json")
        return JSONResponse(content=payload, status_code=201, headers=headers)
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
    if analytics_v2.uses_v2_read(db, portfolio):
        # Đường đa tiền tệ (B1 V2): sổ engine theo tiền cơ sở; danh mục USD thuần giữ đường v1 bên dưới.
        return JSONResponse(analytics_v2.holdings(db, portfolio=portfolio, as_of=day, now=now).model_dump(mode="json"))
    return transaction_service.holdings(db, portfolio_id=portfolio.id, as_of=day, now=now)
