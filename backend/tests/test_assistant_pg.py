"""V2B4 · E9 trên PostgreSQL: bật trợ lý, tóm tắt qua pipeline, cache, hạn mức, lỗi nhà cung cấp, phản hồi, tin.

Nhà cung cấp là StubProvider (mặc định) hoặc bản giả có kịch bản riêng cho từng test. Không gọi mạng.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import assistant as assistant_service
from app.services.assistant import DISCLAIMER, ProviderError, ProviderResult
from tests.conftest import PASSWORD_A, PASSWORD_B, TEST_ORIGIN
from tests.helpers import csrf_headers, login, register_and_login

pytestmark = pytest.mark.postgres

OWNER = "e9.owner@example.com"
OTHER = "e9.other@example.com"
D1, D8 = "2026-11-02", "2026-11-11"
AS_OF = "2026-11-11"
PROFILE = "/api/v1/profile"


def _seed_market(db: Session) -> None:
    db.execute(text(
        "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size, sector) VALUES"
        " ('XYZ', 'Demo XYZ', 'stock', 'USD', 'XNYS', true, 1, 'Công nghệ'),"
        " ('ABC', 'Demo ABC', 'stock', 'USD', 'XNYS', true, 1, 'Tài chính')"
    ))
    for symbol in ("XYZ", "ABC"):
        asset_id = int(db.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())
        for day, close in ((D1, "100"), ("2026-11-03", "110"), ("2026-11-04", "110"), ("2026-11-05", "110"),
                           ("2026-11-06", "110"), ("2026-11-09", "110"), ("2026-11-10", "110"), (D8, "120")):
            db.execute(text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated)"
                " VALUES (:a, :d, :c, 'fixture', true)"
            ), {"a": asset_id, "d": date.fromisoformat(day), "c": Decimal(close)})
    for day in (D1, "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10", D8):
        db.execute(text(
            "INSERT INTO fx_rates (base, quote, rate_date, rate) VALUES ('USD', 'VND', :d, 25400)"
            " ON CONFLICT DO NOTHING"
        ), {"d": date.fromisoformat(day)})
    db.commit()


@pytest.fixture
def world(db_session: Session) -> Session:
    _seed_market(db_session)
    return db_session


@pytest.fixture
def owner(new_client: Callable[..., TestClient], world: Session) -> tuple[TestClient, str]:
    client = new_client()
    return client, register_and_login(client, OWNER, PASSWORD_A)


@pytest.fixture
def portfolio(owner: tuple[TestClient, str], world: Session) -> str:
    client, token = owner
    created = client.post("/api/v1/portfolios", json={"name": "E9 USD", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    pid = str(created.json()["id"])
    xyz = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'XYZ'")).scalar_one())
    abc = int(world.execute(text("SELECT id FROM assets WHERE symbol = 'ABC'")).scalar_one())
    for body in (
        {"type": "deposit", "trade_date": D1, "currency": "USD", "amount": "10000"},
        {"type": "buy", "trade_date": D1, "asset_id": str(xyz), "quantity": "50", "price": "100"},
        {"type": "buy", "trade_date": D1, "asset_id": str(abc), "quantity": "20", "price": "100"},
    ):
        response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
        assert response.status_code == 201, response.text
    return pid


def _enable(client: TestClient, token: str, enabled: bool = True) -> Any:
    return client.patch(PROFILE, json={"assistant_enabled": enabled}, headers=csrf_headers(token))


@pytest.fixture
def enabled_owner(owner: tuple[TestClient, str], portfolio: str) -> tuple[TestClient, str]:
    client, token = owner
    response = _enable(client, token)
    assert response.status_code == 200, response.text
    return client, token


def _summary(client: TestClient, token: str, pid: str, body: dict[str, Any] | None = None) -> Any:
    return client.post(f"/api/v1/portfolios/{pid}/assistant/summary", json=body or {"as_of": AS_OF, "period": "ALL"},
                       headers=csrf_headers(token))


def test_profile_patch_requires_auth_and_csrf_and_sets_timestamp(
    new_client: Callable[..., TestClient], owner: tuple[TestClient, str]
) -> None:
    client, token = owner
    assert new_client().patch(PROFILE, json={"assistant_enabled": True}).status_code == 401
    assert client.patch(PROFILE, json={"assistant_enabled": True}).status_code == 403
    on = _enable(client, token, True)
    assert on.status_code == 200
    assert on.json()["assistant_enabled"] is True
    assert on.json()["assistant_enabled_at"] is not None
    off = _enable(client, token, False)
    assert off.json() == {
        "assistant_enabled": False,
        "assistant_enabled_at": None,
        "notify_email": True,
        "notify_in_app": True,
    }


def test_profile_get_reads_saved_settings_for_current_account(
    new_client: Callable[..., TestClient], owner: tuple[TestClient, str]
) -> None:
    client_a, token_a = owner
    client_b = new_client()
    register_and_login(client_b, "assistant-profile-b@example.com", PASSWORD_A)
    default = {
        "assistant_enabled": False,
        "assistant_enabled_at": None,
        "notify_email": True,
        "notify_in_app": True,
    }

    assert new_client().get(PROFILE).status_code == 401
    for client in (client_a, client_b):
        response = client.get(PROFILE)
        assert response.status_code == 200
        assert response.json() == default

    enabled = _enable(client_a, token_a, True)
    assert enabled.status_code == 200
    assert enabled.json()["assistant_enabled_at"] is not None
    assert client_a.get(PROFILE).json() == enabled.json()
    assert client_b.get(PROFILE).json() == default

    disabled = _enable(client_a, token_a, False)
    assert disabled.status_code == 200
    assert client_a.get(PROFILE).json() == disabled.json() == default
    assert client_b.get(PROFILE).json() == default


def test_profile_patch_rejects_unknown_or_wrong_type_fields(owner: tuple[TestClient, str]) -> None:
    client, token = owner
    assert client.patch(PROFILE, json={"assistant_enabled": "yes"}, headers=csrf_headers(token)).status_code == 422
    assert client.patch(PROFILE, json={"assistant_enabled": True, "x": 1}, headers=csrf_headers(token)).status_code == 422


def test_summary_is_403_when_disabled_and_404_for_other_users(
    new_client: Callable[..., TestClient], owner: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = owner
    assert _summary(client, token, portfolio).status_code == 403
    assert _summary(client, token, portfolio).json()["error"]["code"] == "assistant_disabled"
    other = new_client()
    other_token = register_and_login(other, OTHER, PASSWORD_B)
    _enable(other, other_token)
    assert _summary(other, other_token, portfolio).status_code == 404


def test_summary_stub_returns_sourced_output_with_fixed_disclaimer(enabled_owner: tuple[TestClient, str], portfolio: str) -> None:
    client, token = enabled_owner
    response = _summary(client, token, portfolio)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["cached"] is False
    assert body["model"] == "stub"
    assert body["guard_status"] == "ok"
    assert body["disclaimer"] == DISCLAIMER
    assert body["output"]["statements"], body
    texts = [s["text"] for s in body["output"]["statements"]]
    # NAV = tiền 3000 + 50 XYZ + 20 ABC ở giá 120 = 11400, hiển thị theo kiểu Việt Nam.
    assert any("11.400,00" in t for t in texts), texts
    fact_ids = {f["id"] for f in body["output"]["facts"]}
    for statement in body["output"]["statements"]:
        assert statement["fact_ids"] and set(statement["fact_ids"]) <= fact_ids
    for fact in body["output"]["facts"]:
        assert {"id", "value", "unit", "source", "as_of"} <= set(fact)


def test_repeat_request_is_cached_and_does_not_consume_quota(enabled_owner: tuple[TestClient, str], portfolio: str,
                                                              world: Session) -> None:
    client, token = enabled_owner
    first = _summary(client, token, portfolio).json()
    second = _summary(client, token, portfolio).json()
    assert first["cached"] is False and second["cached"] is True
    assert first["id"] == second["id"]
    usage = client.get("/api/v1/assistant/usage").json()
    assert usage["used"] == 1 and usage["limit"] == 20 and usage["remaining"] == 19


def test_quota_is_429_after_limit_but_cache_still_serves(
    new_client: Callable[..., TestClient], owner: tuple[TestClient, str], portfolio: str
) -> None:  # noqa: ARG001 - owner tạo người dùng và danh mục
    client = new_client(ai_daily_limit=1)
    token = login_token(client)
    _enable(client, token)
    assert _summary(client, token, portfolio, {"as_of": AS_OF}).status_code == 200
    blocked = _summary(client, token, portfolio, {"as_of": "2026-11-10"})
    assert blocked.status_code == 429, blocked.text
    assert blocked.json()["error"]["code"] == "ai_quota_exceeded"
    again = _summary(client, token, portfolio, {"as_of": AS_OF})
    assert again.status_code == 200 and again.json()["cached"] is True


def login_token(client: TestClient) -> str:
    response = login(client, OWNER, PASSWORD_A, origin=TEST_ORIGIN)
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


class _ScriptedProvider:
    model = "scripted"

    def __init__(self, outputs: list[Any], stop_reason: str = "end_turn") -> None:
        self._outputs = list(outputs)
        self._stop = stop_reason
        self.calls = 0

    def generate(self, payload: dict[str, Any], *, note: str | None) -> ProviderResult:
        self.calls += 1
        output = self._outputs.pop(0) if len(self._outputs) > 1 else self._outputs[0]
        return ProviderResult(output=output, stop_reason=self._stop, model=self.model, input_tokens=5, output_tokens=7)


def _first_fact_id(client: TestClient, token: str, pid: str) -> str:
    body = _summary(client, token, pid, {"as_of": AS_OF}).json()
    return str(body["output"]["facts"][0]["id"])


def test_provider_outage_is_503_ai_unavailable(
    enabled_owner: tuple[TestClient, str], portfolio: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, token = enabled_owner

    class Down:
        model = "down"

        def generate(self, payload: dict[str, Any], *, note: str | None) -> ProviderResult:
            raise ProviderError("timeout")

    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: Down())
    response = _summary(client, token, portfolio, {"as_of": "2026-11-05"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_refusal_is_503_ai_unavailable(enabled_owner: tuple[TestClient, str], portfolio: str,
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    client, token = enabled_owner
    monkeypatch.setattr(assistant_service, "get_provider",
                        lambda settings: _ScriptedProvider([{"headline": "x"}], stop_reason="refusal"))
    response = _summary(client, token, portfolio, {"as_of": "2026-11-05"})
    assert response.status_code == 503 and response.json()["error"]["code"] == "ai_unavailable"


def test_schema_failure_retries_once_then_422_and_keeps_quota_spent(
    enabled_owner: tuple[TestClient, str], portfolio: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, token = enabled_owner
    provider = _ScriptedProvider([{"headline": "Thiếu trường", "extra": True}])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": "2026-11-05"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "ai_output_rejected"
    assert provider.calls == 2
    assert client.get("/api/v1/assistant/usage").json()["used"] == 1


def test_retry_recovers_when_second_output_is_valid(enabled_owner: tuple[TestClient, str], portfolio: str,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    client, token = enabled_owner
    good = {"headline": "Tóm tắt danh mục.", "statements": [], "data_gaps": []}
    provider = _ScriptedProvider([{"bad": 1}, good])
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: provider)
    response = _summary(client, token, portfolio, {"as_of": "2026-11-05"})
    assert response.status_code == 200, response.text
    assert provider.calls == 2


def test_recommendation_sentence_is_removed_and_marked_filtered(
    enabled_owner: tuple[TestClient, str], portfolio: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, token = enabled_owner
    fid = _first_fact_id(client, token, portfolio)
    output = {
        "headline": "Tóm tắt danh mục.",
        "statements": [
            {"text": "Nên mua thêm mã này.", "fact_ids": [fid]},
            {"text": "Số liệu được ghi nhận đầy đủ.", "fact_ids": []},
        ],
        "data_gaps": [],
    }
    monkeypatch.setattr(assistant_service, "get_provider", lambda settings: _ScriptedProvider([output]))
    response = _summary(client, token, portfolio, {"as_of": "2026-11-05"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["guard_status"] == "filtered"
    texts = [s["text"] for s in body["output"]["statements"]]
    assert texts == ["Số liệu được ghi nhận đầy đủ."]


def test_feedback_is_recorded_for_owner_only(
    new_client: Callable[..., TestClient], enabled_owner: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = enabled_owner
    summary = _summary(client, token, portfolio).json()
    ok = client.post("/api/v1/assistant/feedback", json={"summary_id": summary["id"], "rating": "up", "reason": "Dễ hiểu"},
                     headers=csrf_headers(token))
    assert ok.status_code == 201, ok.text
    assert ok.json() == {"summary_id": summary["id"], "rating": "up", "accepted": True}
    assert client.post("/api/v1/assistant/feedback", json={"summary_id": summary["id"], "rating": "up"}).status_code == 403
    assert client.post("/api/v1/assistant/feedback", json={"summary_id": "không-phải-uuid", "rating": "up"},
                       headers=csrf_headers(token)).status_code == 422
    assert client.post("/api/v1/assistant/feedback", json={"summary_id": summary["id"], "rating": "meh"},
                       headers=csrf_headers(token)).status_code == 422
    other = new_client()
    other_token = register_and_login(other, OTHER, PASSWORD_B)
    assert other.post("/api/v1/assistant/feedback", json={"summary_id": summary["id"], "rating": "down"},
                       headers=csrf_headers(other_token)).status_code == 404
    assert other.post("/api/v1/assistant/feedback", json={"summary_id": str(uuid.uuid4()), "rating": "down"},
                       headers=csrf_headers(other_token)).status_code == 404


def test_news_returns_only_held_symbols_allowed_sources_and_https(
    enabled_owner: tuple[TestClient, str], portfolio: str, world: Session
) -> None:
    client, token = enabled_owner
    published = datetime(2026, 11, 10, 8, 0, tzinfo=timezone.utc)
    rows = [
        ("fixture", "https://example.com/a", ["XYZ"], "Tin XYZ <b>đậm</b> https://x.test/z", "fixture-a"),
        ("fixture", "http://example.com/b", ["ABC"], "Tin ABC không https", "fixture-b"),
        ("other-source", "https://example.com/c", ["ABC"], "Nguồn lạ", "fixture-c"),
        ("fixture", "https://example.com/d", ["ZZZ"], "Mã không nắm giữ", "fixture-d"),
    ]
    for source, url, symbols, title, sha in rows:
        world.execute(text(
            "INSERT INTO news_items (source, source_url, published_at, title, body_excerpt, symbols, language,"
            " is_simulated, content_sha256) VALUES (:s, :u, :p, :t, 'Đoạn tóm tắt.', :sy, 'vi', true, :h)"
        ), {"s": source, "u": url, "p": published, "t": title, "sy": symbols, "h": sha.ljust(64, "0")})
    world.commit()
    response = client.get(f"/api/v1/portfolios/{portfolio}/assistant/news", params={"as_of": AS_OF})
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [i["title"] for i in items] == ["Tin XYZ đậm"]
    assert items[0]["source_url"] == "https://example.com/a"
    assert items[0]["is_simulated"] is True


def test_news_validates_days_and_is_disabled_by_default(owner: tuple[TestClient, str], portfolio: str) -> None:
    client, token = owner
    assert client.get(f"/api/v1/portfolios/{portfolio}/assistant/news").status_code == 403
    _enable(client, token)
    assert client.get(f"/api/v1/portfolios/{portfolio}/assistant/news", params={"days": 40}).status_code == 422


def test_summary_rejects_bad_as_of_and_period(enabled_owner: tuple[TestClient, str], portfolio: str) -> None:
    client, token = enabled_owner
    bad_date = _summary(client, token, portfolio, {"as_of": "11/11/2026"})
    assert bad_date.status_code == 422
    assert bad_date.json()["error"]["details"][0]["field"] == "as_of"
    bad_period = _summary(client, token, portfolio, {"period": "2Y"})
    assert bad_period.status_code == 422
    assert bad_period.json()["error"]["details"][0]["field"] == "period"


def test_anthropic_without_key_is_503(
    new_client: Callable[..., TestClient], owner: tuple[TestClient, str], portfolio: str
) -> None:
    client = new_client(ai_provider="anthropic", anthropic_api_key="")
    token = login_token(client)
    _enable(client, token)
    response = _summary(client, token, portfolio)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_unavailable"
