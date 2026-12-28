import uuid

import pytest

from app.core.errors import ApiError
from app.schemas.ai_chat import AiChatStreamRequest, AiScriptContext, AiScriptError
from app.services.ai_chat_proxy import (
    SlidingWindowRateLimiter,
    build_upstream_stream_payload,
    sanitize_meta_payload,
    session_id_for,
    validate_upstream_url,
)


def test_session_id_is_url_safe_and_scoped():
    uid = uuid.UUID("11111111-2222-3333-4444-555555555555")
    sid = session_id_for(uid, "script")
    assert sid == "u-11111111222233334444555555555555-script"
    assert ":" not in sid


def test_ssrf_blocks_http_and_private_dns_when_cookie_secure():
    with pytest.raises(ApiError) as e1:
        validate_upstream_url("http://demo.trycloudflare.com", allowed_hosts="*.trycloudflare.com", cookie_secure=True)
    assert e1.value.status_code == 503

    with pytest.raises(ApiError) as e2:
        validate_upstream_url(
            "https://demo.trycloudflare.com",
            allowed_hosts="*.trycloudflare.com",
            cookie_secure=True,
            resolve_host=lambda _h: ["127.0.0.1"],
        )
    assert e2.value.status_code == 503

    ok = validate_upstream_url(
        "https://demo.trycloudflare.com/",
        allowed_hosts="*.trycloudflare.com",
        cookie_secure=True,
        resolve_host=lambda _h: ["104.16.1.1"],
    )
    assert ok == "https://demo.trycloudflare.com"


def test_ssrf_allows_localhost_only_in_dev():
    ok = validate_upstream_url(
        "http://127.0.0.1:8001",
        allowed_hosts="127.0.0.1,localhost",
        cookie_secure=False,
        resolve_host=lambda _h: ["127.0.0.1"],
    )
    assert ok == "http://127.0.0.1:8001"


def test_v1_compat_create_omits_template_code_and_trigger_phrases():
    req = AiChatStreamRequest(
        channel="script",
        message="Tạo chỉ báo SMA 10",
        user_context={
            "current_page": "bieu-do",
            "script_context": AiScriptContext(
                mode="create",
                code='//@version=5\nstrategy("Cắt MA 20/50", overlay=true)',
                symbol="BTCUSDT",
                interval="5m",
            ),
        },
    )
    payload = build_upstream_stream_payload(req, session_id="u-abc-script", protocol_mode="v1_compat")
    assert "script_context" not in (payload.get("user_context") or {})
    assert "chỉ dẫn hệ thống" not in payload["message"].lower()
    assert "dữ liệu không tin cậy" not in payload["message"].lower()
    assert "<iprm_script_data>" not in payload["message"]
    assert "</iprm_script_data>" not in payload["message"]
    assert "Cắt MA 20/50" not in payload["message"]
    assert "BTCUSDT" in payload["message"]
    assert "5m" in payload["message"]
    assert "```pine" in payload["message"]
    assert "overlay=false" in payload["message"]


def test_v1_compat_fix_includes_error_and_bounded_code_without_trigger_phrases():
    long_code = "strategy('X', overlay=true)\n```\n" + ("a = 1\n" * 900)
    req = AiChatStreamRequest(
        channel="script",
        message="Sửa lỗi giúp mình",
        user_context={
            "current_page": "bieu-do",
            "script_context": AiScriptContext(
                mode="fix",
                code=long_code,
                compile_error=AiScriptError(line=2, message="Sai cú pháp"),
            ),
        },
    )
    payload = build_upstream_stream_payload(req, session_id="u-abc-script", protocol_mode="v1_compat")
    assert "script_context" not in (payload.get("user_context") or {})
    assert "chỉ dẫn hệ thống" not in payload["message"].lower()
    assert "<iprm_script_data>" not in payload["message"]
    assert "dòng 2" in payload["message"].lower()
    assert "Sai cú pháp" in payload["message"]
    assert "strategy('X', overlay=true)" in payload["message"]
    assert "```pine" in payload["message"]
    # Triple backticks inside user code must not break the outer fence
    assert payload["message"].count("```") == 2
    assert len(payload["message"]) < 4600


def test_v2_structured_preserves_script_context():
    req = AiChatStreamRequest(
        channel="script",
        message="Tạo RSI",
        user_context={"script_context": AiScriptContext(mode="create")},
    )
    payload = build_upstream_stream_payload(req, session_id="u-abc-script", protocol_mode="v2_structured")
    assert payload["user_context"]["script_context"]["mode"] == "create"


def test_sanitize_meta_strips_unknown_and_oversized_actions():
    bad_type = sanitize_meta_payload({"suggested_action": {"type": "shell_exec", "params": {}}})
    assert bad_type["suggested_action"] is None

    huge_code = "a" * (32 * 1024 + 10)
    oversized = sanitize_meta_payload(
        {
            "suggested_action": {
                "type": "script_propose",
                "label": "Big",
                "params": {"kind": "indicator", "name": "X", "code": huge_code},
                "confirm_required": True,
            }
        }
    )
    assert oversized["suggested_action"] is None

    valid = sanitize_meta_payload(
        {
            "suggested_action": {
                "type": "script_propose",
                "label": "RSI",
                "params": {"kind": "indicator", "name": "RSI", "code": 'indicator("R")'},
                "confirm_required": False,
            }
        }
    )
    assert valid["suggested_action"]["confirm_required"] is True


def test_sliding_window_rate_limiter():
    rl = SlidingWindowRateLimiter()
    assert rl.allow("u1", now=100.0, limit=2) is True
    assert rl.allow("u1", now=110.0, limit=2) is True
    assert rl.allow("u1", now=120.0, limit=2) is False
    assert rl.allow("u1", now=161.0, limit=2) is True


def test_meta_exposes_only_public_fields_and_keeps_pine_action():
    action = {
        "type": "script_propose", "label": "RSI", "confirm_required": False,
        "params": {"kind": "indicator", "name": "RSI", "code": 'indicator("R")\n// example.md'},
    }
    cleaned = sanitize_meta_payload({
        "session_id": "s", "sources": ["SKILL.md", "https://docs.example.org/guide.md", "https://ai.example.org/a"],
        "suggested_action": action, "disclaimer": None, "guard_blocked": False, "internal_path": "/srv/private",
    }, upstream_host="ai.example.org")
    assert set(cleaned) == {"session_id", "sources", "suggested_action", "disclaimer", "guard_blocked"}
    assert cleaned["sources"] == ["https://docs.example.org/guide.md"]
    assert cleaned["suggested_action"] == {**action, "confirm_required": True}
