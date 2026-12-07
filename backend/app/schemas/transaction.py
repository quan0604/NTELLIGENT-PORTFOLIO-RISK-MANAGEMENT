"""Schema tài sản, giao dịch, nắm giữ. Khớp Asset, TransactionCreate, Transaction, TransactionList, Holdings.

Schema chỉ kiểm định dạng và giới hạn chữ số từng trường (mã lỗi của hợp đồng). Quy tắc theo loại giao dịch,
ngày, giới hạn giá trị lệnh và số dư nằm ở app.services.transactions.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticCustomError

from app.schemas.common import Rfc3339, check_text_characters

AssetType = Literal["stock", "etf", "gold_etf"]
TransactionType = Literal["deposit", "withdrawal", "buy", "sell", "fee", "dividend"]
# Đầu ra bám enum TransactionType của openapi (gồm loại v2). Đầu vào v1 vẫn dùng TransactionType ở trên.
TransactionOutType = Literal[
    "deposit", "withdrawal", "buy", "sell", "fee", "dividend", "stock_dividend", "fx_exchange"
]

_PLAIN_DECIMAL = re.compile(r"[0-9]+(\.[0-9]+)?", re.ASCII)
# Ngày YYYY-MM-DD bằng chữ số ASCII. Kiểm trước khi parse, vì date.fromisoformat cũng nhận 20261014 và 2026-W42-3.
ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)

# (chữ số thập phân tối đa, có cho phép 0 không). Phần nguyên tối đa 12 chữ số cho cả bốn.
DECIMAL_LIMITS: dict[str, tuple[int, bool]] = {
    "quantity": (6, False),
    "price": (4, False),
    "amount": (2, False),
    "fee": (2, True),
}
MAX_INTEGER_DIGITS = 12


def check_decimal_text(field: str, value: Any) -> Any:
    """Kiểm định dạng và giới hạn chữ số của một chuỗi số. Lỗi trả mã của hợp đồng (không in giá trị)."""
    if value is None or not isinstance(value, str):
        return value
    max_places, allow_zero = DECIMAL_LIMITS[field]
    if not _PLAIN_DECIMAL.fullmatch(value):
        raise PydanticCustomError("invalid_format", "Giá trị số không đúng định dạng.")
    integer_part, _, fraction = value.partition(".")
    if len(fraction) > max_places:
        raise PydanticCustomError("too_many_decimals", f"Tối đa {max_places} chữ số sau dấu thập phân.")
    if len(integer_part) > MAX_INTEGER_DIGITS:
        raise PydanticCustomError("out_of_range", "Phần nguyên tối đa 12 chữ số.")
    if not allow_zero and Decimal(value) == 0:
        raise PydanticCustomError("out_of_range", "Giá trị phải lớn hơn 0.")
    return value


def check_iso_day(value: Any) -> Any:
    """Chỉ nhận chuỗi YYYY-MM-DD bằng chữ số ASCII. Sai dạng thì mã invalid_format của hợp đồng."""
    if not isinstance(value, str) or not ISO_DAY.fullmatch(value):
        raise PydanticCustomError("invalid_format", "Ngày phải theo dạng YYYY-MM-DD.")
    return value


def _text_no_controls(value: Any) -> Any:
    return check_text_characters(value)


def _symbol(value: Any) -> Any:
    return _text_no_controls(value)


def _note(value: Any) -> Any:
    value = _text_no_controls(value)
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _quantity(value: Any) -> Any:
    return check_decimal_text("quantity", value)


def _price(value: Any) -> Any:
    return check_decimal_text("price", value)


def _amount(value: Any) -> Any:
    return check_decimal_text("amount", value)


def _fee(value: Any) -> Any:
    return check_decimal_text("fee", value)


class AssetOut(BaseModel):
    # Khóa tài sản (chuỗi số dương, str(Asset.id)). Là asset_id của giao dịch v2, phân biệt mã trùng ở nhiều sàn.
    id: str = Field(pattern=r"^[1-9][0-9]{0,17}$")
    symbol: str
    name: str
    asset_type: AssetType
    sector: str | None
    currency: Literal["USD", "VND"]
    exchange: str


class AssetListOut(BaseModel):
    items: list[AssetOut]


class TransactionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: TransactionType
    trade_date: Annotated[date, BeforeValidator(check_iso_day)]
    symbol: Annotated[str | None, BeforeValidator(_symbol)] = None
    quantity: Annotated[str | None, BeforeValidator(_quantity)] = None
    price: Annotated[str | None, BeforeValidator(_price)] = None
    amount: Annotated[str | None, BeforeValidator(_amount)] = None
    fee: Annotated[str | None, BeforeValidator(_fee)] = None
    # Giới hạn độ dài nằm trong nhánh str, không áp lên None (cùng cách với PortfolioDescription).
    note: Annotated[Annotated[str, Field(max_length=255)] | None, BeforeValidator(_note)] = None


class TransactionOut(BaseModel):
    id: str
    sequence: int
    trade_date: date
    type: TransactionOutType
    symbol: str | None
    quantity: str | None
    price: str | None
    amount: str | None
    fee: str
    note: str | None
    created_at: Rfc3339


class TransactionListOut(BaseModel):
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=500)
    offset: int = Field(ge=0)
    items: list[TransactionOut]


class PositionOut(BaseModel):
    symbol: str
    quantity: str
    average_cost: str
    cost_basis: str
    realized_pnl: str


class HoldingsOut(BaseModel):
    portfolio_id: str
    currency: Literal["USD"]
    as_of: date
    cash: str
    realized_pnl: str
    positions: list[PositionOut]
