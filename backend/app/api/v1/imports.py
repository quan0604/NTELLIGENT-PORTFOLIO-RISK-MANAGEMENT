"""Nhập sao kê (V2B2 · E3, FX-4): mẫu, tải lên và xem trước, xác nhận ghi.

Thứ tự: phiên (401), CSRF với thao tác ghi (403), quyền sở hữu danh mục (404), quota tải lên (429), rồi tệp
và tham số (413, 422). Lần tải lên đã tới kiểm tra tệp được tính vào quota, kể cả khi bị 413 hoặc 422.
Tệp tối đa 2 MB và 5.000 dòng. Tệp gốc không được lưu. Nginx chặn thân trên 3 MB trước khi tới ứng dụng.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR, OwnedPortfolio
from app.core.clock import get_now
from app.db.session import get_db
from app.schemas.import_batch import (
    ImportBatchListOut,
    ImportBatchOut,
    ImportCommitRequest,
    ImportCommitResultOut,
    ImportTemplateListOut,
    ImportTemplateOut,
)
from app.schemas.errors import error_response
from app.services import imports as import_service
from app.services import paper_groups
from app.services.imports import MAX_FILE_BYTES

router = APIRouter(tags=["imports"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
PAYLOAD_TOO_LARGE = error_response(
    "Tệp vượt 2 MB (`file_too_large`, từ ứng dụng). Thân trên 3 MB bị Nginx chặn với `payload_too_large` trước khi tới đây."
)
RATE_LIMITED = error_response("Quá 20 lần tải lên trong 10 phút (`rate_limited`). Có `Retry-After`.")
CONFLICT = error_response("Lô đã được ghi (`already_committed`).")


@router.get("/import-templates", response_model=ImportTemplateListOut, operation_id="listImportTemplates")
def list_import_templates(auth: CurrentAuth, db: DbSession) -> ImportTemplateListOut:
    rows = import_service.list_templates(db, user_id=auth.user.id)
    return ImportTemplateListOut(items=[ImportTemplateOut(**row) for row in rows])


@router.post(
    "/portfolios/{portfolio_id}/imports",
    response_model=ImportBatchOut,
    status_code=202,
    operation_id="uploadImport",
    responses={
        401: UNAUTHENTICATED,
        403: NOT_FOUND,
        404: NOT_FOUND,
        413: PAYLOAD_TOO_LARGE,
        422: VALIDATION_ERROR,
        429: RATE_LIMITED,
    },
)
def upload_import(
    portfolio: OwnedPortfolio,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
    file: Annotated[UploadFile, File(description="Tệp CSV hoặc XLSX theo mẫu, tối đa 2 MB và 5.000 dòng.")],
    template_id: Annotated[str, Form(max_length=20)],
) -> ImportBatchOut:
    # Đọc tối đa 2 MB + 1 byte để biết tệp vượt giới hạn. Kiểm tra kích thước nằm trong service, sau quota.
    content = file.file.read(MAX_FILE_BYTES + 1)
    row = import_service.preview_upload(
        db,
        portfolio=portfolio,
        user_id=auth.user.id,
        template_id=template_id,
        file_name=file.filename,
        content=content,
        now=now,
    )
    return ImportBatchOut(**row)


@router.get(
    "/portfolios/{portfolio_id}/imports",
    response_model=ImportBatchListOut,
    operation_id="listImports",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND},
)
def list_imports(portfolio: OwnedPortfolio, auth: CurrentAuth, db: DbSession) -> ImportBatchListOut:
    return ImportBatchListOut(items=[ImportBatchOut(**row) for row in import_service.list_batches(db, portfolio=portfolio)])


@router.post(
    "/portfolios/{portfolio_id}/imports/{batch_id}/commit",
    response_model=ImportCommitResultOut,
    operation_id="commitImport",
    responses={
        401: UNAUTHENTICATED,
        403: error_response(
            "Thiếu `X-CSRF-Token` (`csrf_failed`), hoặc danh mục là danh mục giấy của nhóm, không nhận ghi từ sao kê "
            "(`forbidden`). Lô giữ nguyên trạng thái `preview`."
        ),
        404: NOT_FOUND,
        409: CONFLICT,
        422: VALIDATION_ERROR,
    },
)
def commit_import(
    batch_id: str,
    body: ImportCommitRequest,
    portfolio: OwnedPortfolio,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> ImportCommitResultOut:
    paper_groups.reject_manual_write(portfolio)
    result = import_service.commit_batch(
        db, portfolio=portfolio, batch_id=batch_id, mode=body.mode, user_id=auth.user.id, now=now
    )
    return ImportCommitResultOut(**result)
