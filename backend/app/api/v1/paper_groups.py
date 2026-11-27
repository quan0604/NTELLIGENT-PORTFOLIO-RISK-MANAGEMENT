"""Nhóm giao dịch giấy (V2B3 · E8): tạo nhóm, tham gia bằng mã.

Thứ tự: phiên (401), CSRF với thao tác ghi (403), rồi tham số (422). Bảng xếp hạng, lệnh giấy và khớp lệnh thuộc T31/T32
tiếp theo và chưa có trong bản này. Người ngoài nhóm không đọc được danh mục giấy của nhóm (404).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, client_ip
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.request_id import request_id_of
from app.db.session import get_db
from app.schemas.paper_group import PaperGroupCreateIn, PaperGroupJoinIn, PaperGroupOut
from app.services import paper_groups as paper_service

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
