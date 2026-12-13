"""Gửi email cho cảnh báo giá đã kích hoạt (v3 Task 24).

Task 23 ghi cảnh báo ở trạng thái `triggered` với `email_status='pending'` và thông báo trong ứng dụng. Module này chỉ
cập nhật trạng thái giao thư. Thông báo trong ứng dụng không bị đổi ở bất kỳ nhánh nào.

- Mỗi lượt lấy tối đa BATCH_SIZE bản ghi theo thứ tự ổn định, khóa `FOR UPDATE SKIP LOCKED` trên dòng cảnh báo, nên hai
  tiến trình không cùng gửi một bản ghi trong hoạt động bình thường.
- Người nhận là `users.email` của chủ cảnh báo. Không lấy địa chỉ từ client.
- Mỗi lượt gọi người gửi đúng một lần (`max_attempts=1`), nên `email_attempts` đếm đúng số lần thử thật.
  Lỗi tạm dưới MAX_DELIVERY_ATTEMPTS lần giữ `pending`; lần thứ ba thành `failed`.
- Lỗi vĩnh viễn thành `failed` ngay. Lỗi xác thực 535 còn dừng cả lượt, vì mọi thư sau đó cũng sẽ bị từ chối.
- Không có `IPRM_SMTP_URL` thì `skipped`, không gọi SMTP.
- Lỗi cấu hình làm lượt không chạy: không đổi bản ghi nào, chờ cấu hình được sửa.
- Commit một lần cho cả lượt, nên khóa được giữ suốt lượt. Giới hạn: nếu SMTP đã nhận thư nhưng tiến trình dừng trước
  khi commit, bản ghi còn `pending` và có thể gửi lại sau khi khởi động lại.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ConfigurationError, Settings
from app.db.models import Instrument, PriceAlert, User
from app.services.mailer import MailError, parse_smtp_url, send_mail

BATCH_SIZE = 20
MAX_DELIVERY_ATTEMPTS = 3
SIMULATED_LABEL = "Mô phỏng (không phải giá thị trường thật)"
# Lỗi cấu hình: không đụng tới bản ghi nào, để sau khi sửa cấu hình thì gửi tiếp.
CONFIG_CODES = frozenset({"smtp_config_incomplete", "smtp_tls_required", "smtp_url_invalid"})

logger = logging.getLogger(__name__)
SendFn = Callable[..., int]


def _plain(value: Decimal) -> str:
    return format(value.normalize(), "f")


def source_label(source: str, symbol: str, source_symbol: str | None) -> str:
    if source == "simulated":
        return SIMULATED_LABEL
    if source == "binance_futures":
        return f"Hợp đồng Binance {source_symbol or symbol}"
    return f"Binance Spot {source_symbol or symbol}"


def build_message(
    *,
    symbol: str,
    source: str,
    source_symbol: str | None,
    target: Decimal,
    triggered_price: Decimal,
    triggered_at: datetime,
) -> tuple[str, str]:
    """Tiêu đề và nội dung trung tính bằng tiếng Việt: mã, ngưỡng, giá lúc kích hoạt, thời gian UTC và nguồn."""
    when = triggered_at.astimezone(UTC).strftime("%H:%M UTC ngày %d/%m/%Y")
    subject = f"{symbol} đã chạm {_plain(target)}"
    body = (
        f"{symbol} đã chạm {_plain(target)} lúc {when}.\n"
        f"Giá tại thời điểm kích hoạt: {_plain(triggered_price)}.\n"
        f"Dữ liệu: {source_label(source, symbol, source_symbol)}.\n\n"
        "Thông báo này theo ngưỡng bạn đã đặt, không phải khuyến nghị đầu tư.\n"
    )
    return subject, body


def config_problem(settings: Settings) -> str | None:
    """Lỗi cấu hình làm lượt gửi không chạy an toàn. Chỉ xét khi đã có `smtp_url`."""
    if not settings.smtp_url:
        return None
    try:
        parse_smtp_url(settings.smtp_url)
    except ConfigurationError:
        return "smtp_url_invalid"
    user = settings.smtp_user
    password = settings.smtp_password.get_secret_value()
    if user or password:
        if not settings.smtp_starttls:
            return "smtp_tls_required"
        if not (user and password):
            return "smtp_config_incomplete"
    return None


def send_pending(db: Session, *, now: datetime, settings: Settings, send: SendFn = send_mail) -> int:
    """Xử lý tối đa BATCH_SIZE cảnh báo đang chờ gửi, rồi commit. Trả số bản ghi đã xử lý trong lượt."""
    problem = config_problem(settings)
    if problem is not None:
        logger.warning("Cấu hình SMTP chưa dùng được (%s); cảnh báo giữ trạng thái chờ.", problem)
        return 0

    rows = db.execute(
        select(PriceAlert, User.email, User.notify_email, Instrument.symbol, Instrument.source_symbol)
        .join(User, User.id == PriceAlert.user_id)
        .join(Instrument, Instrument.id == PriceAlert.instrument_id)
        .where(PriceAlert.status == "triggered", PriceAlert.email_status == "pending")
        .order_by(PriceAlert.triggered_at, PriceAlert.id)
        .limit(BATCH_SIZE)
        .with_for_update(of=PriceAlert, skip_locked=True)
    ).all()

    username = settings.smtp_user or None
    password = settings.smtp_password.get_secret_value() or None
    processed = 0
    for alert, recipient, notify_email, symbol, source_symbol in rows:
        processed += 1
        if not notify_email:
            alert.email_status = "skipped"
            continue
        if not settings.smtp_url:
            alert.email_status = "skipped"
            continue
        subject, body = build_message(
            symbol=symbol,
            source=alert.source,
            source_symbol=source_symbol,
            target=alert.target_price,
            triggered_price=alert.triggered_price,  # type: ignore[arg-type]  # ràng buộc CHECK bảo đảm có giá
            triggered_at=alert.triggered_at,  # type: ignore[arg-type]  # ràng buộc CHECK bảo đảm có thời điểm
        )
        try:
            send(
                smtp_url=settings.smtp_url,
                sender=settings.smtp_from,
                recipient=recipient,
                subject=subject,
                body=body,
                username=username,
                password=password,
                starttls=settings.smtp_starttls,
                max_attempts=1,
            )
        except MailError as exc:
            if exc.code in CONFIG_CODES:
                break
            alert.email_attempts += 1
            if exc.code == "smtp_unavailable" and alert.email_attempts < MAX_DELIVERY_ATTEMPTS:
                alert.email_status = "pending"
            else:
                alert.email_status = "failed"
            if exc.code == "smtp_auth_failed":
                break
            continue
        alert.email_attempts += 1
        alert.email_status = "sent"

    db.commit()
    if rows:
        logger.info("Lượt gửi email lúc %s: đã xử lý %d cảnh báo.", now.isoformat(), processed)
    return processed
