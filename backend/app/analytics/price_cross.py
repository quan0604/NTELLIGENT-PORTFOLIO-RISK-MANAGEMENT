"""Phép cắt giá cho cảnh báo giá (v3 Task 23). Hàm thuần, dùng Decimal, không đọc cơ sở dữ liệu hay mạng.

- Cắt lên: giá trước nhỏ hơn mức đích và giá hiện tại đã đạt tới mức đích (prev < target <= price).
- Cắt xuống: giá trước lớn hơn mức đích và giá hiện tại đã xuống tới mức đích (prev > target >= price).
- Giá nhảy qua mức (gap) vẫn tính là cắt. Không có giá trước thì không bao giờ cắt.
"""

from __future__ import annotations

from decimal import Decimal

from app.core.errors import ApiError

CROSS_UP = "cross_up"
CROSS_DOWN = "cross_down"


def direction_for(last: Decimal, target: Decimal) -> str:
    """Hướng của cảnh báo suy từ giá cuối hiện tại. Giá đích bằng giá hiện tại thì không có hướng: 422."""
    if target > last:
        return CROSS_UP
    if target < last:
        return CROSS_DOWN
    raise ApiError(422, "target_equals_price", "Giá đích phải khác giá hiện tại.")


def crossed(prev: Decimal | None, price: Decimal, target: Decimal, direction: str) -> bool:
    if prev is None:
        return False
    if direction == CROSS_UP:
        return prev < target <= price
    if direction == CROSS_DOWN:
        return prev > target >= price
    raise ValueError(f"Hướng cảnh báo không hợp lệ: {direction}")
