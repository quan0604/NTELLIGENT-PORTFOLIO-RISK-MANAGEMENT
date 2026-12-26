"""Pydantic schemas cho xác thực bằng số điện thoại Việt Nam."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.auth import _normalize_email
from app.schemas.common import check_text_characters
from app.services.phone_numbers import INVALID_PHONE_MESSAGE, InvalidPhoneNumberError, normalize_vn_mobile


def _validate_vn_phone(value: Any) -> str:
    cleaned = check_text_characters(value)
    if not isinstance(cleaned, str):
        raise PydanticCustomError("invalid_format", INVALID_PHONE_MESSAGE)
    try:
        return normalize_vn_mobile(cleaned)
    except InvalidPhoneNumberError as exc:
        raise PydanticCustomError("invalid_format", str(exc)) from None


def _validate_otp_code(value: Any) -> str:
    cleaned = check_text_characters(value)
    if not isinstance(cleaned, str):
        raise PydanticCustomError("invalid_format", "Mã xác minh phải là chuỗi 6 chữ số.")
    stripped = cleaned.strip()
    if len(stripped) != 6 or not stripped.isdigit():
        raise PydanticCustomError("invalid_format", "Mã xác minh phải gồm đúng 6 chữ số.")
    return stripped


class PhoneRegistrationRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    phone: str

    @field_validator("email", mode="before")
    @classmethod
    def _clean_email(cls, value: Any) -> Any:
        return check_text_characters(value)

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("phone", mode="before")
    @classmethod
    def _phone(cls, value: Any) -> str:
        return _validate_vn_phone(value)


class PhoneChallengeAcceptedOut(BaseModel):
    challenge_id: str
    message: str


class PhoneRegistrationConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    phone: str
    challenge_id: uuid.UUID
    sms_code: str
    email_code: str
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

    @field_validator("phone", mode="before")
    @classmethod
    def _phone(cls, value: Any) -> str:
        return _validate_vn_phone(value)

    @field_validator("sms_code", "email_code", mode="before")
    @classmethod
    def _otp(cls, value: Any) -> str:
        return _validate_otp_code(value)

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


class PhonePasswordResetRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str

    @field_validator("phone", mode="before")
    @classmethod
    def _phone(cls, value: Any) -> str:
        return _validate_vn_phone(value)


class PhonePasswordResetConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str
    challenge_id: uuid.UUID
    sms_code: str
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("phone", mode="before")
    @classmethod
    def _phone(cls, value: Any) -> str:
        return _validate_vn_phone(value)

    @field_validator("sms_code", mode="before")
    @classmethod
    def _otp(cls, value: Any) -> str:
        return _validate_otp_code(value)

    @field_validator("new_password", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)


class PhonePasswordResetConfirmOut(BaseModel):
    reset: bool


class PhoneLoginRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str
    password: str

    @field_validator("phone", mode="before")
    @classmethod
    def _phone(cls, value: Any) -> str:
        return _validate_vn_phone(value)

    @field_validator("password", mode="before")
    @classmethod
    def _no_invalid_characters(cls, value: Any) -> Any:
        return check_text_characters(value)
