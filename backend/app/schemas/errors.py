"""Hình dạng lỗi trong OpenAPI, khớp components/schemas/Error và ErrorDetail của openapi.yaml.

Chỉ dùng để khai báo tài liệu qua `responses=` của route. Thân lỗi thật vẫn do app/core/errors.py tạo,
và test_openapi_runtime_t08.py đối chiếu cả hai với hợp đồng.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from pydantic import BaseModel, Field

# Số còn thiếu: dương, không dấu trừ, có ít nhất một chữ số khác 0. Cùng ngôn ngữ với pattern
# ^(?!0+(\.0*)?$)\d+(\.\d+)?$ của openapi.yaml, viết lại không dùng lookahead vì pydantic (Rust regex) không hỗ trợ.
SHORTFALL_PATTERN = r"^(\d*[1-9]\d*(\.\d+)?|0+\.\d*[1-9]\d*)$"


class ErrorDetail(BaseModel):
    field: str = Field(description="Tên trường trong thân yêu cầu.")
    code: str
    message: str
    transaction_id: str | None = None
    sequence: int | None = None
    trade_date: date | None = None
    shortfall: Annotated[str, Field(pattern=SHORTFALL_PATTERN)] | None = None
    symbol: str | None = None


class ErrorBody(BaseModel):
    code: str = Field(description="Mã ổn định, giao diện rẽ nhánh theo mã này.")
    message: str = Field(description="Câu hiển thị cho người dùng.")
    details: list[ErrorDetail]
    retry_after_seconds: int | None = Field(default=None, description="Chỉ có ở too_many_attempts.")
    request_id: str


class Error(BaseModel):
    error: ErrorBody


def error_response(description: str) -> dict[str, Any]:
    """Một mã lỗi của route: mô tả và schema Error (đường dẫn $ref tới components/schemas/Error)."""
    return {"model": Error, "description": description}
