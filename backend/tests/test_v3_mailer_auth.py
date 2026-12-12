"""SMTP xác thực (v3 Task 24): STARTTLS trước khi đăng nhập, 535 là lỗi vĩnh viễn, hành vi cũ không đổi.

Không mở kết nối ra ngoài: máy chủ SMTP được thay bằng kịch bản ghi lại thứ tự lệnh.
"""

from __future__ import annotations

import smtplib
import ssl
from typing import Any

import pytest

from app.core.config import Settings
from app.services.mailer import MAX_ATTEMPTS, MailError, send_mail

SECRET = "mat-khau-thu-nghiem-khong-that"
USER = "dich-vu-thu-nghiem"
SMTP_URL = "smtp://smtp.example.test:587"
RECIPIENT = "nguoi-nhan@example.test"


class ScriptedSMTP:
    """Mỗi lần mở kết nối lấy một kịch bản: {bước: ngoại lệ}. Bước: enter, starttls, login, send."""

    script: list[dict[str, BaseException]] = []
    calls: list[str] = []
    contexts: list[Any] = []
    logins: list[tuple[str, str]] = []
    opened: int = 0
    starttls_supported: bool = True

    def __init__(self, host: str, port: int, timeout: float) -> None:
        ScriptedSMTP.opened += 1
        self._fail = ScriptedSMTP.script.pop(0) if ScriptedSMTP.script else {}

    def _step(self, name: str) -> None:
        ScriptedSMTP.calls.append(name)
        if name in self._fail:
            raise self._fail[name]

    def __enter__(self) -> "ScriptedSMTP":
        self._step("enter")
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def starttls(self, *, context: Any = None) -> None:
        if not ScriptedSMTP.starttls_supported:
            raise smtplib.SMTPNotSupportedError("STARTTLS extension not supported by server.")
        ScriptedSMTP.contexts.append(context)
        self._step("starttls")

    def login(self, user: str, password: str) -> None:
        ScriptedSMTP.logins.append((user, password))
        self._step("login")

    def send_message(self, message: Any) -> None:
        self._step("send")


@pytest.fixture(autouse=True)
def _reset_scripted() -> None:
    ScriptedSMTP.script = []
    ScriptedSMTP.calls = []
    ScriptedSMTP.contexts = []
    ScriptedSMTP.logins = []
    ScriptedSMTP.opened = 0
    ScriptedSMTP.starttls_supported = True


def _send(sleeps: list[float], **options: Any) -> int:
    return send_mail(
        smtp_url=SMTP_URL,
        sender="iprm-demo@localhost",
        recipient=RECIPIENT,
        subject="Cảnh báo giá",
        body="BTCUSDT đã chạm 105.",
        smtp_factory=ScriptedSMTP,
        sleep=sleeps.append,
        **options,
    )


def test_starttls_runs_before_login_and_login_before_send_with_verified_certificates() -> None:
    sleeps: list[float] = []

    assert _send(sleeps, username=USER, password=SECRET, starttls=True) == 1

    assert ScriptedSMTP.calls == ["enter", "starttls", "login", "send"]
    context = ScriptedSMTP.contexts[0]
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True
    assert ScriptedSMTP.logins == [(USER, SECRET)]
    assert sleeps == []


def test_auth_535_is_permanent_is_not_retried_and_does_not_leak_the_password() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"login": smtplib.SMTPAuthenticationError(535, b"5.7.8 rejected " + SECRET.encode())}]

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=True)

    assert excinfo.value.code == "smtp_auth_failed"
    assert excinfo.value.attempts == 1
    assert sleeps == []
    assert ScriptedSMTP.opened == 1
    assert "send" not in ScriptedSMTP.calls
    assert SECRET not in str(excinfo.value)
    assert SECRET not in repr(excinfo.value)
    assert excinfo.value.__cause__ is None
    assert excinfo.value.args == ("smtp_auth_failed",)


def test_plain_send_without_credentials_keeps_the_old_path() -> None:
    sleeps: list[float] = []

    assert _send(sleeps) == 1

    assert ScriptedSMTP.calls == ["enter", "send"]
    assert ScriptedSMTP.contexts == []
    assert ScriptedSMTP.logins == []
    assert sleeps == []


def test_transient_failures_are_still_retried_with_the_old_backoff() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"enter": OSError("mất kết nối")}, {"enter": OSError("timeout")}, {}]

    assert _send(sleeps) == 3
    assert sleeps == [1.0, 2.0]
    assert ScriptedSMTP.calls.count("send") == 1


