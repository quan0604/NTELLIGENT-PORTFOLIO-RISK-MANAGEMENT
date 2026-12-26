"""Chuyển phát OTP qua SMS (eSMS HTTPS hoặc bộ gửi giả khi cấu hình rõ ràng)."""

from __future__ import annotations

import logging
from typing import Literal
from urllib.parse import quote, urlsplit
from uuid import UUID

import httpx

from app.core.config import Settings
from app.services.phone_numbers import mask_phone

logger = logging.getLogger(__name__)

SmsSendStatus = Literal["accepted", "rejected", "unknown"]

_ESMS_SEND_PATH = "/MainService.svc/json/SendMultipleMessage_V4_post_json/"


def _is_valid_https_url(raw_url: str) -> bool:
    try:
        parts = urlsplit(raw_url.strip())
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname) and parts.username is None and parts.password is None


def is_sms_configured(settings: Settings) -> bool:
    """Kiểm tra cổng SMS đã sẵn sàng theo cấu hình hay chưa."""
    if not settings.phone_auth_enabled:
        return False
    if settings.sms_provider == "fake":
        return bool(settings.sms_allow_fake)
    if settings.sms_provider == "esms":
        return bool(
            settings.esms_api_key.get_secret_value().strip()
            and settings.esms_secret_key.get_secret_value().strip()
            and settings.esms_brandname.strip()
            and "{code}" in settings.esms_registration_template
            and "{code}" in settings.esms_reset_template
            and _is_valid_https_url(settings.esms_base_url)
        )
    if settings.sms_provider == "textbee":
        return bool(
            settings.textbee_api_key.get_secret_value().strip()
            and settings.textbee_device_id.strip()
            and "{code}" in settings.esms_registration_template
            and "{code}" in settings.esms_reset_template
            and _is_valid_https_url(settings.textbee_base_url)
        )
    return False


def _render_content(*, purpose: str, code: str, settings: Settings) -> str:
    if purpose == "registration":
        return settings.esms_registration_template.format(code=code)
    if purpose == "password_reset":
        return settings.esms_reset_template.format(code=code)
    raise ValueError(f"Unsupported SMS purpose: {purpose}")


def send_otp(
    *,
    phone_e164: str,
    purpose: str,
    code: str,
    request_id: UUID,
    settings: Settings,
    transport: httpx.BaseTransport | None = None,
) -> SmsSendStatus:
    """Gửi OTP qua nhà cung cấp đã cấu hình.

    Trả về:
    - `accepted`: nhà cung cấp đã tiếp nhận yêu cầu (chưa chắc thiết bị đã nhận).
    - `rejected`: từ chối dứt khoát hoặc cấu hình không hợp lệ; caller nên vô hiệu challenge.
    - `unknown`: timeout / lỗi mạng / HTTP 5xx; giữ challenge tới hết hạn và không tự gửi lại.

    Không bao giờ ghi OTP thô, số điện thoại đầy đủ hay khóa API vào log.
    """
    masked = mask_phone(phone_e164)
    if not settings.phone_auth_enabled:
        logger.warning("SMS send skipped: phone auth disabled (purpose=%s, phone=%s, req=%s).", purpose, masked, request_id)
        return "rejected"

    if settings.sms_provider == "fake":
        if not settings.sms_allow_fake:
            logger.warning("SMS fake provider rejected because IPRM_SMS_ALLOW_FAKE is false (req=%s).", request_id)
            return "rejected"
        logger.info("SMS fake provider accepted OTP (purpose=%s, phone=%s, req=%s).", purpose, masked, request_id)
        return "accepted"

    if settings.sms_provider == "textbee":
        base_url = settings.textbee_base_url.strip().rstrip("/")
        api_key = settings.textbee_api_key.get_secret_value().strip()
        device_id = settings.textbee_device_id.strip()
        if (
            not api_key
            or not device_id
            or "{code}" not in settings.esms_registration_template
            or "{code}" not in settings.esms_reset_template
            or not _is_valid_https_url(base_url)
        ):
            logger.warning("SMS TextBee configuration invalid or non-HTTPS (req=%s).", request_id)
            return "rejected"

        url = f"{base_url}/api/v1/gateway/devices/{quote(device_id, safe='')}/send-sms"
        payload = {
            "recipients": [phone_e164],
            "message": _render_content(purpose=purpose, code=code, settings=settings),
        }
        try:
            with httpx.Client(
                timeout=settings.textbee_timeout_seconds,
                follow_redirects=False,
                transport=transport,
            ) as client:
                resp = client.post(url, headers={"x-api-key": api_key}, json=payload)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            logger.warning(
                "SMS TextBee transport error (type=%s, purpose=%s, phone=%s, req=%s).",
                type(exc).__name__,
                purpose,
                masked,
                request_id,
            )
            return "unknown"

        if 200 <= resp.status_code < 300:
            logger.info("SMS TextBee accepted OTP (purpose=%s, phone=%s, req=%s).", purpose, masked, request_id)
            return "accepted"
        if 400 <= resp.status_code < 500:
            logger.warning(
                "SMS TextBee client rejection (status=%s, purpose=%s, phone=%s, req=%s).",
                resp.status_code,
                purpose,
                masked,
                request_id,
            )
            return "rejected"
        logger.warning(
            "SMS TextBee server/redirect error (status=%s, purpose=%s, phone=%s, req=%s).",
            resp.status_code,
            purpose,
            masked,
            request_id,
        )
        return "unknown"

    if settings.sms_provider != "esms":
        logger.warning("SMS provider unavailable (provider=%s, req=%s).", settings.sms_provider, request_id)
        return "rejected"

    base_url = settings.esms_base_url.strip().rstrip("/")
    api_key = settings.esms_api_key.get_secret_value().strip()
    secret_key = settings.esms_secret_key.get_secret_value().strip()
    brandname = settings.esms_brandname.strip()

    if not api_key or not secret_key or not brandname or not _is_valid_https_url(base_url):
        logger.warning("SMS eSMS configuration invalid or non-HTTPS (req=%s).", request_id)
        return "rejected"

    payload = {
        "ApiKey": api_key,
        "SecretKey": secret_key,
        "Phone": phone_e164.lstrip("+"),
        "Content": _render_content(purpose=purpose, code=code, settings=settings),
        "SmsType": settings.esms_sms_type,
        "Brandname": brandname,
        "RequestId": str(request_id),
    }

    url = f"{base_url}{_ESMS_SEND_PATH}"
    try:
        with httpx.Client(timeout=settings.esms_timeout_seconds, transport=transport) as client:
            resp = client.post(url, json=payload)
    except (httpx.TimeoutException, httpx.TransportError) as exc:
        logger.warning(
            "SMS eSMS transport error (type=%s, purpose=%s, phone=%s, req=%s).",
            type(exc).__name__,
            purpose,
            masked,
            request_id,
        )
        return "unknown"

    if resp.status_code >= 500:
        logger.warning(
            "SMS eSMS server error (status=%s, purpose=%s, phone=%s, req=%s).",
            resp.status_code,
            purpose,
            masked,
            request_id,
        )
        return "unknown"

    if resp.status_code >= 400:
        logger.warning(
            "SMS eSMS client rejection (status=%s, purpose=%s, phone=%s, req=%s).",
            resp.status_code,
            purpose,
            masked,
            request_id,
        )
        return "rejected"

    try:
        data = resp.json()
    except ValueError:
        logger.warning("SMS eSMS invalid JSON response (purpose=%s, phone=%s, req=%s).", purpose, masked, request_id)
        return "unknown"

    code_result = str(data.get("CodeResult", "")) if isinstance(data, dict) else ""
    if code_result == "100":
        logger.info("SMS eSMS accepted OTP (purpose=%s, phone=%s, req=%s).", purpose, masked, request_id)
        return "accepted"

    logger.warning(
        "SMS eSMS rejected OTP (code_result=%s, purpose=%s, phone=%s, req=%s).",
        code_result or "missing",
        purpose,
        masked,
        request_id,
    )
    return "rejected"
