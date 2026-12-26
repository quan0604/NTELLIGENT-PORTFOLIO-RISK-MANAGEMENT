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


def _textbee_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "phone_auth_enabled": True,
        "sms_provider": "textbee",
        "textbee_api_key": "tb-secret-api-key",
        "textbee_device_id": "dev-123",
        "textbee_base_url": "https://api.textbee.dev",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.mark.parametrize("status_code", [200, 201])
def test_send_otp_textbee_accepted_sends_e164_header_and_template(caplog, status_code: int) -> None:
    captured: list[tuple[str, str | None, dict[str, object]]] = []
    req_id = uuid.uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.scheme == "https"
        payload = json.loads(request.content.decode("utf-8"))
        captured.append((str(request.url), request.headers.get("x-api-key"), payload))
        return httpx.Response(status_code, json={"data": {"success": True}})

    settings = _textbee_settings()
    assert sms.is_sms_configured(settings)

    with caplog.at_level(logging.INFO):
        status = sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=settings,
            transport=httpx.MockTransport(handler),
        )

    assert status == "accepted"
    assert len(captured) == 1
    url, api_key_hdr, payload = captured[0]
    assert url == "https://api.textbee.dev/api/v1/gateway/devices/dev-123/send-sms"
    assert api_key_hdr == "tb-secret-api-key"
    assert payload["recipients"] == ["+84912345678"]
    assert "123456" in str(payload["message"])
    assert "123456" not in caplog.text
    assert "+84912345678" not in caplog.text
    assert "tb-secret-api-key" not in caplog.text


def test_send_otp_textbee_rejected_timeout_and_non_https(caplog) -> None:
    req_id = uuid.uuid4()
    settings = _textbee_settings()

    # 401/400 -> rejected
    for code in (401, 400):
        with caplog.at_level(logging.WARNING):
            st = sms.send_otp(
                phone_e164="+84912345678",
                purpose="password_reset",
                code="654321",
                request_id=req_id,
                settings=settings,
                transport=httpx.MockTransport(lambda _r, c=code: httpx.Response(c, json={"error": "bad"})),
            )
        assert st == "rejected"
    assert "654321" not in caplog.text
    assert "+84912345678" not in caplog.text
    assert "tb-secret-api-key" not in caplog.text

    # 502 -> unknown
    assert (
        sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=settings,
            transport=httpx.MockTransport(lambda _r: httpx.Response(502, text="Bad Gateway")),
        )
        == "unknown"
    )

    # ReadTimeout -> unknown (no retry)
    calls = 0

    def timeout_handler(_r: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timeout")

    assert (
        sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=settings,
            transport=httpx.MockTransport(timeout_handler),
        )
        == "unknown"
    )
    assert calls == 1

    # Non-HTTPS URL -> not configured, rejected without network call
    net_called = False

    def fail_if_called(_r: httpx.Request) -> httpx.Response:
        nonlocal net_called
        net_called = True
        return httpx.Response(200)

    http_settings = _textbee_settings(textbee_base_url="http://api.textbee.dev")
    assert not sms.is_sms_configured(http_settings)
    assert (
        sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=http_settings,
            transport=httpx.MockTransport(fail_if_called),
        )
        == "rejected"
    )
    assert not net_called

    # Missing device_id -> not configured, rejected without network call
    no_dev = _textbee_settings(textbee_device_id="   ")
    assert not sms.is_sms_configured(no_dev)
    assert (
        sms.send_otp(
            phone_e164="+84912345678",
            purpose="registration",
            code="123456",
            request_id=req_id,
            settings=no_dev,
            transport=httpx.MockTransport(fail_if_called),
        )
        == "rejected"
    )
    assert not net_called
