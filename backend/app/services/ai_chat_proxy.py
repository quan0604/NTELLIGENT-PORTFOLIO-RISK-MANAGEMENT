"""Logic lõi của AI chat proxy (Luồng 1 · Task 1): SSRF guard, rate limiter,
sinh `session_id` theo tài khoản, dựng payload upstream và làm sạch `suggested_action`.

Không chứa khóa API/URL secret nào; router (Task 2) gắn thông tin xác thực phía server.
"""

from __future__ import annotations

import copy
import ipaddress
import json
import socket
import threading
import uuid
from collections.abc import Callable
from typing import Any, Literal
from urllib.parse import urlparse

from app.core.errors import ApiError
from app.schemas.ai_chat import AiChatChannel, AiChatStreamRequest
from app.services.ai_chat_output import filter_sources, redact_assistant_text

_PROTOCOL_MODES = ("v1_compat", "v2_structured")

_ALLOWED_SUGGESTED_ACTION_TYPES = frozenset(
    {
        "price_alert",
        "watchlist_add",
        "chart_draw_horizontal",
        "report_generate",
        "portfolio_summary",
        "chart_view",
        "chart_indicator",
        "chart_price_action",
        "navigate_page",
        "script_propose",
    }
)

_MAX_SCRIPT_PROPOSE_CODE_BYTES = 32 * 1024

_LOCAL_HOSTNAMES = frozenset({"localhost", "127.0.0.1", "::1"})

_MAX_V1_CODE_CHARS = 2500

_PINE_SUBSET_NOTE = (
    "Chỉ dùng tập con Pine v5: indicator, strategy, input.int, input.float, "
    "ta.sma, ta.ema, ta.rsi, ta.bb, ta.stdev, ta.macd, ta.atr, ta.crossover, ta.crossunder, "
    "plot, hline, strategy.entry, strategy.close, color.*. "
    "Dùng overlay=true cho chỉ báo trên nến (SMA, EMA, BB); "
    "BẮT BUỘC overlay=false cho dao động ở khung phụ (RSI, MACD, ATR). "
    "Chỉ trả về 1 khối mã pine hoàn chỉnh và tối đa 1 câu ngắn dưới 20 từ, KHÔNG giải thích dài."
)


def _format_v1_script_message(message: str, script_context: dict[str, Any]) -> str:
    """Dựng ngữ cảnh tự nhiên bằng tiếng Việt cho server AI v1.

    Tránh thẻ XML giả và cụm từ kích hoạt bộ lọc an toàn; khi `mode="create"`
    không gửi lại mã mẫu đang mở để model tập trung đúng yêu cầu mới.
    """
    parts: list[str] = [message.strip()]
    mode = str(script_context.get("mode") or "create")
    symbol = script_context.get("symbol")
    interval = script_context.get("interval")

    if symbol and interval:
        parts.append(f"Biểu đồ hiện tại: {symbol} (khung {interval}).")
    elif symbol:
        parts.append(f"Biểu đồ hiện tại: {symbol}.")
    elif interval:
        parts.append(f"Khung thời gian hiện tại: {interval}.")

    if mode == "create":
        parts.append(
            f"Trả đúng 1 khối ```pine ... ``` ngắn gọn, không giải thích dài. {_PINE_SUBSET_NOTE}"
        )
        return "\n\n".join(parts)

    if mode == "fix":
        err = script_context.get("compile_error")
        if isinstance(err, dict):
            line = err.get("line")
            err_msg = err.get("message")
            if line is not None and err_msg:
                parts.append(f"Lỗi biên dịch ở dòng {line}: {err_msg}.")
        parts.append(f"Sửa đúng lỗi và trả lại toàn bộ mã trong 1 khối mã pine, không giải thích dài. {_PINE_SUBSET_NOTE}")
    else:
        stats = script_context.get("backtest_stats")
        if isinstance(stats, dict):
            stat_items = [f"{k}={v}" for k, v in stats.items() if v is not None]
            if stat_items:
                parts.append("Kết quả backtest hiện tại: " + ", ".join(stat_items) + ".")
        parts.append(
            f"Cải tiến chiến lược bên dưới, chỉ trả 1 khối mã pine hoàn chỉnh và tối đa 1 câu tóm tắt ngắn, không giải thích dài. {_PINE_SUBSET_NOTE}"
        )

    raw_code = script_context.get("code")
    if isinstance(raw_code, str) and raw_code.strip():
        safe_code = raw_code.replace("```", "'''")
        if len(safe_code) > _MAX_V1_CODE_CHARS:
            safe_code = safe_code[:_MAX_V1_CODE_CHARS].rstrip() + "\n// ... (đã rút gọn)"
        parts.append(f"```pine\n{safe_code}\n```")

    return "\n\n".join(parts)


def _upstream_rejected() -> ApiError:
    return ApiError(
        503,
        "ai_chat_upstream_not_allowed",
        "Server AI chưa được cấu hình hoặc địa chỉ upstream không được phép.",
    )


def session_id_for(user_id: uuid.UUID, channel: AiChatChannel) -> str:
    """Sinh session_id URL-safe theo tài khoản và kênh chat: `u-{uid_hex}-{channel}`.

    Không chứa dấu `:` (một số server/tunnel upstream không chấp nhận ký tự này trong
    đường dẫn session) và chỉ gồm `[a-zA-Z0-9_-]`.
    """
    return f"u-{user_id.hex}-{channel}"


def _parse_allowed_hosts(allowed_hosts: str) -> list[str]:
    return [entry.strip().lower() for entry in (allowed_hosts or "").split(",") if entry.strip()]


def _host_allowed(hostname: str, allowed_hosts: str) -> bool:
    for entry in _parse_allowed_hosts(allowed_hosts):
        if entry.startswith("*."):
            suffix = entry[2:]
            if suffix and hostname.endswith("." + suffix):
                return True
        elif hostname == entry:
            return True
    return False


def _default_resolve_host(hostname: str) -> list[str]:
    # Chỉ dùng cổng mặc định theo hostname; địa chỉ IP literal cũng phân giải được qua getaddrinfo.
    infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in ips:
            ips.append(str(sockaddr[0]))
    return ips


def _is_blocked_ip(ip_text: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_text)
    except ValueError:
        return True
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_upstream_url(
    raw_url: str,
    *,
    allowed_hosts: str,
    cookie_secure: bool,
    resolve_host: Callable[[str], list[str]] | None = None,
) -> str:
    """Kiểm tra URL upstream theo allowlist + quy tắc SSRF, trả URL đã chuẩn hóa (bỏ `/` cuối).

    - Từ chối userinfo nhúng trong URL, host ngoài allowlist và mọi lỗi phân giải DNS.
    - `cookie_secure=True`: chỉ `https`, và từ chối nếu DNS phân giải ra IP
      private/loopback/link-local/multicast/reserved (chống DNS rebinding tới mạng nội bộ).
    - `cookie_secure=False` (dev cục bộ): cho phép `http` cho localhost/127.0.0.1/::1
      khi host nằm trong allowlist và bỏ qua bước chặn IP như trên.
    """
    url_text = (raw_url or "").strip()
    if not url_text:
        raise _upstream_rejected()

    try:
        parsed = urlparse(url_text)
        _ = parsed.port  # cổng hỏng định dạng cũng bị urlparse ném ValueError khi truy cập
    except ValueError:
        raise _upstream_rejected() from None

    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").lower()
    if scheme not in {"http", "https"} or not hostname:
        raise _upstream_rejected()
    if parsed.username or parsed.password:
        raise _upstream_rejected()

    if cookie_secure:
        if scheme != "https":
            raise _upstream_rejected()
    elif scheme == "http" and hostname not in _LOCAL_HOSTNAMES:
        raise _upstream_rejected()

    if not _host_allowed(hostname, allowed_hosts):
        raise _upstream_rejected()

    if cookie_secure:
        resolver = resolve_host or _default_resolve_host
        try:
            resolved_ips = resolver(hostname)
        except Exception:
            raise _upstream_rejected() from None
        if not resolved_ips:
            raise _upstream_rejected()
        if any(_is_blocked_ip(str(ip)) for ip in resolved_ips):
            raise _upstream_rejected()

    host_header = f"[{hostname}]" if ":" in hostname else hostname
    if parsed.port is not None:
        host_header = f"{host_header}:{parsed.port}"
    path = (parsed.path or "").rstrip("/")
    return f"{scheme}://{host_header}{path}"


