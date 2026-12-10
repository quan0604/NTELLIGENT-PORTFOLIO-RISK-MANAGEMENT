"""Nhóm giao dịch giấy (V2B3 · E8): tạo nhóm, tham gia bằng mã, bảng xếp hạng.

Thứ tự: phiên (401), CSRF với thao tác ghi (403), rồi tham số (422). Người ngoài nhóm không đọc được danh mục giấy
hay bảng xếp hạng của nhóm (404). Bảng xếp hạng tách khỏi bảng xếp hạng chính.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth, client_ip
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.models import PaperGroup
from app.db.session import get_db
from app.schemas.paper_group import PaperGroupCreateIn, PaperGroupJoinIn, PaperGroupListOut, PaperGroupOut
from app.services import paper_groups as paper_service
from app.services import paper_trading

router = APIRouter(tags=["paper-groups"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


@router.post(
    "/paper-groups",
    response_model=PaperGroupOut,
    status_code=201,
    operation_id="createPaperGroup",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 422: VALIDATION_ERROR},
)
def create_paper_group(body: PaperGroupCreateIn, request: Request, auth: CsrfAuth, db: DbSession, now: Now) -> PaperGroupOut:
    row = paper_service.create_group(
        db,
        user_id=auth.user.id,
        body=body.model_dump(),
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return PaperGroupOut(**row)


@router.get(
    "/paper-groups",
    response_model=PaperGroupListOut,
    operation_id="listPaperGroups",
    responses={401: UNAUTHENTICATED},
)
def list_paper_groups(auth: CurrentAuth, db: DbSession) -> dict[str, Any]:
    return {"items": paper_service.list_groups(db, user_id=auth.user.id)}


@router.post(
    "/paper-groups/join",
    response_model=PaperGroupOut,
    operation_id="joinPaperGroup",
    responses={401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 409: NOT_FOUND, 422: VALIDATION_ERROR},
)
def join_paper_group(body: PaperGroupJoinIn, request: Request, auth: CsrfAuth, db: DbSession, now: Now) -> PaperGroupOut:
    row = paper_service.join_group(
        db,
        user_id=auth.user.id,
        join_code=body.join_code,
        today=now.date(),
        now=now,
        ip_address=client_ip(request),
        request_id=request_id_of(request),
    )
    return PaperGroupOut(**row)


@router.get(
    "/paper-groups/{group_id}/leaderboard",
    operation_id="getPaperLeaderboard",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND, 422: VALIDATION_ERROR},
)
def get_paper_leaderboard(
    group_id: str,
    auth: CurrentAuth,
    db: DbSession,
    now: Now,
    as_of: str | None = Query(default=None),
) -> dict[str, Any]:
    paper_service.member_portfolio(db, user_id=auth.user.id, group_id=group_id)
    group = db.get(PaperGroup, uuid.UUID(group_id))
    target = paper_trading.resolve_as_of(db, raw=as_of, today=paper_trading.local_today(db, now))
    return paper_trading.leaderboard(db, group=group, as_of=target, now=now)
