"""Khóa HMAC của bộ đếm đăng nhập sai (T17-IMP-3): không lưu email, cùng email cùng khóa."""

from __future__ import annotations

from app.core.security import login_attempt_key

SECRET = "pytest-only-secret-key-0123456789abcdefghijklmnop"


def test_key_normalizes_case_and_surrounding_whitespace() -> None:
    assert login_attempt_key(SECRET, "  An.Nguyen@Example.COM ") == login_attempt_key(
        SECRET, "an.nguyen@example.com"
    )


def test_key_is_32_bytes_and_differs_between_emails() -> None:
    first = login_attempt_key(SECRET, "an.nguyen@example.com")
    second = login_attempt_key(SECRET, "binh.tran@example.com")
    assert len(first) == 32
    assert first != second


def test_key_differs_after_secret_rotation() -> None:
    first = login_attempt_key(SECRET, "an.nguyen@example.com")
    second = login_attempt_key(SECRET + "-moi", "an.nguyen@example.com")
    assert first != second