class SlidingWindowRateLimiter:
    """Rate limiter cửa sổ trượt theo khóa (thường là user.id), lưu trong bộ nhớ tiến trình."""

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, *, now: float, limit: int, window_seconds: float = 60.0) -> bool:
        if limit <= 0:
            return False
        cutoff = now - window_seconds
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if t > cutoff]
            if len(hits) >= limit:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


def build_upstream_stream_payload(
    req: AiChatStreamRequest,
    *,
    session_id: str,
    protocol_mode: Literal["v1_compat", "v2_structured"],
) -> dict[str, Any]:
    """Dựng body gửi upstream.

    - `v2_structured`: giữ nguyên `user_context.script_context`.
    - `v1_compat` (mặc định): tách `script_context` khỏi `user_context` (server cũ báo
      422 vì trường lạ) và đóng gói JSON của nó vào cuối `message` trong cặp thẻ
      `<iprm_script_data>...</iprm_script_data>` kèm nhắc rút gọn danh sách hàm hỗ trợ.
      Đánh dấu đóng thẻ xuất hiện bên trong dữ liệu được thoát thành `<\\/iprm_script_data>`
      để mã script không phá vỡ khung phân tách.
    """
    if protocol_mode not in _PROTOCOL_MODES:
        raise ApiError(503, "ai_chat_protocol_mode_invalid", "Chế độ giao thức AI chat không hợp lệ.")

    user_context: dict[str, Any] = {}
    if req.user_context is not None:
        user_context = req.user_context.model_dump(mode="json", exclude_none=True)

    message = req.message
    if protocol_mode == "v1_compat":
        script_context = user_context.pop("script_context", None)
        if isinstance(script_context, dict):
            message = _format_v1_script_message(message, script_context)

    return {
        "session_id": session_id,
        "message": message,
        "user_context": user_context,
    }


def sanitize_meta_payload(payload: dict[str, Any], *, upstream_host: str = "") -> dict[str, Any]:
    """Làm sạch `suggested_action` trong payload `meta` nhận từ upstream SSE.

    Chỉ cho phép các `type` trong allowlist; với `script_propose`, yêu cầu
    `params.kind` hợp lệ, `params.code` dạng chuỗi và dài tối đa 32 KB UTF-8,
    đồng thời ép `confirm_required=True`. Sai định dạng/vượt cỡ thì đặt
    `suggested_action` về `None` mà không phá vỡ luồng SSE.
    """
    sanitized: dict[str, Any] = {}
    if isinstance(payload.get("session_id"), str):
        sanitized["session_id"] = payload["session_id"]
    if "sources" in payload:
        sanitized["sources"] = filter_sources(payload["sources"], upstream_host=upstream_host)
    if "disclaimer" in payload and (payload["disclaimer"] is None or isinstance(payload["disclaimer"], str)):
        disclaimer = payload["disclaimer"]
        sanitized["disclaimer"] = (
            redact_assistant_text(disclaimer, upstream_host=upstream_host) if isinstance(disclaimer, str) else None
        )
    if isinstance(payload.get("guard_blocked"), bool):
        sanitized["guard_blocked"] = payload["guard_blocked"]
    if "suggested_action" in payload:
        sanitized["suggested_action"] = copy.deepcopy(payload["suggested_action"])
    if "suggested_action" not in sanitized:
        return sanitized

    action = sanitized.get("suggested_action")
    if action is None:
        return sanitized

    if not isinstance(action, dict):
        sanitized["suggested_action"] = None
        return sanitized

    action_type = action.get("type")
    if not isinstance(action_type, str) or action_type not in _ALLOWED_SUGGESTED_ACTION_TYPES:
        sanitized["suggested_action"] = None
        return sanitized

    if action_type == "script_propose":
        params = action.get("params")
        if not isinstance(params, dict):
            sanitized["suggested_action"] = None
            return sanitized
        code = params.get("code")
        if params.get("kind") not in {"indicator", "strategy"} or not isinstance(code, str):
            sanitized["suggested_action"] = None
            return sanitized
        if len(code.encode("utf-8")) > _MAX_SCRIPT_PROPOSE_CODE_BYTES:
            sanitized["suggested_action"] = None
            return sanitized
        action["confirm_required"] = True

    sanitized["suggested_action"] = action
    return sanitized
