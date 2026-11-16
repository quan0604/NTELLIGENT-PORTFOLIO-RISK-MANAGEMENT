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

router = APIRouter(prefix="/portfolios", tags=["portfolios"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


def _portfolio_out(portfolio: Portfolio) -> PortfolioOut:
    return PortfolioOut(
        id=str(portfolio.id),
        name=portfolio.name,
        description=portfolio.description,
        base_currency="USD",
        transaction_count=0,  # T08: thay bằng đếm thật khi có bảng transactions.
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
    )


@router.get("", response_model=PortfolioListOut)
def list_portfolios(auth: CurrentAuth, db: DbSession) -> PortfolioListOut:
    items = portfolio_service.list_portfolios(db, user_id=auth.user.id)
    return PortfolioListOut(items=[_portfolio_out(p) for p in items])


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
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return _portfolio_out(portfolio)


@router.get("/{portfolio_id}", response_model=PortfolioOut)
def get_portfolio(portfolio_id: str, auth: CurrentAuth, db: DbSession) -> PortfolioOut:
    portfolio = portfolio_service.get_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)
    return _portfolio_out(portfolio)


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
    return _portfolio_out(portfolio)
