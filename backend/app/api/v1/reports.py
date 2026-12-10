"""Báo cáo định kỳ (V2B4 · E6): tạo, danh sách, trạng thái và tải tệp.

Thứ tự kiểm: phiên (401), CSRF khi ghi (403), quyền sở hữu danh mục (404), rồi thân yêu cầu (422), rồi quota tạo (429). Thân được nhận
thô và kiểm sau bước sở hữu để danh mục của người khác luôn trả 404 trước 422, cùng quy ước với analytics.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.api.v1.transactions import NOT_FOUND, UNAUTHENTICATED, VALIDATION_ERROR
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.models import ReportJob
from app.db.session import get_db
from app.schemas.errors import error_response
from app.schemas.report import ReportCreate, ReportJobListOut, ReportJobOut
from app.services import portfolio as portfolio_service
from app.services import reports as report_service

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["reports"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
AppSettings = Annotated[Settings, Depends(get_settings)]

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
REPORT_RESPONSES = {401: UNAUTHENTICATED, 403: NOT_FOUND, 404: NOT_FOUND, 422: VALIDATION_ERROR}
REPORT_RATE_LIMITED = error_response("Quá 20 lần tạo báo cáo trong 10 phút (`rate_limited`). Có `Retry-After`.")


def _job_out(job: ReportJob, report_dir: str) -> ReportJobOut:
    return ReportJobOut(
        id=str(job.id),
        portfolio_id=str(job.portfolio_id),
        period_kind=job.period_kind,  # type: ignore[arg-type]
        period_start=job.period_start,
        period_end=job.period_end,
        format=job.format,  # type: ignore[arg-type]
        status=job.status,  # type: ignore[arg-type]
        created_at=job.created_at,
        finished_at=job.finished_at,
        file_sha256=job.file_sha256,
        file_size=report_service.file_size_for(report_dir, job),
        error_code=job.error_code,
        iprm_version=job.iprm_version,
    )


def _body_or_422(payload: Any) -> ReportCreate:
    if not isinstance(payload, dict):
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=[{"field": "body", "code": "invalid_format", "message": "Thân yêu cầu phải là một đối tượng JSON."}])
    try:
        return ReportCreate.model_validate(payload)
    except ValidationError as exc:
        details: list[dict[str, str]] = []
        for err in exc.errors():
            loc = err.get("loc") or ()
            field = str(loc[0]) if loc else "body"
            message = str(err.get("msg", "")).removeprefix("Value error, ")
            code = "invalid_format" if err.get("type") == "value_error" else "invalid_value"
            if err.get("type") == "missing":
                code = "required"
            elif err.get("type") == "literal_error" or err.get("type") == "enum":
                code = "invalid_value"
            details.append({"field": field, "code": code, "message": message})
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=details) from None


@router.post(
    "/reports",
    status_code=202,
    response_model=ReportJobOut,
    operation_id="createReport",
    responses={
        **REPORT_RESPONSES,
        403: error_response("Thiếu hoặc sai `X-CSRF-Token` (`csrf_failed`)."),
        429: REPORT_RATE_LIMITED,
    },
)
def create_report(
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
    settings: AppSettings,
    portfolio_id: str,
    payload: Annotated[Any, Body()] = None,
) -> ReportJobOut:
    """Chỉ xếp hàng (queued). Worker `build-reports` (volume dùng chung) tạo tệp; API không chạy tác vụ nền."""
    portfolio = portfolio_service.get_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)
    body = _body_or_422(payload)
    # Kỳ chưa bắt đầu (sau hôm nay New York) bị từ chối ngay, không xếp hàng rồi thất bại trong worker.
    report_service.check_period_not_future(body.period_start, now=now)
    if body.include_ai_summary:
        # Phần AI của báo cáo cần trợ lý đã bật (E9); chưa bật thì 403 đúng hợp đồng.
        if not auth.user.assistant_enabled:
            raise ApiError(403, "assistant_disabled", "Bạn chưa bật trợ lý AI trong hồ sơ.")
    report_service.enforce_create_rate(db, user_id=auth.user.id, now=now)
    job = report_service.create_job(
        db,
        portfolio=portfolio,
        created_by=auth.user.id,
        period_kind=body.period_kind,
        period_start=body.period_start,
        period_end=body.period_end,
        fmt=body.format,
        include_ai_summary=body.include_ai_summary,
        now=now,
    )
    return _job_out(job, settings.report_dir)


@router.get(
    "/reports",
    response_model=ReportJobListOut,
    operation_id="listReports",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND},
)
def list_reports(auth: CurrentAuth, db: DbSession, settings: AppSettings, portfolio_id: str) -> ReportJobListOut:
    portfolio = portfolio_service.get_portfolio(db, user_id=auth.user.id, portfolio_id=portfolio_id)
    rows = db.scalars(
        select(ReportJob).where(ReportJob.portfolio_id == portfolio.id).order_by(ReportJob.created_at.desc(), ReportJob.id)
    ).all()
    return ReportJobListOut(items=[_job_out(row, settings.report_dir) for row in rows])


def _job_for(db: Session, auth_user_id: uuid.UUID, portfolio_id: str, job_id: str) -> ReportJob:
    portfolio = portfolio_service.get_portfolio(db, user_id=auth_user_id, portfolio_id=portfolio_id)
    try:
        jid = uuid.UUID(job_id)
    except ValueError:
        raise ApiError(404, "not_found", "Không tìm thấy báo cáo.") from None
    job = db.scalar(select(ReportJob).where(ReportJob.id == jid, ReportJob.portfolio_id == portfolio.id))
    if job is None:
        raise ApiError(404, "not_found", "Không tìm thấy báo cáo.")
    return job


@router.get(
    "/reports/{job_id}",
    response_model=ReportJobOut,
    operation_id="getReport",
    responses={401: UNAUTHENTICATED, 404: NOT_FOUND},
)
def get_report(auth: CurrentAuth, db: DbSession, settings: AppSettings, portfolio_id: str, job_id: str) -> ReportJobOut:
    return _job_out(_job_for(db, auth.user.id, portfolio_id, job_id), settings.report_dir)


@router.get(
    "/reports/{job_id}/file",
    operation_id="downloadReport",
    responses={
        200: {"description": "Tệp báo cáo.", "content": {"application/octet-stream": {}}},
        401: UNAUTHENTICATED,
        404: NOT_FOUND,
    },
)
def download_report(
    auth: CurrentAuth, db: DbSession, settings: AppSettings, portfolio_id: str, job_id: str
) -> Response:
    job = _job_for(db, auth.user.id, portfolio_id, job_id)
    if job.status != "done":
        # Hợp đồng không có mã 409 cho tệp chưa sẵn sàng; dùng 404 report_not_ready (xem ghi chú bàn giao).
        raise ApiError(404, "report_not_ready", "Báo cáo chưa sẵn sàng để tải.")
    path = report_service.file_path_for(settings.report_dir, job)
    try:
        data = path.read_bytes()
    except OSError:
        raise ApiError(404, "report_not_ready", "Báo cáo chưa sẵn sàng để tải.") from None
    if report_service.sha256_hex(data) != job.file_sha256:
        raise ApiError(500, "report_integrity_failed", "Tệp báo cáo không khớp mã băm đã ghi.")
    filename = f"bao-cao-{job.period_start.isoformat()}-{job.period_end.isoformat()}.{job.format}"
    return Response(
        content=data,
        media_type=MEDIA_TYPES[job.format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )
