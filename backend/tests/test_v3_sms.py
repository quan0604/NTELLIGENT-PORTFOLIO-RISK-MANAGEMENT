from __future__ import annotations

import json
import logging
import uuid

import httpx
import pytest

from app.core.config import Settings
from app.services import sms


def _esms_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "phone_auth_enabled": True,
        "sms_provider": "esms",
        "esms_api_key": "test-api-key",
        "esms_secret_key": "test-secret-key",
        "esms_brandname": "IPRM",
        "esms_base_url": "https://rest.esms.vn",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_send_otp_esms_uses_https_templates_and_request_id(caplog) -> None:
    captured: list[tuple[str, dict[str, object]]] = []
    req_id = uuid.uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.scheme == "https"
        payload = json.loads(request.content.decode("utf-8"))
        captured.append((str(request.url), payload))
        return httpx.Response(200, json={"CodeResult": "100", "SMSID": "sms-123"})

    transport = httpx.MockTransport(handler)
    settings = _esms_settings()

    with caplog.at_level(logging.INFO):
        st_reg = sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="012345",
            request_id=req_id,
            settings=settings,
            transport=transport,
        )
        st_rst = sms.send_otp(
            phone_e164="+84912345678",
            purpose="password_reset",
            code="654321",
            request_id=req_id,
            settings=settings,
            transport=transport,
        )

    assert st_reg == "accepted"
    assert st_rst == "accepted"
    assert len(captured) == 2
    assert captured[0][1]["RequestId"] == str(req_id)
    assert captured[1][1]["RequestId"] == str(req_id)
    assert captured[0][1]["Content"] != captured[1][1]["Content"]
    assert "012345" in str(captured[0][1]["Content"])
    assert "654321" in str(captured[1][1]["Content"])
    assert "012345" not in caplog.text
    assert "654321" not in caplog.text
    assert "+84912345678" not in caplog.text


def test_send_otp_esms_rejected_timeout_and_http_denied(caplog) -> None:
    req_id = uuid.uuid4()

    # Provider explicitly rejects OTP
    rejected_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"CodeResult": "101", "ErrorMessage": "Invalid phone 84912345678 code 012345"})
    )
    with caplog.at_level(logging.WARNING):
        st = sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="012345",
            request_id=req_id,
            settings=_esms_settings(),
            transport=rejected_transport,
        )
    assert st == "rejected"
    assert "012345" not in caplog.text
    assert "84912345678" not in caplog.text

    # Timeout -> unknown (never auto-retry)
    calls = 0

    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timed out")

    st_timeout = sms.send_otp(
        phone_e164="+84912345678",
        purpose="registration",
        code="012345",
        request_id=req_id,
        settings=_esms_settings(),
        transport=httpx.MockTransport(timeout_handler),
    )
    assert st_timeout == "unknown"
    assert calls == 1

    # Non-HTTPS base URL must fail closed
    st_http = sms.send_otp(
        phone_e164="+84912345678",
        purpose="registration",
        code="012345",
        request_id=req_id,
        settings=_esms_settings(esms_base_url="http://rest.esms.vn"),
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={"CodeResult": "100"})),
    )
    assert st_http == "rejected"


def test_fake_provider_only_allowed_when_explicitly_enabled() -> None:
    req_id = uuid.uuid4()
    denied = Settings(
        _env_file=None,
        phone_auth_enabled=True,
        sms_provider="fake",
        sms_allow_fake=False,
    )
    assert not sms.is_sms_configured(denied)
    assert (
        sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=denied,
        )
        == "rejected"
    )

    allowed = Settings(
        _env_file=None,
        phone_auth_enabled=True,
        sms_provider="fake",
        sms_allow_fake=True,
    )
    assert sms.is_sms_configured(allowed)
    assert (
        sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=allowed,
        )
        == "accepted"
    )
