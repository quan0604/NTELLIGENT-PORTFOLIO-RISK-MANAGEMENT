"""Schema của nhập sao kê (V2B2 · E3). Khớp ImportTemplate, ImportBatch, ImportCommitRequest, ImportCommitResult."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ImportTemplateOut(BaseModel):
    id: str
    code: str
    name: str
    file_kind: Literal["csv", "xlsx"]
    column_map: dict[str, Any]
    date_format: str
    decimal_sep: str
    owner_user_id: str | None


class ImportTemplateListOut(BaseModel):
    items: list[ImportTemplateOut]


class ImportBatchOut(BaseModel):
    id: str
    portfolio_id: str
    status: Literal["preview", "committed", "failed"]
    rows_total: int = Field(ge=0)
    rows_ok: int = Field(ge=0)
    rows_error: int = Field(ge=0)
    errors: list[dict[str, Any]]
    sample: list[dict[str, Any]]
    file_sha256: str
    file_name: str | None = Field(default=None, max_length=120)
    template_code: str
    created_at: datetime
    committed_at: datetime | None


class ImportBatchListOut(BaseModel):
    items: list[ImportBatchOut]


class ImportCommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["all_or_nothing", "valid_only"]


class ImportCommitResultOut(BaseModel):
    batch_id: str
    status: Literal["committed", "failed"]
    created: int = Field(ge=0)
    existing: int = Field(ge=0)
    errors: list[dict[str, Any]]
    reimport_new: int = Field(ge=0)
    final_cash: str
