"""Schema của nhóm giao dịch giấy (V2B3 · E8). Khớp openapi.yaml; tiền là chuỗi thập phân."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class PaperGroupCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    start_cash: str
    currency: str
    start_date: str
    end_date: str


class PaperGroupJoinIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    join_code: str


class PaperGroupOut(BaseModel):
    id: str
    name: str
    join_code: str
    portfolio_id: str
    start_cash: str
    currency: str
    start_date: date
    end_date: date
