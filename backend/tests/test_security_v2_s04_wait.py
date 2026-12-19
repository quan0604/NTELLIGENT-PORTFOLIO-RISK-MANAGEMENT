"""F15: chờ trạng thái cuối của báo cáo trong ca S04 của deploy/qa/security-v2.py.

Client giả lập lần lượt các trạng thái báo cáo (queued -> running -> done/failed)
để khóa hành vi chờ: chỉ trả về khi tới trạng thái cuối, failed thì giữ nguyên
error_code, hết hạn thì trả trạng thái cuối thấy được. Không cần Docker/DB.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

# Nạp security-v2.py từ checkout: không ghi bytecode vào deploy/qa/__pycache__.
sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[2]
SECURITY_V2 = REPO / "deploy" / "qa" / "security-v2.py"


def _load_security_v2() -> ModuleType:
    spec = importlib.util.spec_from_file_location("security_v2_under_test", SECURITY_V2)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # security-v2.py dùng dataclass: module phải có trong sys.modules trước khi exec.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FakeClient:
    """Trả các phản hồi GET theo kịch bản; kịch bản hết thì lặp phản hồi cuối."""

    def __init__(self, statuses: list[tuple[int, dict]]) -> None:
        self._responses = statuses
        self.calls: list[tuple[str, str]] = []

    def call(self, method: str, path: str, body=None):
        self.calls.append((method, path))
        index = min(len(self.calls) - 1, len(self._responses) - 1)
        http_status, payload = self._responses[index]
        return http_status, {"body": payload, "headers": {}}


def _job(status: str, **extra) -> dict:
    return {"id": "job-1", "portfolio_id": "pf-1", "status": status, **extra}


def test_wait_report_terminal_returns_done_after_worker_claims_job() -> None:
    # Worker nền nhận job trước: queued -> running (đang dựng) -> done mới được tải.
    module = _load_security_v2()
    client = FakeClient([(200, _job("queued")), (200, _job("running")), (200, _job("done", file_sha256="abc"))])
    status, body = module.wait_report_terminal(client, "pf-1", "job-1", timeout_seconds=5, poll_interval_seconds=0.01)
    assert status == "done"
    assert body["file_sha256"] == "abc"
    assert all(path == "/api/v1/portfolios/pf-1/reports/job-1" for _method, path in client.calls)
    assert len(client.calls) == 3


def test_wait_report_terminal_returns_failed_with_error_code() -> None:
    module = _load_security_v2()
    client = FakeClient([(200, _job("running")), (200, _job("failed", error_code="report_build_failed"))])
    status, body = module.wait_report_terminal(client, "pf-1", "job-1", timeout_seconds=5, poll_interval_seconds=0.01)
    assert status == "failed"
    assert body["error_code"] == "report_build_failed"
    assert len(client.calls) == 2


def test_wait_report_terminal_timeout_returns_last_seen_status() -> None:
    module = _load_security_v2()
    client = FakeClient([(200, _job("running"))])
    status, _body = module.wait_report_terminal(client, "pf-1", "job-1", timeout_seconds=0.05, poll_interval_seconds=0.01)
    assert status == "running"
    assert len(client.calls) >= 2


def test_wait_report_terminal_keeps_polling_through_transient_error_body() -> None:
    module = _load_security_v2()
    client = FakeClient(
        [(404, {"error": {"code": "not_found"}}), (200, _job("queued")), (200, _job("done"))]
    )
    status, _body = module.wait_report_terminal(client, "pf-1", "job-1", timeout_seconds=5, poll_interval_seconds=0.01)
    assert status == "done"
    assert len(client.calls) == 3


def test_wait_edge_healthy_retries_through_502_window() -> None:
    # Sau recreate backend: biên 502 một lúc dù container đã healthy; chờ tới 200.
    module = _load_security_v2()
    client = FakeClient([(502, {}), (502, {}), (200, {"status": "ok"})])
    assert module.wait_edge_healthy(client, timeout_seconds=5, poll_interval_seconds=0.01) is True
    assert [path for _method, path in client.calls] == ["/api/v1/health"] * 3


def test_wait_edge_healthy_returns_false_on_timeout() -> None:
    module = _load_security_v2()
    client = FakeClient([(502, {})])
    assert module.wait_edge_healthy(client, timeout_seconds=0.05, poll_interval_seconds=0.01) is False
    assert len(client.calls) >= 2
