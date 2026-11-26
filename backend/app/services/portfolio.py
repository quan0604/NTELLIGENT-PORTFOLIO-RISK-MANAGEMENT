"""Danh mục: mọi truy vấn lọc theo user_id ngay trong câu lệnh (D10).

Không tồn tại và không phải chủ sở hữu đều trả 404 not_found giống hệt nhau.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import Portfolio
from app.services import audit

PORTFOLIO_NAME_CONSTRAINT = "uq_portfolios_user_lower_name"
NOT_FOUND_MESSAGE = "Không tìm thấy tài nguyên."


def _not_found() -> ApiError:
    return ApiError(404, "not_found", NOT_FOUND_MESSAGE)


def _parse_portfolio_id(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except (ValueError, TypeError):
        # Mã không đúng định dạng UUID được coi như không tồn tại, không trả lỗi kiểu khác.
        raise _not_found() from None


def list_portfolios(db: Session, *, user_id: uuid.UUID) -> list[Portfolio]:
    statement = (
        select(Portfolio)
        .where(Portfolio.user_id == user_id)
        .order_by(Portfolio.created_at, Portfolio.id)
    )
    return list(db.scalars(statement))


def get_portfolio(db: Session, *, user_id: uuid.UUID, portfolio_id: str) -> Portfolio:
    pid = _parse_portfolio_id(portfolio_id)
    portfolio = db.scalar(select(Portfolio).where(Portfolio.id == pid, Portfolio.user_id == user_id))
    if portfolio is None:
        raise _not_found()
    return portfolio


def _is_name_conflict(exc: IntegrityError) -> bool:
    diag = getattr(getattr(exc, "orig", None), "diag", None)
    constraint = getattr(diag, "constraint_name", None)
    return constraint == PORTFOLIO_NAME_CONSTRAINT or PORTFOLIO_NAME_CONSTRAINT in str(exc.orig)


def _name_taken() -> ApiError:
    return ApiError(409, "portfolio_name_taken", "Bạn đã có danh mục với tên này.")


def default_base_currency(db: Session, *, user_id: uuid.UUID) -> str:
    """D-V2-01: tài khoản chưa có danh mục nào thì VND; đã có danh mục v1 thì USD (không đổi hành vi client cũ)."""
    has_portfolio = db.scalar(select(Portfolio.id).where(Portfolio.user_id == user_id).limit(1)) is not None
    return "USD" if has_portfolio else "VND"


def create_portfolio(
    db: Session,
    *,
    user_id: uuid.UUID,
    name: str,
    description: str | None,
    base_currency: str = "USD",
    kind: str = "real",
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> Portfolio:
    portfolio = Portfolio(
        kind=kind,
        id=uuid.uuid4(),
        user_id=user_id,
        name=name,
        description=description,
        base_currency=base_currency,
        last_sequence=0,
        created_at=now,
        updated_at=now,
    )
    db.add(portfolio)
    audit.record(
        db,
        action="portfolio.created",
        now=now,
        actor_user_id=user_id,
        entity_type="portfolio",
        entity_id=str(portfolio.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_name_conflict(exc):
            raise _name_taken() from None
        raise
    return portfolio


def update_portfolio(
    db: Session,
    *,
    user_id: uuid.UUID,
    portfolio_id: str,
    changes: dict[str, Any],
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> Portfolio:
    """changes chỉ chứa các trường có trong thân yêu cầu (exclude_unset). Không đổi chủ hay tiền tệ."""
    portfolio = get_portfolio(db, user_id=user_id, portfolio_id=portfolio_id)
    for key, value in changes.items():
        setattr(portfolio, key, value)
    portfolio.updated_at = now
    audit.record(
        db,
        action="portfolio.updated",
        now=now,
        actor_user_id=user_id,
        entity_type="portfolio",
        entity_id=str(portfolio.id),
        ip_address=ip_address,
        request_id=request_id,
        details={"fields": sorted(changes)},
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_name_conflict(exc):
            raise _name_taken() from None
        raise
    return portfolio
