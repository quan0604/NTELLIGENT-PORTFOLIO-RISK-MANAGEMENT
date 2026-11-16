"""Schema hồ sơ rủi ro, khớp RiskProfileInput và RiskProfile trong openapi.yaml."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.common import Rfc3339, check_text_characters

Goal = Literal["capital_preservation", "income", "balanced_growth", "growth"]
Level = Literal["low", "medium", "high"]
Style = Literal["passive", "mixed", "active"]


class RiskProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal: Goal
    horizon_years: int = Field(ge=1, le=50)
    volatility_tolerance: Level
    # [0-9] thay vì \d: \d trong Python khớp cả chữ số Unicode như ١٠ và １０ (QA-104).
    loss_tolerance_pct: str = Field(pattern=r"^[0-9]+(\.[0-9]+)?$")
    liquidity_need: Level
    investment_style: Style

    @field_validator("loss_tolerance_pct", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("loss_tolerance_pct", mode="after")
    @classmethod
    def _loss_in_range(cls, value: str) -> str:
        try:
            amount = Decimal(value)
        except InvalidOperation:
            raise PydanticCustomError("invalid_format", "Mức tổn thất chấp nhận là một số.") from None
        if not (Decimal("0") <= amount <= Decimal("100")):
            raise PydanticCustomError("out_of_range", "Mức tổn thất chấp nhận từ 0 đến 100.")
        return value


class RiskProfileOut(BaseModel):
    goal: Goal
    horizon_years: int
    volatility_tolerance: Level
    loss_tolerance_pct: str
    liquidity_need: Level
    investment_style: Style
    risk_category: Literal["conservative", "balanced", "aggressive"]
    updated_at: Rfc3339
