"""Thử trước khi mua (v3): thân yêu cầu và kết quả so sánh trước/sau.

Mọi số tiền, giá và tỷ trọng là chuỗi thập phân hoặc null. Kết quả mô tả tác động của lệnh giả định,
không khuyến nghị mua hay bán.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.schemas.transaction import _price, _quantity


class WhatIfRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(pattern=r"^[1-9][0-9]{0,17}$")
    side: Literal["buy", "sell"]
    quantity: Annotated[str, BeforeValidator(_quantity)]
    price: Annotated[str | None, BeforeValidator(_price)] = None


class WhatIfSnapshot(BaseModel):
    nav: str | None
    cash: str | None
    asset_weight: str | None
    sector_weight: str | None
    volatility: str | None


class WhatIfResult(BaseModel):
    as_of: dt.date
    trade_date: dt.date
    currency: Literal["USD", "VND"]
    symbol: str
    price_currency: Literal["USD", "VND"]
    price_used: str
    estimated_fee: str
    estimated_tax: str
    before: WhatIfSnapshot
    after: WhatIfSnapshot
