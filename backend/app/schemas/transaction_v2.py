"""Schema giao dịch v2 (LĐ-V2-01, LĐ-V2-02): TransactionCreateV2 và TransactionV2.

Schema chỉ kiểm định dạng. Quy tắc theo loại (trường bắt buộc, trường cấm, số chữ số theo đồng tiền) nằm trong
app.services.portfolio_v2. Client v1 gửi thân không có trường v2 vẫn đi qua TransactionCreate.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.schemas.common import Rfc3339
from app.schemas.transaction import _amount, _fee, _price, _quantity, check_iso_day

TransactionTypeV2 = Literal[
    "deposit", "withdrawal", "buy", "sell", "fee", "dividend", "stock_dividend", "fx_exchange"
]
Currency = Literal["USD", "VND"]

# Các trường chỉ có trong v2. Thân có bất kỳ trường nào trong tập này (hoặc loại chỉ có v2) được định tuyến sang v2.
V2_ONLY_FIELDS = frozenset({"asset_id", "currency", "tax", "fx_from", "fx_to", "fx_rate"})
V2_ONLY_TYPES = frozenset({"stock_dividend", "fx_exchange"})


class TransactionCreateV2(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: TransactionTypeV2
    trade_date: Annotated[date, BeforeValidator(check_iso_day)]
    # Hợp đồng: chuỗi (LĐ-V2-01). Chữ số thập phân không bắt đầu bằng 0; service đổi sang khóa nguyên trong DB.
    asset_id: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,17}$")
    currency: Currency | None = None
    quantity: Annotated[str | None, BeforeValidator(_quantity)] = None
    price: Annotated[str | None, BeforeValidator(_price)] = None
    amount: Annotated[str | None, BeforeValidator(_amount)] = None
    fee: Annotated[str | None, BeforeValidator(_fee)] = None
    tax: Annotated[str | None, BeforeValidator(_fee)] = None
    fx_from: Currency | None = None
    fx_to: Currency | None = None
    fx_rate: Annotated[str | None, Field(pattern=r"^[0-9]+(\.[0-9]{1,8})?$")] = None
    note: Annotated[str | None, Field(max_length=255)] = None


class TransactionV2(BaseModel):
    id: str
    sequence: int
    trade_date: date
    type: TransactionTypeV2
    asset_id: str | None
    symbol: str | None
    exchange_mic: str | None
    currency: Currency
    quantity: str | None
    price: str | None
    amount: str | None
    fee: str
    tax: str
    fx_rate: str | None
    # Tên trường theo hợp đồng Transaction (openapi: fx_to, fx_to_amount). Lưu trong DB vẫn là fx_to_currency.
    fx_to: Currency | None
    fx_to_amount: str | None
    note: str | None
    created_at: Rfc3339


__all__ = ["TransactionCreateV2", "TransactionV2", "V2_ONLY_FIELDS", "V2_ONLY_TYPES"]
