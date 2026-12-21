"""Tóm tắt tiếng Việt xác định từ số liệu lịch kinh tế có nguồn (T3)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from app.schemas.economic import EconomicEventOut


def _to_decimal(raw: str | None) -> Decimal | None:
    if raw is None or not raw.strip():
        return None
    try:
        return Decimal(raw.strip())
    except InvalidOperation:
        return None


def _fmt_vi(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    if text == "-0":
        text = "0"
    return text.replace(".", ",")


def _unit_suffix(unit: str) -> str:
    cleaned = unit.strip()
    if not cleaned:
        return ""
    if cleaned == "%":
        return "%"
    return f" {cleaned}"


def summarize_economic_release(event: EconomicEventOut) -> str | None:
    """Trả một câu tóm tắt tiếng Việt chỉ từ số liệu có nguồn; None nếu chưa công bố hoặc đã hủy."""
    if not event.released or event.status in {"scheduled", "awaiting_release", "cancelled"}:
        return None

    head = f"{event.title} ({event.period})" if event.period else event.title
    actual = _to_decimal(event.actual)
    forecast = _to_decimal(event.forecast)
    previous = _to_decimal(event.previous)
    revised = _to_decimal(event.revised_actual)

    # Phát biểu / họp báo / sự kiện định tính: không bịa nội dung phát biểu
    if actual is None and forecast is None and previous is None:
        return f"{head} (xem nguồn chính thức)" if event.source_url else head

    if actual is None:
        return None

    suffix = _unit_suffix(event.unit)
    parts = [f"{head}: {_fmt_vi(actual)}{suffix}"]
    if forecast is not None:
        diff = actual - forecast
        if diff == 0:
            parts.append("khớp dự báo")
        else:
            direction = "cao hơn dự báo" if diff > 0 else "thấp hơn dự báo"
            abs_text = _fmt_vi(abs(diff))
            diff_unit = " điểm phần trăm" if event.unit.strip() == "%" else suffix
            parts.append(f"{direction} {abs_text}{diff_unit}")

    text = ", ".join(parts)
    if revised is not None:
        text += f"; điều chỉnh thành {_fmt_vi(revised)}{suffix}"
    return text + "."
