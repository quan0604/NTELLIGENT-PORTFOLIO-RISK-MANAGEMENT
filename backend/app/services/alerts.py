"""Quy tắc cảnh báo, sự kiện và thông báo trong app (V2B3 · E5).

Phần này chỉ lưu, sửa, xóa quy tắc và đọc sự kiện, thông báo. Không đánh giá quy tắc: ngưỡng, hysteresis, cooldown và
việc ghi `alert_events` thuộc `alert_eval` của T31, chưa có trong bản này. Không có hàm nào trong module này tạo sự kiện.

Phạm vi theo loại (giả định của TV2, chờ DO xác nhận):
- weight_above, drawdown_below, missing_price: cần `portfolio_id` của chính người dùng, không có `asset_id`.
- price_change: cần `asset_id`, không có `portfolio_id`.
- sync_failed: không có phạm vi.
- price_above_sma, price_below_sma, rsi_above, rsi_below: cần asset_id, không nhận portfolio_id (v3 Task 13).
  Cửa sổ SMA chỉ 20, 50 hoặc 200 phiên; ngưỡng RSI từ 0 đến 100, kiểm cả khi sửa.

Giới hạn: MAX_ALERT_RULES quy tắc mỗi người dùng; vượt thì 422 `validation_error` (trường `kind`, mã `limit_reached`).
Danh mục hoặc tài sản không thuộc về người gọi trả 404, không tiết lộ sự tồn tại.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.alert_eval import KINDS, RSI_KINDS, SMA_KINDS
from app.core.errors import ApiError, field_detail
from app.db.models import Asset, AlertEvent, AlertRule, Notification, Portfolio
from app.services import audit

SMA_WINDOWS = (20, 50, 200)
CHANNELS = ("in_app", "email")
MAX_ALERT_RULES = 20
COOLDOWN_MIN = 1
COOLDOWN_MAX = 720
DEFAULT_COOLDOWN_HOURS = 24
MAX_THRESHOLD = Decimal("999999999999")
NOTIFICATION_PAGE = 50
NOT_FOUND_MESSAGE = "Không tồn tại hoặc không thuộc về bạn."


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=[field_detail(field, code, message)])


def _not_found() -> ApiError:
    return ApiError(404, "not_found", NOT_FOUND_MESSAGE)


def decimal_text(value: Decimal) -> str:
    """Chuỗi thập phân có ít nhất hai chữ số thập phân, bỏ số 0 thừa phía sau (khớp mẫu '30.00' và '0.12345678')."""
    text_value = format(value, "f")
    if "." not in text_value:
        return f"{text_value}.00"
    whole, frac = text_value.split(".")
    return f"{whole}.{frac.rstrip('0').ljust(2, '0')}"


def parse_threshold(raw: Any) -> Decimal:
    if not isinstance(raw, str) or not raw.strip():
        raise _invalid("threshold", "invalid_number", "Ngưỡng phải là chuỗi số thập phân.")
    try:
        value = Decimal(raw.strip())
    except InvalidOperation:
        raise _invalid("threshold", "invalid_number", "Ngưỡng phải là chuỗi số thập phân.") from None
    if not value.is_finite() or value < 0 or value > MAX_THRESHOLD:
        raise _invalid("threshold", "out_of_range", "Ngưỡng phải từ 0 đến 999999999999.")
    if value.as_tuple().exponent < -8:
        raise _invalid("threshold", "too_many_decimals", "Ngưỡng tối đa tám chữ số thập phân.")
    return value


def _clean_channels(raw: Any) -> list[str]:
    if not isinstance(raw, list) or not raw:
        raise _invalid("channels", "required", "Cần ít nhất một kênh.")
    seen: list[str] = []
    for channel in raw:
        if channel not in CHANNELS:
            raise _invalid("channels", "unsupported_channel", "Kênh chỉ là in_app hoặc email.")
        if channel not in seen:
            seen.append(channel)
    return seen


def _clean_cooldown(raw: Any) -> int:
    if not isinstance(raw, int) or isinstance(raw, bool) or not COOLDOWN_MIN <= raw <= COOLDOWN_MAX:
        raise _invalid("cooldown_hours", "out_of_range", f"Thời gian nghỉ từ {COOLDOWN_MIN} đến {COOLDOWN_MAX} giờ.")
    return raw


def _clean_window(raw: Any) -> int | None:
    if raw is None:
        return None
    if not isinstance(raw, int) or isinstance(raw, bool) or raw <= 0 or raw > 366:
        raise _invalid("window_days", "out_of_range", "Số ngày của cửa sổ từ 1 đến 366.")
    return raw


def _owned_portfolio_id(db: Session, user_id: uuid.UUID, raw: str) -> uuid.UUID:
    try:
        pid = uuid.UUID(raw)
    except (TypeError, ValueError):
        raise _not_found() from None
    row = db.execute(select(Portfolio.id).where(Portfolio.id == pid, Portfolio.user_id == user_id)).scalar_one_or_none()
    if row is None:
        raise _not_found()
    return row


def _asset_id(db: Session, raw: str) -> int:
    try:
        aid = int(raw)
    except (TypeError, ValueError):
        raise _not_found() from None
    if db.execute(select(Asset.id).where(Asset.id == aid, Asset.is_active.is_(True))).scalar_one_or_none() is None:
        raise _not_found()
    return aid


def _scope(
    db: Session, user_id: uuid.UUID, kind: str, portfolio_raw: Any, asset_raw: Any
) -> tuple[uuid.UUID | None, int | None]:
    portfolio_id = None if portfolio_raw is None else _owned_portfolio_id(db, user_id, str(portfolio_raw))
    asset_id = None if asset_raw is None else _asset_id(db, str(asset_raw))
    if kind in ("weight_above", "drawdown_below", "missing_price"):
        if portfolio_id is None or asset_id is not None:
            raise _invalid("portfolio_id", "scope_required", "Loại quy tắc này cần portfolio_id và không nhận asset_id.")
    elif kind == "price_change" or kind in SMA_KINDS or kind in RSI_KINDS:
        if asset_id is None or portfolio_id is not None:
            raise _invalid("asset_id", "scope_required", f"Loại {kind} cần asset_id và không nhận portfolio_id.")
    elif portfolio_id is not None or asset_id is not None:
        raise _invalid("kind", "scope_not_allowed", "sync_failed không có phạm vi danh mục hay mã.")
    return portfolio_id, asset_id


def _owned_rule(db: Session, user_id: uuid.UUID, rule_id: str) -> AlertRule:
    try:
        rid = int(rule_id)
    except (TypeError, ValueError):
        raise _not_found() from None
    row = db.execute(select(AlertRule).where(AlertRule.id == rid, AlertRule.user_id == user_id)).scalar_one_or_none()
    if row is None:
        raise _not_found()
    return row


def rule_out(row: AlertRule) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "kind": row.kind,
        "threshold": decimal_text(row.threshold),
        "window_days": row.window_days,
        "channels": list(row.channels),
        "cooldown_hours": row.cooldown_hours,
        "portfolio_id": None if row.portfolio_id is None else str(row.portfolio_id),
        "asset_id": None if row.asset_id is None else str(row.asset_id),
        "enabled": row.is_active,
    }


def list_rules(db: Session, *, user_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = db.execute(select(AlertRule).where(AlertRule.user_id == user_id).order_by(AlertRule.id)).scalars().all()
    return [rule_out(row) for row in rows]


def _forbidden() -> ApiError:
    return ApiError(403, "forbidden", "Không có quyền thực hiện thao tác này.")


def create_rule(
    db: Session,
    *,
    user_id: uuid.UUID,
    is_admin: bool,
    body: dict[str, Any],
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    kind = body.get("kind")
    if kind not in KINDS:
        raise _invalid("kind", "unsupported_kind", "Loại quy tắc không được hỗ trợ.")
    if kind == "sync_failed" and not is_admin:
        # Lỗi đồng bộ giá là trạng thái của cả hệ thống, không thuộc về một người dùng: chỉ admin đặt quy tắc.
        raise _forbidden()
    count = db.execute(select(func.count()).select_from(AlertRule).where(AlertRule.user_id == user_id)).scalar_one()
    if count >= MAX_ALERT_RULES:
        raise _invalid("kind", "limit_reached", f"Tối đa {MAX_ALERT_RULES} quy tắc cảnh báo mỗi người dùng.")
    threshold = parse_threshold(body.get("threshold"))
    if kind == "weight_above" and threshold > 100:
        raise _invalid("threshold", "out_of_range", "Ngưỡng tỷ trọng từ 0 đến 100.")
    if kind in RSI_KINDS and threshold > 100:
        raise _invalid("threshold", "out_of_range", "Mức RSI từ 0 đến 100.")
    # Phạm vi (danh mục, mã) kiểm trước cửa sổ, như trước Task 13: mã không tồn tại thì 404, không phải 422.
    portfolio_id, asset_id = _scope(db, user_id, kind, body.get("portfolio_id"), body.get("asset_id"))
    window_days = _clean_window(body.get("window_days"))
    if kind in SMA_KINDS and window_days not in SMA_WINDOWS:
        raise _invalid("window_days", "out_of_range", "Đường trung bình nhận 20, 50 hoặc 200 phiên.")
    row = AlertRule(
        user_id=user_id,
        portfolio_id=portfolio_id,
        asset_id=asset_id,
        kind=kind,
        threshold=threshold,
        window_days=window_days,
        channels=_clean_channels(body.get("channels")),
        is_active=bool(body.get("enabled", True)),
        cooldown_hours=_clean_cooldown(body.get("cooldown_hours", DEFAULT_COOLDOWN_HOURS)),
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.flush()
    audit.record(
        db,
        action="alert_rule.created",
        now=now,
        actor_user_id=user_id,
        entity_type="alert_rule",
        entity_id=str(row.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    return rule_out(row)


def update_rule(
    db: Session,
    *,
    user_id: uuid.UUID,
    is_admin: bool,
    rule_id: str,
    body: dict[str, Any],
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    row = _owned_rule(db, user_id, rule_id)
    if row.kind == "sync_failed" and not is_admin:
        raise _forbidden()
    if "threshold" in body:
        threshold = parse_threshold(body["threshold"])
        if row.kind == "weight_above" and threshold > 100:
            raise _invalid("threshold", "out_of_range", "Ngưỡng tỷ trọng từ 0 đến 100.")
        if row.kind in RSI_KINDS and threshold > 100:
            raise _invalid("threshold", "out_of_range", "Mức RSI từ 0 đến 100.")
        row.threshold = threshold
    if "channels" in body:
        row.channels = _clean_channels(body["channels"])
    if "cooldown_hours" in body:
        row.cooldown_hours = _clean_cooldown(body["cooldown_hours"])
    if "is_active" in body or "enabled" in body:
        flag = body["is_active"] if "is_active" in body else body["enabled"]
        if not isinstance(flag, bool):
            raise _invalid("enabled", "invalid_boolean", "Trường bật/tắt phải là true hoặc false.")
        row.is_active = flag
    row.updated_at = now
    audit.record(
        db,
        action="alert_rule.updated",
        now=now,
        actor_user_id=user_id,
        entity_type="alert_rule",
        entity_id=str(row.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    return rule_out(row)


def delete_rule(
    db: Session, *, user_id: uuid.UUID, rule_id: str, now: datetime, ip_address: str | None, request_id: str | None
) -> None:
    row = _owned_rule(db, user_id, rule_id)
    audit.record(
        db,
        action="alert_rule.deleted",
        now=now,
        actor_user_id=user_id,
        entity_type="alert_rule",
        entity_id=str(row.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.delete(row)
    db.commit()


def list_events(db: Session, *, user_id: uuid.UUID, rule_id: str) -> list[dict[str, Any]]:
    rule = _owned_rule(db, user_id, rule_id)
    rows = db.execute(
        select(AlertEvent).where(AlertEvent.rule_id == rule.id).order_by(AlertEvent.created_at.desc(), AlertEvent.id.desc())
    ).scalars().all()
    threshold = decimal_text(rule.threshold)
    return [
        {
            "id": str(row.id),
            "rule_id": str(rule.id),
            "session_date": row.session_date,
            "observed_value": None if row.observed_value is None else decimal_text(row.observed_value),
            "status": row.status,
            "dedupe_key": row.dedupe_key,
            "created_at": row.created_at,
            "fired_at": row.created_at,
            "value": None if row.observed_value is None else decimal_text(row.observed_value),
            "threshold": threshold,
            "delivery": row.delivery,
        }
        for row in rows
    ]


def notification_out(row: Notification) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "kind": row.kind,
        "title": row.title,
        "body": row.body,
        "link": row.link,
        "read_at": row.read_at,
        "created_at": row.created_at,
    }


def list_notifications(db: Session, *, user_id: uuid.UUID) -> dict[str, Any]:
    rows = (
        db.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(NOTIFICATION_PAGE)
        )
        .scalars()
        .all()
    )
    unread = db.execute(
        select(func.count()).select_from(Notification).where(Notification.user_id == user_id, Notification.read_at.is_(None))
    ).scalar_one()
    return {"items": [notification_out(row) for row in rows], "unread_count": int(unread)}


def mark_notification_read(
    db: Session, *, user_id: uuid.UUID, notification_id: str, now: datetime
) -> dict[str, Any]:
    """Đánh dấu đã đọc. Gọi lại trên thông báo đã đọc không đổi `read_at` (idempotent)."""
    try:
        nid = int(notification_id)
    except (TypeError, ValueError):
        raise _not_found() from None
    row = db.execute(
        select(Notification).where(Notification.id == nid, Notification.user_id == user_id)
    ).scalar_one_or_none()
    if row is None:
        raise _not_found()
    if row.read_at is None:
        row.read_at = now
        db.commit()
    return notification_out(row)
