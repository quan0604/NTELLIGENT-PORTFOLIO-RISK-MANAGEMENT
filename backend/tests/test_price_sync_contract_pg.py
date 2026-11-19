"""T11-2 trên PostgreSQL, phần đối chiếu hợp đồng: 13 ví dụ admin của docs/hop-dong/mau/dinh-gia.json qua route thật,
đồng thời (một lượt running tại một thời điểm), ràng buộc chỉ mục unique từng phần, rò rỉ khóa và /prices/status.

Transport của nhà cung cấp là bản mô phỏng (không gọi mạng). Khóa Twelve Data là giá trị giả.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.v1.admin import provider_hooks
from app.db.models import AuditLog, PriceHistory, PriceSyncRun
from app.services.price_sync import ProviderHooks
from tests.helpers import csrf_headers
from tests.test_price_sync_pg import (  # noqa: F401 - fixture sync_env và helper dùng lại
    COMPLETE_AAPL,
    ONE_WINDOW,
    POST_PATH,
    RUNS_PATH,
    TEST_API_KEY,
    SimulatedTwelveData,
    get_runs,
    run_rows,
    sync_env,
    use_provider,
    without_key,
)

pytestmark = pytest.mark.postgres

MAU = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "mau" / "dinh-gia.json"
ADMIN_POST = "adminStartPriceSync"
ADMIN_GET = "adminListPriceSyncRuns"


def _examples() -> dict[str, dict[str, Any]]:
    data = json.loads(MAU.read_text(encoding="utf-8"))
    return {e["name"]: e for e in data["examples"] if e["operationId"] in (ADMIN_POST, ADMIN_GET)}


EXAMPLES = _examples()


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _at(env: dict[str, Any], iso: str) -> None:
    env["clock"].now = _dt(iso)


def _post(env: dict[str, Any], body: Any) -> Any:
    """POST không tiến đồng hồ, để started_at khớp đúng ví dụ mẫu."""
    return env["client"].post(POST_PATH, json=body, headers=csrf_headers(env["csrf"]))


def _without_request_id(error_body: dict[str, Any]) -> dict[str, Any]:
    error = dict(error_body["error"])
    error.pop("request_id", None)
    return {"error": error}


def _seed_run(env: dict[str, Any], item: dict[str, Any]) -> None:
    env["db"].add(
        PriceSyncRun(
            id=uuid.UUID(item["id"]),
            trigger=item["trigger"],
            source=item["source"],
            status=item["status"],
            started_at=_dt(item["started_at"]),
            finished_at=_dt(item["finished_at"]) if item["finished_at"] else None,
            requested_start=date.fromisoformat(item["requested_start"]) if item["requested_start"] else None,
            requested_end=date.fromisoformat(item["requested_end"]) if item["requested_end"] else None,
            symbols_requested=item["symbols_requested"],
            records_upserted=item["records_upserted"],
            records_rejected=item["records_rejected"],
            missing=item["missing"],
            last_error=item["last_error"],
            triggered_by=None,
        )
    )
    env["db"].commit()


# ----------------------------------------------------------------- 13 ví dụ qua route thật
def _accepted_running(env: dict[str, Any], ex: dict[str, Any]) -> None:
    _at(env, "2026-10-15T22:10:00Z")
    use_provider(env, {})
    response = _post(env, ex["request"])
    assert response.status_code == 202
    body = response.json()
    assert set(body) == set(ex["response"])
    assert {k: v for k, v in body.items() if k != "id"} == {k: v for k, v in ex["response"].items() if k != "id"}


def _accepted_default(env: dict[str, Any], ex: dict[str, Any]) -> None:
    _at(env, "2026-10-16T22:10:00Z")
    use_provider(env, {})
    response = _post(env, ex["request"])
    assert response.status_code == 202
    body = response.json()
    assert {k: v for k, v in body.items() if k != "id"} == {k: v for k, v in ex["response"].items() if k != "id"}


def _error_case(env: dict[str, Any], ex: dict[str, Any]) -> None:
    _at(env, "2026-10-15T22:10:00Z")
    response = _post(env, ex.get("request", {}))
    assert response.status_code == ex["status"]
    assert _without_request_id(response.json()) == _without_request_id(ex["response"])


def _conflict(env: dict[str, Any], ex: dict[str, Any]) -> None:
    _at(env, "2026-10-15T22:10:00Z")
    _seed_run(
        env,
        {
            "id": str(uuid.uuid4()),
            "trigger": "manual_api",
            "source": "twelvedata",
            "status": "running",
            "started_at": "2026-10-15T22:05:00Z",
            "finished_at": None,
            "requested_start": "2026-09-01",
            "requested_end": "2026-10-15",
            "symbols_requested": 1,
            "records_upserted": 0,
            "records_rejected": 0,
            "missing": [],
            "last_error": None,
        },
    )
    response = _post(env, ex["request"])
    assert response.status_code == 409
    assert _without_request_id(response.json()) == _without_request_id(ex["response"])


def _not_configured(env: dict[str, Any], ex: dict[str, Any]) -> None:
    _at(env, "2026-10-15T22:10:00Z")
    without_key(env)
    response = _post(env, ex["request"])
    assert response.status_code == 503
    assert _without_request_id(response.json()) == _without_request_id(ex["response"])
    assert run_rows(env["db"]) == []


def _history(env: dict[str, Any], ex: dict[str, Any]) -> None:
    for item in ex["response"]["items"]:
        _seed_run(env, item)
    response = get_runs(env)
    assert response.status_code == 200
    assert response.json() == ex["response"]


def _limit_too_big(env: dict[str, Any], ex: dict[str, Any]) -> None:
    response = env["client"].get(RUNS_PATH, params={"limit": 101})
    assert response.status_code == 422
    assert _without_request_id(response.json()) == _without_request_id(ex["response"])


def _stale_marked(env: dict[str, Any], ex: dict[str, Any]) -> None:
    """Lượt treo từ 13/10 22:00 UTC; yêu cầu mới lúc 15/10 22:10 UTC đánh dấu nó failed, rồi lượt mới được chấp nhận."""
    stuck = ex["response"]["items"][0]
    # Ví dụ mẫu ghi trạng thái sau khi đã đánh dấu failed; trước yêu cầu mới, lượt đó vẫn là running.
    _seed_run(env, {**stuck, "status": "running", "finished_at": None, "last_error": None})
    _at(env, "2026-10-15T22:10:00Z")
    use_provider(env, {})
    response = _post(env, {"symbols": ["SPY"], "start": "2026-10-13", "end": "2026-10-13"})
    assert response.status_code == 202
    listed = {item["id"]: item for item in get_runs(env).json()["items"]}
    assert listed[stuck["id"]] == stuck


HANDLERS: dict[str, Callable[[dict[str, Any], dict[str, Any]], None]] = {
    "Chạy đồng bộ: đã nhận, đang chạy": _accepted_running,
    "Chạy đồng bộ: thân rỗng, khoảng mặc định": _accepted_default,
    "Chạy đồng bộ: chỉ có start, thiếu end": _error_case,
    "Chạy đồng bộ: đang có một lần chạy": _conflict,
    "Chạy đồng bộ: chưa cấu hình khóa nhà cung cấp": _not_configured,
    "Chạy đồng bộ: 51 mã vượt giới hạn": _error_case,
    "Chạy đồng bộ: ngày kết thúc sau hôm nay": _error_case,
    "Chạy đồng bộ: mã trùng": _error_case,
    "Chạy đồng bộ: mã không có trong danh mục": _error_case,
    "Chạy đồng bộ: ngày không phải phiên XNYS": _error_case,
    "Chạy đồng bộ: khóa API trong thân": _error_case,
    "Lịch sử đồng bộ: có lần đang chạy, lần partial và lần failed": _history,
    "Lịch sử đồng bộ: limit vượt 100": _limit_too_big,
    "Lịch sử đồng bộ: lần treo được đánh dấu failed": _stale_marked,
}


def test_there_are_fourteen_admin_examples_and_each_has_a_handler() -> None:
    assert len(EXAMPLES) == 14
    assert set(EXAMPLES) == set(HANDLERS)


@pytest.mark.parametrize("name", sorted(HANDLERS))
def test_admin_example_matches_the_real_route(name: str, sync_env: dict[str, Any]) -> None:
    HANDLERS[name](sync_env, EXAMPLES[name])


# ----------------------------------------------------------------- đồng thời trên PostgreSQL
class GatedTransport:
    """Chặn nhà cung cấp cho đến khi test cho phép. Lúc này lượt đã ở trạng thái running và đã commit."""

    def __init__(self, inner: SimulatedTwelveData) -> None:
        self.inner = inner
        self.entered = threading.Event()
        self.gate = threading.Event()

    def __call__(self, url: str, *, headers: Any, timeout: float) -> Any:
        self.entered.set()
        self.gate.wait(20)
        return self.inner(url, headers=headers, timeout=timeout)


def test_two_posts_at_once_give_one_202_and_one_409_and_one_running_row(sync_env: dict[str, Any]) -> None:
    env = sync_env  # đồng hồ mặc định của bộ test (START) đủ muộn để ONE_WINDOW không nằm trong tương lai
    gated = GatedTransport(SimulatedTwelveData({"AAPL": COMPLETE_AAPL}))
    env["app"].dependency_overrides[provider_hooks] = lambda: ProviderHooks(
        transport=gated, sleeper=lambda _seconds: None
    )
    results: dict[str, Any] = {}
    first = threading.Thread(target=lambda: results.__setitem__("first", _post(env, ONE_WINDOW)))
    first.start()
    assert gated.entered.wait(20), "lượt đầu chưa vào tác vụ nền"

    second = _post(env, ONE_WINDOW)
    running = env["db"].scalar(select(func.count()).select_from(PriceSyncRun).where(PriceSyncRun.status == "running"))
    assert running == 1

    gated.gate.set()
    first.join(30)
    assert not first.is_alive()
    assert results["first"].status_code == 202
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "sync_already_running"
    rows = run_rows(env["db"])
    assert len(rows) == 1
    assert rows[0].status != "running"


def test_database_refuses_a_second_running_row(db_session: Any) -> None:
    """Chỉ mục unique từng phần (0004): dòng running thứ hai bị từ chối ngay ở CSDL."""

    def running() -> PriceSyncRun:
        return PriceSyncRun(
            trigger="manual_api",
            source="twelvedata",
            status="running",
            started_at=_dt("2026-10-15T22:10:00Z"),
            finished_at=None,
            symbols_requested=1,
            missing=[],
        )

    db_session.add(running())
    db_session.commit()
    db_session.add(running())
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    assert db_session.scalar(select(func.count()).select_from(PriceSyncRun)) == 1


# ----------------------------------------------------------------- bí mật không lộ ra ngoài
def test_api_key_never_appears_in_responses_logs_audit_or_rows(sync_env: dict[str, Any], caplog: Any) -> None:
    caplog.set_level(logging.DEBUG)
    env = sync_env
    texts: list[str] = []

    use_provider(env, {"AAPL": COMPLETE_AAPL})
    ok = _post(env, ONE_WINDOW)
    texts.append(ok.text)

    use_provider(env, {"AAPL": b"khong phai json"})
    failed = _post(env, ONE_WINDOW)
    texts.append(failed.text)

    texts.append(get_runs(env).text)
    texts.append(caplog.text)
    for log in env["db"].scalars(select(AuditLog)).all():
        texts.append(json_text(log))
    for row in env["db"].scalars(select(PriceSyncRun)).all():
        texts.append(json_text(row))

    for text_value in texts:
        assert TEST_API_KEY not in text_value

    actions = {log.action for log in env["db"].scalars(select(AuditLog)).all()}
    assert {"price_sync.started", "price_sync.finished"} <= actions


def json_text(obj: Any) -> str:
    columns = obj.__table__.columns
    return str({column.name: str(getattr(obj, column.name)) for column in columns})


# ----------------------------------------------------------------- /prices/status sau khi đồng bộ
def test_prices_status_changes_after_a_successful_sync(sync_env: dict[str, Any]) -> None:
    env = sync_env
    before = env["client"].get("/api/v1/prices/status").json()
    assert before["latest_session_date"] is None
    assert before["last_sync"] is None

    use_provider(env, {"AAPL": COMPLETE_AAPL})
    assert _post(env, ONE_WINDOW).status_code == 202

    after = env["client"].get("/api/v1/prices/status").json()
    newest = env["db"].scalar(select(func.max(PriceHistory.session_date)))
    assert after["latest_session_date"] == newest.isoformat()
    assert after["latest_session_date"] != before["latest_session_date"]
    assert after["last_sync"] is not None
    assert after["last_sync"]["status"] == "success"
