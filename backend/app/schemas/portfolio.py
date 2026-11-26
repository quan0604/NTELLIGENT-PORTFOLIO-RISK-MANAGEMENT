"""Schema danh mục, khớp PortfolioCreate, PortfolioUpdate, Portfolio và PortfolioList trong openapi.yaml."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.common import Rfc3339, check_text_characters


def _strip(value: Any) -> Any:
    # Kiểm tra ký tự trước khi cắt khoảng trắng, vì str.strip() cũng cắt U+001C..U+001F (QA-201).
    value = check_text_characters(value)
    return value.strip() if isinstance(value, str) else value


def _strip_or_none(value: Any) -> Any:
    value = check_text_characters(value, allow_layout=True)
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


PortfolioName = Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=100)]
# Giới hạn độ dài nằm trong nhánh str, không áp lên cả Optional, để None không bị len(None) (QA-101).
PortfolioDescription = Annotated[
    Annotated[str, Field(max_length=500)] | None,
    BeforeValidator(_strip_or_none),
]


class PortfolioCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: PortfolioName
    description: PortfolioDescription = None
    # Bỏ trống thì USD (danh mục v1). VND là tiền cơ sở đa tiền tệ (B1 V2). Mặc định của đặc tả VND đang chờ DO.
    base_currency: Literal["USD", "VND"] | None = None
    # Hợp đồng: real/paper, mặc định real. `paper` chỉ là nhãn lưu; luồng nhóm giấy thuộc chặng riêng.
    kind: Literal["real", "paper"] = "real"


class PortfolioUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: PortfolioName | None = None
    description: PortfolioDescription = None

    @field_validator("name", mode="before")
    @classmethod
    def _name_not_null(cls, value: Any) -> Any:
        if value is None:
            raise PydanticCustomError("required", "Tên danh mục là bắt buộc.")
        return value

    @model_validator(mode="after")
    def _at_least_one_field(self) -> PortfolioUpdate:
        if not self.model_fields_set:
            raise PydanticCustomError("required", "Cần ít nhất một trường để sửa.")
        return self


class PortfolioOut(BaseModel):
    id: str
    name: str
    description: str | None
    base_currency: Literal["USD", "VND"]
    transaction_count: int = Field(ge=0)
    created_at: Rfc3339
    updated_at: Rfc3339
    kind: Literal["real", "paper"] = "real"


class PortfolioListOut(BaseModel):
    items: list[PortfolioOut]
