"""Gửi email thông báo qua SMTP (V2B3 · E5, v3 Task 24).

- Demo dùng Mailpit (`deploy/compose.mail.yaml`) qua `IPRM_SMTP_URL=smtp://mailpit:1025`, không xác thực.
- SMTP có xác thực: truyền `username`, `password` và `starttls=True`. STARTTLS (xác minh chứng chỉ bằng SSL context
  mặc định) chạy trước khi đăng nhập. Thông tin xác thực không bao giờ đi qua kết nối chưa mã hóa.
- Lỗi tạm (mất kết nối, timeout, SMTP 4xx, kể cả 454 khi đăng nhập) được thử lại tối đa `max_attempts` lần, có chờ giữa các lần.
- Lỗi vĩnh viễn dừng ngay, không thử lại: người nhận bị từ chối (5xx), 535 xác thực sai, TLS không đạt hoặc máy chủ
  không hỗ trợ STARTTLS/AUTH.
- Lỗi cuối cùng ném `MailError` với mã ổn định. Nội dung thư, địa chỉ và mật khẩu không đưa vào thông báo lỗi.
- URL có tên người dùng hoặc mật khẩu vẫn bị từ chối: thông tin xác thực chỉ đi qua tham số.

Hàm nhận `smtp_factory` và `sleep` để kiểm thử mà không gửi thật.
"""

from __future__ import annotations

import smtplib
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlsplit

from app.core.config import ConfigurationError

MAX_ATTEMPTS = 3
BACKOFF_SECONDS = (1.0, 2.0)
TIMEOUT_SECONDS = 10.0
DEFAULT_PORT = 25


class MailError(Exception):
    """Không gửi được thư. `code` là một mã ổn định, xem các nhánh trong send_mail."""

    def __init__(self, code: str, attempts: int) -> None:
        super().__init__(code)
        self.code = code
        self.attempts = attempts


@dataclass(frozen=True)
class SmtpTarget:
    host: str
    port: int


def parse_smtp_url(url: str) -> SmtpTarget:
    parts = urlsplit(url)
    if parts.scheme != "smtp" or not parts.hostname:
        raise ConfigurationError("IPRM_SMTP_URL phải có dạng smtp://máy-chủ:cổng.")
    if parts.username is not None or parts.password is not None:
        raise ConfigurationError("IPRM_SMTP_URL không chứa tên người dùng hoặc mật khẩu: dùng IPRM_SMTP_USER và IPRM_SMTP_PASSWORD.")
    try:
        port = parts.port or DEFAULT_PORT
    except ValueError:
        raise ConfigurationError("Cổng trong IPRM_SMTP_URL không hợp lệ.") from None
    return SmtpTarget(host=parts.hostname, port=port)


def _is_permanent(exc: smtplib.SMTPException) -> bool:
    code = getattr(exc, "smtp_code", None)
    if isinstance(exc, smtplib.SMTPRecipientsRefused | smtplib.SMTPSenderRefused):
        return True
    return isinstance(code, int) and 500 <= code <= 599


def _is_temporary_auth(exc: smtplib.SMTPAuthenticationError) -> bool:
    """Đăng nhập bị 4xx (ví dụ 454 xác thực tạm thời) là lỗi tạm. 5xx như 535 là vĩnh viễn; thiếu mã thì coi là vĩnh viễn."""
    code = getattr(exc, "smtp_code", None)
    return isinstance(code, int) and 400 <= code <= 499


def _check_credentials(username: str | None, password: str | None, starttls: bool) -> None:
    """Kiểm trước khi mở kết nối: không gửi thông tin xác thực khi thiếu một nửa hoặc khi chưa có STARTTLS."""
    if username is None and password is None:
        return
    if not username or not password:
        raise MailError("smtp_config_incomplete", 0)
    if not starttls:
        raise MailError("smtp_tls_required", 0)


def send_mail(
    *,
    smtp_url: str,
    sender: str,
    recipient: str,
    subject: str,
    body: str,
    smtp_factory: Callable[..., Any] = smtplib.SMTP,
    sleep: Callable[[float], None] = time.sleep,
    username: str | None = None,
    password: str | None = None,
    starttls: bool = False,
    max_attempts: int = MAX_ATTEMPTS,
) -> int:
    """Gửi một thư văn bản thuần. Trả số lần thử đã dùng (1 khi thành công ngay).

    Không truyền thông tin xác thực thì hành vi như trước: không STARTTLS, không đăng nhập.
    """
    target = parse_smtp_url(smtp_url)
    _check_credentials(username, password, starttls)
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    for attempt in range(1, max_attempts + 1):
        try:
            with smtp_factory(target.host, target.port, timeout=TIMEOUT_SECONDS) as client:
                if starttls:
                    try:
                        client.starttls(context=ssl.create_default_context())
                    except smtplib.SMTPNotSupportedError:
                        raise MailError("smtp_tls_unavailable", attempt) from None
                    except ssl.SSLCertVerificationError:
                        raise MailError("smtp_tls_failed", attempt) from None
                if username is not None:
                    client.login(username, password or "")
                client.send_message(message)
            return attempt
        except smtplib.SMTPAuthenticationError as exc:
            if not _is_temporary_auth(exc):
                raise MailError("smtp_auth_failed", attempt) from None
        except smtplib.SMTPNotSupportedError:
            raise MailError("smtp_auth_unsupported", attempt) from None
        except smtplib.SMTPException as exc:
            if _is_permanent(exc):
                raise MailError("recipient_refused", attempt) from None
        except OSError:
            pass
        if attempt < max_attempts:
            sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS)) - 1])
    raise MailError("smtp_unavailable", max_attempts)
