"""Gửi email thông báo qua SMTP (V2B3 · E5). Demo dùng Mailpit (`deploy/compose.mail.yaml`) qua `IPRM_SMTP_URL=smtp://mailpit:1025`.

- Lỗi tạm (mất kết nối, timeout, SMTP 4xx) được thử lại tối đa MAX_ATTEMPTS lần, có chờ giữa các lần.
- Lỗi vĩnh viễn (SMTP 5xx, ví dụ người nhận bị từ chối) dừng ngay, không thử lại.
- Lỗi cuối cùng ném `MailError` với mã ổn định; nội dung thư, địa chỉ và thông tin xác thực không đưa vào thông báo lỗi.
- URL có tên người dùng hoặc mật khẩu bị từ chối: chưa có SMTP xác thực trong bản này.

Hàm nhận `smtp_factory` và `sleep` để kiểm thử mà không gửi thật.
"""

from __future__ import annotations

import smtplib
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
    """Không gửi được thư. `code` là `smtp_unavailable` (đã thử hết) hoặc `recipient_refused` (vĩnh viễn)."""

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
        raise ConfigurationError("IPRM_SMTP_URL không chứa tên người dùng hoặc mật khẩu: SMTP xác thực chưa được hỗ trợ.")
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


def send_mail(
    *,
    smtp_url: str,
    sender: str,
    recipient: str,
    subject: str,
    body: str,
    smtp_factory: Callable[..., Any] = smtplib.SMTP,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Gửi một thư văn bản thuần. Trả số lần thử đã dùng (1 khi thành công ngay)."""
    target = parse_smtp_url(smtp_url)
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with smtp_factory(target.host, target.port, timeout=TIMEOUT_SECONDS) as client:
                client.send_message(message)
            return attempt
        except smtplib.SMTPException as exc:
            if _is_permanent(exc):
                raise MailError("recipient_refused", attempt) from None
        except OSError:
            pass
        if attempt < MAX_ATTEMPTS:
            sleep(BACKOFF_SECONDS[attempt - 1])
    raise MailError("smtp_unavailable", MAX_ATTEMPTS)
