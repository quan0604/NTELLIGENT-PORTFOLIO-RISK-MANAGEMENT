"""V2B3 · E5: gửi email thông báo. Không có SMTP thật: máy chủ giả ghi lại thư và ném lỗi theo kịch bản.

Kiểm: phân tích URL, thử lại lỗi tạm, dừng ngay với lỗi vĩnh viễn, thông báo lỗi không lộ nội dung thư.
"""

from __future__ import annotations

import smtplib
from typing import Any

import pytest

from app.core.config import ConfigurationError
from app.services.mailer import MAX_ATTEMPTS, MailError, parse_smtp_url, send_mail

SMTP_URL = "smtp://mailhog:1025"


class FakeSMTP:
    """Mỗi lần mở kết nối lấy một kịch bản: None là gửi được, còn lại là ngoại lệ cần ném."""

    script: list[BaseException | None] = []
    sent: list[Any] = []
    opened: list[tuple[str, int]] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        FakeSMTP.opened.append((host, port))
        self._outcome = FakeSMTP.script.pop(0) if FakeSMTP.script else None

    def __enter__(self) -> "FakeSMTP":
        if isinstance(self._outcome, BaseException):
            raise self._outcome
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def send_message(self, message: Any) -> None:
        FakeSMTP.sent.append(message)


@pytest.fixture(autouse=True)
def _reset_fake() -> None:
    FakeSMTP.script = []
    FakeSMTP.sent = []
    FakeSMTP.opened = []


def _send(sleeps: list[float]) -> int:
    return send_mail(
        smtp_url=SMTP_URL,
        sender="iprm-demo@localhost",
        recipient="nguoi-nhan@example.test",
        subject="Cảnh báo tỷ trọng",
        body="AAPL vượt 30%.",
        smtp_factory=FakeSMTP,
        sleep=sleeps.append,
    )


def test_parse_smtp_url_accepts_host_and_port_only() -> None:
    target = parse_smtp_url(SMTP_URL)
    assert (target.host, target.port) == ("mailhog", 1025)
    assert parse_smtp_url("smtp://mailhog").port == 25


@pytest.mark.parametrize(
    "url",
    ["", "http://mailhog:1025", "smtp://", "smtp://user:secret@mailhog:1025", "smtp://mailhog:abc"],
)
def test_parse_smtp_url_rejects_unsafe_or_malformed_values(url: str) -> None:
    with pytest.raises(ConfigurationError) as excinfo:
        parse_smtp_url(url)
    assert "secret" not in str(excinfo.value)


def test_successful_send_uses_one_attempt_and_no_sleep() -> None:
    sleeps: list[float] = []
    assert _send(sleeps) == 1
    assert FakeSMTP.opened == [("mailhog", 1025)]
    assert sleeps == []
    message = FakeSMTP.sent[0]
    assert message["To"] == "nguoi-nhan@example.test"
    assert message["Subject"] == "Cảnh báo tỷ trọng"


def test_transient_failures_are_retried_with_backoff() -> None:
    sleeps: list[float] = []
    FakeSMTP.script = [ConnectionRefusedError(), smtplib.SMTPServerDisconnected("bye"), None]
    assert _send(sleeps) == 3
    assert sleeps == [1.0, 2.0]
    assert len(FakeSMTP.sent) == 1


def test_all_attempts_failing_raises_stable_code_without_message_content() -> None:
    sleeps: list[float] = []
    FakeSMTP.script = [TimeoutError("timed out")] * MAX_ATTEMPTS
    with pytest.raises(MailError) as excinfo:
        _send(sleeps)
    assert excinfo.value.code == "smtp_unavailable"
    assert excinfo.value.attempts == MAX_ATTEMPTS
    assert str(excinfo.value) == "smtp_unavailable"
    assert "AAPL" not in str(excinfo.value)
    assert sleeps == [1.0, 2.0]
    assert FakeSMTP.sent == []


def test_permanent_recipient_refusal_is_not_retried() -> None:
    sleeps: list[float] = []
    FakeSMTP.script = [smtplib.SMTPRecipientsRefused({"nguoi-nhan@example.test": (550, b"no such user")})]
    with pytest.raises(MailError) as excinfo:
        _send(sleeps)
    assert excinfo.value.code == "recipient_refused"
    assert excinfo.value.attempts == 1
    assert sleeps == []
    assert len(FakeSMTP.opened) == 1


def test_smtp_5xx_response_is_permanent() -> None:
    sleeps: list[float] = []
    FakeSMTP.script = [smtplib.SMTPDataError(554, b"rejected")]
    with pytest.raises(MailError) as excinfo:
        _send(sleeps)
    assert excinfo.value.code == "recipient_refused"
    assert sleeps == []
