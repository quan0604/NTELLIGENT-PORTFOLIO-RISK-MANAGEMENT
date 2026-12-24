"""Schema đăng ký, đăng nhập và phiên, khớp components/schemas của openapi.yaml."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.common import Rfc3339, check_text_characters

_EMAIL_MAX = 254


def _normalize_email(value: str) -> str:
    normalized = value.strip().lower()
    if len(normalized) > _EMAIL_MAX:
        raise PydanticCustomError("too_long", "Email tối đa 254 ký tự.")
    return normalized


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)

    @field_validator("email", "password", "display_name", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("password", mode="after")
    @classmethod
    def _not_same_as_email(cls, value: str, info: ValidationInfo) -> str:
        email = info.data.get("email")
        if isinstance(email, str) and value.lower() == email:
            raise PydanticCustomError("same_as_email", "Mật khẩu không được trùng email.")
        return value

    @field_validator("display_name", mode="after")
    @classmethod
    def _display_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("invalid_format", "Tên hiển thị không được để trống.")
        return stripped


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str

    @field_validator("email", "password", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: Literal["user", "admin"]


class RegisterResponse(BaseModel):
    user: UserOut
    verification_required: bool = False


class AuthSessionOut(BaseModel):
    user: UserOut
    csrf_token: str
    session_expires_at: Rfc3339


class AuthMeOut(AuthSessionOut):
    session_created_at: Rfc3339
    google_linked: bool
    email_verified: bool = False
    has_password: bool = True


class SessionOut(BaseModel):
    id: str
    created_at: Rfc3339
    last_seen_at: Rfc3339
    expires_at: Rfc3339
    device: str
    is_current: bool


class SessionListOut(BaseModel):
    items: list[SessionOut]


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class PasswordResetConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("token", "password", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)


class PasswordResetMessage(BaseModel):
    message: str


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=256)

    @field_validator("token", mode="before")
    @classmethod
    def _clean_token(cls, value: Any) -> Any:
        cleaned = check_text_characters(value)
        return cleaned.strip() if isinstance(cleaned, str) else cleaned


class VerifyEmailResponse(BaseModel):
    verified: bool


class ResendVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class ResendVerificationResponse(BaseModel):
    message: str


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class ForgotPasswordResponse(BaseModel):
    message: str


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("token", mode="before")
    @classmethod
    def _clean_token(cls, value: Any) -> Any:
        cleaned = check_text_characters(value)
        return cleaned.strip() if isinstance(cleaned, str) else cleaned

    @field_validator("new_password", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)


class ResetPasswordResponse(BaseModel):
    reset: bool


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("current_password", "new_password", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)


class ChangePasswordResponse(BaseModel):
    changed: bool
    revoked_other_sessions: int
