"""Hợp đồng báo cáo định kỳ (V2B4 · E6): ReportCreate, ReportJob, ReportJobList.

Kiểm kỳ báo cáo ở đây để lỗi trả 422 qua trình xử lý chung (field, code, message), đúng thứ tự: 401, 403, 404, 422.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PeriodKind = Literal["month", "quarter", "year", "custom"]
ReportFormat = Literal["pdf", "xlsx"]
JobStatus = Literal["queued", "running", "done", "failed"]


class ReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_kind: PeriodKind
    period_start: date
    period_end: date
    format: ReportFormat
    include_ai_summary: bool = False

    @model_validator(mode="after")
    def _check_period(self) -> ReportCreate:
        start, end = self.period_start, self.period_end
        if end < start:
            raise ValueError("period_end phải không trước period_start.")
        if self.period_kind == "month":
            if start.day != 1 or end != _month_end(start):
                raise ValueError("Kỳ tháng phải từ ngày 1 đến cuối tháng.")
        elif self.period_kind == "quarter":
            if start.day != 1 or start.month not in (1, 4, 7, 10) or end != _quarter_end(start):
                raise ValueError("Kỳ quý phải từ ngày 1 của quý đến cuối quý.")
        elif self.period_kind == "year":
            if (start.month, start.day) != (1, 1) or (end.month, end.day) != (12, 31) or end.year != start.year:
                raise ValueError("Kỳ năm phải từ 01-01 đến 31-12 cùng năm.")
        return self


def _month_end(day: date) -> date:
    nxt = date(day.year + (day.month // 12), day.month % 12 + 1, 1)
    return date.fromordinal(nxt.toordinal() - 1)


def _quarter_end(start: date) -> date:
    last_month = start.month + 2
    return _month_end(date(start.year, last_month, 1))


class ReportJobOut(BaseModel):
    id: str
    portfolio_id: str
    period_kind: PeriodKind
    period_start: date
    period_end: date
    format: ReportFormat
    status: JobStatus
    created_at: datetime
    finished_at: datetime | None = None
    file_sha256: str | None = None
    # Số byte của tệp đã khớp `file_sha256`; null khi chưa có tệp (xem report_service.file_size_for).
    file_size: int | None = Field(default=None, ge=0)
    error_code: str | None = None
    iprm_version: str | None = None


class ReportJobListOut(BaseModel):
    items: list[ReportJobOut]
