"""Hình dạng lỗi trong OpenAPI, khớp components/schemas/Error và ErrorDetail của openapi.yaml.

Chỉ dùng để khai báo tài liệu qua `responses=` của route. Không dùng để kiểm đầu vào: thân lỗi thật vẫn do
app/core/errors.py tạo. Schema được chỉnh bằng json_schema_extra để khớp hợp đồng từng trường:

- `trade_date`, `shortfall`, `symbol`, `retry_after_seconds` là tùy chọn (có thể bỏ qua) nhưng không nhận null.
  Pydantic mặc định thêm nhánh null cho `T | None`, nên nhánh đó bị gỡ.
- `transaction_id`, `sequence` là tùy chọn và cho phép null, đúng `type: [..., "null"]` của hợp đồng.
- `shortfall` mang đúng pattern công bố trong hợp đồng.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# Đúng pattern của ErrorDetail.shortfall trong openapi.yaml. Python `re` và JSON Schema đều hiểu lookahead.
SHORTFALL_PATTERN = r"^(?!0+(\.0*)?$)\d+(\.\d+)?$"


def _drop_null(prop: dict[str, Any]) -> None:
    """Trường không nhận null: bỏ nhánh {"type": "null"} và giá trị mặc định Pydantic đặt vào schema."""
    any_of = prop.get("anyOf")
    if any_of is not None:
        kept = [branch for branch in any_of if branch != {"type": "null"}]
        assert len(kept) == 1, f"trường có nhiều hơn một kiểu không null: {any_of}"
        prop.pop("anyOf")
        prop.update(kept[0])
    prop.pop("default", None)
    prop.pop("title", None)


def _detail_shape(schema: dict[str, Any]) -> None:
    props = schema["properties"]
    for name in ("trade_date", "shortfall", "symbol"):
        _drop_null(props[name])
    props["shortfall"]["pattern"] = SHORTFALL_PATTERN


def _body_shape(schema: dict[str, Any]) -> None:
    _drop_null(schema["properties"]["retry_after_seconds"])


class ErrorDetail(BaseModel):
    model_config = ConfigDict(json_schema_extra=_detail_shape)

    field: str = Field(description="Tên trường trong thân yêu cầu.")
    code: str = Field(description="Mã chi tiết, ví dụ `required`, `out_of_range`, `insufficient_cash`.")
    message: str = Field(description="Câu hiển thị cho người dùng.")
    transaction_id: str | None = Field(
        default=None,
        description="Giao dịch đầu tiên bị vi phạm. `null` khi chính giao dịch mới gây vi phạm.",
    )
    sequence: int | None = Field(default=None, description="Thứ tự ghi của `transaction_id`. Cùng quy tắc `null`.")
    trade_date: date | None = Field(default=None, description="Ngày phiên đầu tiên bị vi phạm.")
    shortfall: str | None = Field(
        default=None,
        description=(
            "Số còn thiếu, luôn dương, chuỗi thập phân không có dấu trừ. Đơn vị theo `code` của lỗi, "
            "không theo `field`."
        ),
    )
    symbol: str | None = Field(default=None, description="Mã chứng khoán liên quan, dùng cho `insufficient_quantity`.")


class ErrorBody(BaseModel):
    model_config = ConfigDict(json_schema_extra=_body_shape)

    code: str = Field(description="Mã ổn định, giao diện rẽ nhánh theo mã này.")
    message: str = Field(description="Câu hiển thị cho người dùng.")
    details: list[ErrorDetail]
    retry_after_seconds: int | None = Field(default=None, description="Chỉ có ở `too_many_attempts`.")
    request_id: str


class Error(BaseModel):
    error: ErrorBody


def error_response(description: str) -> dict[str, Any]:
    """Một mã lỗi của route: mô tả và schema Error (đường dẫn $ref tới components/schemas/Error)."""
    return {"model": Error, "description": description}