def test_credentials_without_starttls_are_refused_before_any_connection() -> None:
    sleeps: list[float] = []

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=False)

    assert excinfo.value.code == "smtp_tls_required"
    assert excinfo.value.attempts == 0
    assert ScriptedSMTP.opened == 0
    assert SECRET not in str(excinfo.value)


@pytest.mark.parametrize(("username", "password"), [(USER, None), (None, SECRET), (USER, "")])
def test_half_configured_credentials_are_refused_before_any_connection(username: str | None, password: str | None) -> None:
    with pytest.raises(MailError) as excinfo:
        _send([], username=username, password=password, starttls=True)

    assert excinfo.value.code == "smtp_config_incomplete"
    assert ScriptedSMTP.opened == 0


def test_server_without_starttls_never_receives_credentials() -> None:
    ScriptedSMTP.starttls_supported = False
    sleeps: list[float] = []

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=True)

    assert excinfo.value.code == "smtp_tls_unavailable"
    assert excinfo.value.attempts == 1
    assert ScriptedSMTP.logins == []
    assert "send" not in ScriptedSMTP.calls
    assert sleeps == []


def test_certificate_failure_during_starttls_is_permanent() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"starttls": ssl.SSLCertVerificationError("certificate verify failed")}]

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=True)

    assert excinfo.value.code == "smtp_tls_failed"
    assert ScriptedSMTP.logins == []
    assert sleeps == []
    assert ScriptedSMTP.opened == 1


def test_server_without_auth_extension_is_permanent_and_not_retried() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"login": smtplib.SMTPNotSupportedError("AUTH extension not supported by server.")}]

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=True)

    assert excinfo.value.code == "smtp_auth_unsupported"
    assert sleeps == []
    assert ScriptedSMTP.opened == 1


def test_single_attempt_budget_stops_after_one_transient_failure() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"enter": TimeoutError("timed out")}] * MAX_ATTEMPTS

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, max_attempts=1)

    assert excinfo.value.code == "smtp_unavailable"
    assert excinfo.value.attempts == 1
    assert sleeps == []
    assert ScriptedSMTP.opened == 1


def test_login_454_is_a_temporary_failure_and_the_next_attempt_can_succeed() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"login": smtplib.SMTPAuthenticationError(454, b"4.7.0 temporary authentication failure")}, {}]

    assert _send(sleeps, username=USER, password=SECRET, starttls=True) == 2

    assert sleeps == [1.0]
    assert ScriptedSMTP.opened == 2
    assert ScriptedSMTP.calls.count("send") == 1
    assert ScriptedSMTP.logins == [(USER, SECRET), (USER, SECRET)]


def test_login_454_with_one_attempt_budget_is_unavailable_and_not_auth_failed() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"login": smtplib.SMTPAuthenticationError(454, b"4.7.0 temporary authentication failure")}]

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=True, max_attempts=1)

    assert excinfo.value.code == "smtp_unavailable"
    assert excinfo.value.attempts == 1
    assert "send" not in ScriptedSMTP.calls
    assert sleeps == []
    assert SECRET not in str(excinfo.value)


def test_login_454_on_every_attempt_ends_unavailable_after_the_budget() -> None:
    sleeps: list[float] = []
    ScriptedSMTP.script = [{"login": smtplib.SMTPAuthenticationError(454, b"4.7.0 temporary authentication failure")}] * MAX_ATTEMPTS

    with pytest.raises(MailError) as excinfo:
        _send(sleeps, username=USER, password=SECRET, starttls=True)

    assert excinfo.value.code == "smtp_unavailable"
    assert excinfo.value.attempts == MAX_ATTEMPTS
    assert sleeps == [1.0, 2.0]
    assert ScriptedSMTP.opened == MAX_ATTEMPTS
    assert "send" not in ScriptedSMTP.calls


def test_settings_read_the_new_smtp_variables_and_keep_the_password_secret() -> None:
    settings = Settings(
        _env_file=None,
        IPRM_SMTP_USER=USER,
        IPRM_SMTP_PASSWORD=SECRET,
        IPRM_SMTP_STARTTLS="true",
    )

    assert settings.smtp_user == USER
    assert settings.smtp_password.get_secret_value() == SECRET
    assert SECRET not in repr(settings.smtp_password)
    assert settings.smtp_starttls is True


def test_settings_defaults_keep_smtp_unauthenticated_and_plain() -> None:
    settings = Settings(_env_file=None)

    assert settings.smtp_user == ""
    assert settings.smtp_password.get_secret_value() == ""
    assert settings.smtp_starttls is False
