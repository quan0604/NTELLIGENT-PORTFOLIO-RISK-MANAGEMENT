"""Băm mật khẩu, mã phiên và CSRF token. Không phụ thuộc HTTP hay cơ sở dữ liệu."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Tham số mặc định của thư viện argon2-cffi (Argon2id).
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(32))


def burn_password_check(password: str) -> None:
    """Chạy một lần verify để thời gian phản hồi khi email không tồn tại gần với trường hợp có tài khoản."""
    verify_password(_dummy_hash(), password)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """SHA-256 dạng hex, dài 64 ký tự, khớp cột sessions.token_hash."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_reset_token() -> str:
    return secrets.token_urlsafe(32)


def hash_reset_token(token: str) -> str:
    """SHA-256 dạng hex, dài 64 ký tự, khớp cột password_reset_tokens.token_hash."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def login_attempt_key(secret_key: str, email: str) -> bytes:
    """Khóa HMAC-SHA256 (32 byte) cho bộ đếm đăng nhập sai của một email.

    Email được chuẩn hóa (bỏ khoảng trắng hai đầu, chữ thường) trước khi băm, đúng quy tắc của
    ``services.auth.normalize_email``. Không lưu email dạng rõ; đổi SECRET_KEY làm khóa cũ vô hiệu.
    """
    normalized = email.strip().lower()
    return hmac.new(secret_key.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256).digest()


def csrf_token_for(secret_key: str, session_id: str) -> str:
    """CSRF token = HMAC-SHA256(SECRET_KEY, session_id), base64 an toàn cho URL, không lưu DB."""
    digest = hmac.new(secret_key.encode("utf-8"), session_id.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def csrf_matches(secret_key: str, session_id: str, presented: str | None) -> bool:
    if not presented:
        return False
    expected = csrf_token_for(secret_key, session_id)
    return hmac.compare_digest(expected.encode("utf-8"), presented.encode("utf-8"))
