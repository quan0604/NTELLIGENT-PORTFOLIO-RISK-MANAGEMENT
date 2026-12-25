"""Hợp đồng AI chat proxy (Luồng 1): kênh chat, ngữ cảnh script và trạng thái upstream.

Client chỉ gửi `channel`; backend tự sinh `session_id` theo `user.id` (xem
`app.services.ai_chat_proxy.session_id_for`) để tránh IDOR lịch sử chat.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

AiChatChannel = Literal["drawer", "script"]

AiScriptMode = Literal["create", "fix", "optimize"]
AiScriptKind = Literal["indicator", "strategy"]
AiChatProtocolMode = Literal["v1_compat", "v2_structured"]

AiHealthStatus = Literal["unconfigured", "checking", "connected", "degraded", "offline"]


class AiScriptError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    line: int = Field(ge=1)
    message: str = Field(min_length=1, max_length=2000)


class AiScriptBacktestStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    net_pct: float
    closed_trades: int = Field(ge=0)
    win_rate_pct: float
    profit_factor: float | None = None
    max_drawdown_pct: float


class AiScriptContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: AiScriptMode
    code: str | None = Field(default=None, max_length=65536)
    compile_error: AiScriptError | None = None
    backtest_stats: AiScriptBacktestStats | None = None
    symbol: str | None = Field(default=None, max_length=64)
    interval: str | None = Field(default=None, max_length=32)


class AiUserContext(BaseModel):
    # Cho phép trường upstream mới đi qua thay vì chặn cứng; `script_context` được tách
    # riêng theo chế độ giao thức ở tầng proxy (v1_compat/v2_structured).
    model_config = ConfigDict(extra="allow")

    current_page: str | None = Field(default=None, max_length=100)
    portfolio_label: str | None = Field(default=None, max_length=200)
    base_currency: Literal["VND", "USD"] | None = None
    as_of: str | None = Field(default=None, max_length=64)
    period: str | None = Field(default=None, max_length=64)
    facts: list[dict[str, Any]] | None = None
    charts: list[dict[str, Any]] | None = None
    script_context: AiScriptContext | None = None


class AiChatStreamRequest(BaseModel):
    # `extra="forbid"` chặn client tự gửi `session_id` (IDOR) hoặc trường lạ khác.
    model_config = ConfigDict(extra="forbid")

    channel: AiChatChannel = "drawer"
    message: str = Field(min_length=1, max_length=65536)
    user_context: AiUserContext | None = None


class AiChatAuditApplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: AiScriptKind
    auto_fix_rounds: int = Field(default=0, ge=0, le=10)


class AiChatHealthOut(BaseModel):
    # Ẩn URL đầy đủ nội bộ; chỉ trả trạng thái, latency và tên model nếu có.
    status: AiHealthStatus
    host: str | None = None
    latency_ms: float | None = None
    model: str | None = None
