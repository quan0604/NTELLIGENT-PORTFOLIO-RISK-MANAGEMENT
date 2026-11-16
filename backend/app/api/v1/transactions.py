"""Giao dịch và nắm giữ của một danh mục (listTransactions, createTransaction, getHoldings).

Danh mục của người khác trả 404 trước khi kiểm tra đầu vào. Thứ tự: phiên (401), CSRF (403), quyền sở hữu (404),
đầu vào (422), rồi khóa và ghi trong service.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.models import Portfolio
from app.db.session import get_db
from app.schemas.transaction import HoldingsOut, TransactionCreate, TransactionListOut, TransactionOut
from app.services import portfolio as portfolio_service
from app.services import transactions as transaction_service

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["transactions"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


def owned_portfolio(portfolio_id: str, auth: CurrentAuth, db: DbSession) -> Portfolio:
    return portfolio_service.get_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)


OwnedPortfolio = Annotated[Portfolio, Depends(owned_portfolio)]


@router.get("/transactions", response_model=TransactionListOut)
def list_transactions(
    portfolio: OwnedPortfolio,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=100000000)] = 0,
) -> TransactionListOut:
    total, items = transaction_service.list_transactions(db, portfolio_id=portfolio.id, limit=limit, offset=offset)
    return TransactionListOut(total=total, limit=limit, offset=offset, items=items)


@router.post("/transactions", status_code=201, response_model=TransactionOut)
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


@router.get("/holdings", response_model=HoldingsOut)
def get_holdings(
    portfolio: OwnedPortfolio,
    db: DbSession,
    now: Now,
    as_of: Annotated[str | None, Query()] = None,
) -> HoldingsOut:
    day = transaction_service.validate_as_of(as_of, now=now)
    return transaction_service.holdings(db, portfolio_id=portfolio.id, as_of=day, now=now)
