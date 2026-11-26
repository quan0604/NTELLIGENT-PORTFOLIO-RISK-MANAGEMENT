"""Danh mục của chính người dùng đăng nhập (listPortfolios, createPortfolio, getPortfolio, updatePortfolio)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.models import Portfolio
from app.db.session import get_db
from app.schemas.portfolio import PortfolioCreate, PortfolioListOut, PortfolioOut, PortfolioUpdate
from app.services import portfolio as portfolio_service
from app.services import transactions as transaction_service

router = APIRouter(prefix="/portfolios", tags=["portfolios"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


def _portfolio_out(portfolio: Portfolio, transaction_count: int = 0) -> PortfolioOut:
    return PortfolioOut(
        id=str(portfolio.id),
        name=portfolio.name,
        description=portfolio.description,
        base_currency=portfolio.base_currency,
        transaction_count=transaction_count,
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
        kind=portfolio.kind,
    )


@router.get("", response_model=PortfolioListOut)
def list_portfolios(auth: CurrentAuth, db: DbSession) -> PortfolioListOut:
    items = portfolio_service.list_portfolios(db, user_id=auth.user.id)
    counts = transaction_service.count_transactions(db, [p.id for p in items])
    return PortfolioListOut(items=[_portfolio_out(p, counts.get(p.id, 0)) for p in items])


@router.post("", status_code=201, response_model=PortfolioOut)
def create_portfolio(
    body: PortfolioCreate,
    request: Request,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> PortfolioOut:
    portfolio = portfolio_service.create_portfolio(
        db,
        user_id=auth.user.id,
        name=body.name,
        description=body.description,
        base_currency=body.base_currency or portfolio_service.default_base_currency(db, user_id=auth.user.id),
        kind=body.kind,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return _portfolio_out(portfolio)


@router.get("/{portfolio_id}", response_model=PortfolioOut)
def get_portfolio(portfolio_id: str, auth: CurrentAuth, db: DbSession) -> PortfolioOut:
    portfolio = portfolio_service.get_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)
    counts = transaction_service.count_transactions(db, [portfolio.id])
    return _portfolio_out(portfolio, counts.get(portfolio.id, 0))


@router.patch("/{portfolio_id}", response_model=PortfolioOut)
def update_portfolio(
    portfolio_id: str,
    body: PortfolioUpdate,
    request: Request,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> PortfolioOut:
    changes = body.model_dump(exclude_unset=True)
    portfolio = portfolio_service.update_portfolio(
        db,
        user_id=auth.user.id,
        portfolio_id=portfolio_id,
        changes=changes,
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    counts = transaction_service.count_transactions(db, [portfolio.id])
    return _portfolio_out(portfolio, counts.get(portfolio.id, 0))
