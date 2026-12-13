"""Schema cho bảng và API script người dùng (v3 Task 44)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticCustomError

from app.schemas.common import check_text_characters

MAX_SCRIPT_BYTES = 32 * 1024
ScriptKind = Literal["indicator", "strategy"]


def _clean_name(value: Any) -> Any:
    value = check_text_characters(value)
    return value.strip() if isinstance(value, str) else value


def _check_code(value: Any) -> Any:
    value = check_text_characters(value, allow_layout=True)
    if isinstance(value, str) and len(value.encode("utf-8")) > MAX_SCRIPT_BYTES:
        raise PydanticCustomError(
            "string_too_long",
            "Mã script vượt quá giới hạn 32.768 byte UTF-8.",
        )
    return value


ScriptName = Annotated[str, BeforeValidator(_clean_name), Field(min_length=1, max_length=80)]
ScriptCode = Annotated[str, BeforeValidator(_check_code)]


class UserScriptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ScriptName
    code: ScriptCode
    kind: ScriptKind


class UserScriptUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ScriptName
    code: ScriptCode
    kind: ScriptKind
    base_updated_at: AwareDatetime


class UserScriptOut(BaseModel):
    id: str
    name: str
    code: str
    kind: ScriptKind
    created_at: datetime
    updated_at: datetime


class UserScriptList(BaseModel):
    items: list[UserScriptOut]
