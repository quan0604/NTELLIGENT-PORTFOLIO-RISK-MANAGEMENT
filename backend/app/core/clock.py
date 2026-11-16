"""Đồng hồ hệ thống. Test thay bằng đồng hồ giả qua dependency, không dùng sleep."""

from datetime import UTC, datetime


def get_now() -> datetime:
    return datetime.now(UTC)
