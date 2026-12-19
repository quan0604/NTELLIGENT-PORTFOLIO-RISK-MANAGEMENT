"""F15: chờ trạng thái cuối của báo cáo trong ca S04 của deploy/qa/security-v2.py.

Client giả lập lần lượt các trạng thái báo cáo (queued -> running -> done/failed)
để khóa hành vi chờ: chỉ trả về khi tới trạng thái cuối, failed thì giữ nguyên
error_code, hết hạn thì trả trạng thái cuối thấy được. Không cần Docker/DB.
"""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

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


def _make_valid_xlsx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
    return buf.getvalue()


class ScenarioClient:
    """Client giả lập theo người dùng (a, b, q, p, ...) cho các ca S01–S20 trong main()."""

    def __init__(self, label: str, handler) -> None:
        self.label = label
        self.csrf = f"csrf-{label}"
        self._handler = handler

    def call(self, method: str, path: str, body=None, *, headers=None, raw=None, content_type=None):
        return self._handler(self.label, method, path, body, headers=headers, raw=raw, content_type=content_type)


def _run_main_scenario(
    monkeypatch: pytest.MonkeyPatch,
    *,
    handler,
    worker_rc: int = 0,
    edge_waits: list[bool] | None = None,
    backend_waits: list[str] | None = None,
    s12_up_rc: int = 0,
    s12_restore_rc: int = 0,
    s12_restore_raises: Exception | None = None,
    s12_edge_raises_on_restore: Exception | None = None,
):
    module = _load_security_v2()
    module.CASES.clear()
    module.REPORT_WAIT_TIMEOUT_SECONDS = 0.05
    module.REPORT_WAIT_POLL_SECONDS = 0.005

    monkeypatch.setenv("QA_PASSWORD", "test-only-password")
    monkeypatch.setattr(module, "Client", lambda _base: ScenarioClient("anon", handler))
    real_wait_report = module.wait_report_terminal
    monkeypatch.setattr(
        module,
        "wait_report_terminal",
        lambda client, pf_id, jid: real_wait_report(
            client, pf_id, jid, timeout_seconds=0.05, poll_interval_seconds=0.005
        ),
    )

    user_seq = {"n": 0}

    def fake_new_user(_base: str, email: str):
        user_seq["n"] += 1
        if email.startswith("sec.a."):
            label = "a"
        elif email.startswith("sec.b."):
            label = "b"
        elif email.startswith("sec.p."):
            label = "p"
        elif email.startswith("sec.q."):
            label = "q"
        else:
            label = f"u{user_seq['n']}"
        c = ScenarioClient(label, handler)
        return c, c.csrf

    monkeypatch.setattr(module, "new_user", fake_new_user)
    monkeypatch.setattr(module, "setup_portfolio", lambda c: f"pf-{c.label}")

    edge_seq = list(edge_waits) if edge_waits is not None else [True, True]
    backend_seq = list(backend_waits) if backend_waits is not None else ["healthy", "healthy"]
    calls: dict[str, list] = {"compose": [], "run": [], "edge_waits": [], "backend_waits": []}

    def fake_wait_backend_healthy(timeout: float = 45.0) -> str:
        val = backend_seq.pop(0) if backend_seq else "healthy"
        calls["backend_waits"].append(val)
        return val

    def fake_wait_edge_healthy(_client, *, timeout_seconds: float = 45.0, poll_interval_seconds: float = 1.0) -> bool:
        if s12_edge_raises_on_restore is not None and len(calls["edge_waits"]) >= 1:
            calls["edge_waits"].append("raised")
            raise s12_edge_raises_on_restore
        val = edge_seq.pop(0) if edge_seq else True
        calls["edge_waits"].append(val)
        return val

    def fake_compose(*args: str) -> subprocess.CompletedProcess:
        calls["compose"].append(args)
        if args[:4] == ("exec", "-T", "worker", "python") and "build-reports" in args:
            return subprocess.CompletedProcess(args, worker_rc, stdout="", stderr="db down" if worker_rc else "")
        if args[:4] == ("up", "-d", "--no-deps", "backend"):
            if s12_restore_raises is not None:
                raise s12_restore_raises
            return subprocess.CompletedProcess(args, s12_restore_rc, stdout="", stderr="restore fail" if s12_restore_rc else "")
        if args[:2] == ("logs", "--no-color"):
            return subprocess.CompletedProcess(args, 0, stdout="ok line\n", stderr="")
        return subprocess.CompletedProcess(args, 0, stdout="1\n", stderr="")

    def fake_subprocess_run(cmd, **_kwargs) -> subprocess.CompletedProcess:
        calls["run"].append(list(cmd))
        if "up" in cmd and "backend" in cmd:
            return subprocess.CompletedProcess(cmd, s12_up_rc, stdout="", stderr="up fail" if s12_up_rc else "")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(module, "wait_backend_healthy", fake_wait_backend_healthy)
    monkeypatch.setattr(module, "wait_edge_healthy", fake_wait_edge_healthy)
    monkeypatch.setattr(module, "compose", fake_compose)
    monkeypatch.setattr(module.subprocess, "run", fake_subprocess_run)

    rc = module.main(["--base-url", "https://example.test", "--project", "qa-unit"])
    by_code = {item["code"]: item for item in module.CASES}
    return rc, by_code, calls


def _base_handler(
    *,
    report_polls: list[tuple[int, dict]] | None = None,
    file_bytes: bytes | None = None,
    s12_summary_503: tuple[int, dict] = (503, {"error": {"code": "ai_unavailable"}}),
    s12_summary_restored: tuple[int, dict] = (200, {"ok": True}),
    s12_raise: Exception | None = None,
    downloads: list[tuple[str, str]] | None = None,
):
    polls = list(report_polls or [(200, _job("done", file_sha256="abc"))])
    poll_idx = {"i": 0}
    past_s04 = {"done": False}
    xlsx = _make_valid_xlsx_bytes() if file_bytes is None else file_bytes

    def handler(label: str, method: str, path: str, body=None, **_kw):
        if method == "POST" and path == "/api/v1/auth/logout":
            past_s04["done"] = True
            return 200, {"body": {}, "headers": {}}
        if method == "POST" and path.endswith("/reports"):
            return 202, {"body": _job("queued"), "headers": {}}
        if method == "GET" and "/reports/job-1" in path and not path.endswith("/file"):
            idx = min(poll_idx["i"], len(polls) - 1)
            poll_idx["i"] += 1
            st, pl = polls[idx]
            return st, {"body": pl, "headers": {}}
        if method == "GET" and path.endswith("/reports/job-1/file"):
            if downloads is not None and not past_s04["done"]:
                downloads.append((label, path))
            if label == "a":
                return 200, {"body": xlsx, "headers": {}}
            return 404, {"body": {"error": {"code": "not_found"}}, "headers": {}}
        if method == "POST" and path.endswith("/assistant/summary") and label == "p":
            if body and body.get("as_of") == "2026-10-15":
                if s12_raise is not None:
                    raise s12_raise
                st, pl = s12_summary_503
                return st, {"body": pl, "headers": {}}
            st, pl = s12_summary_restored
            return st, {"body": pl, "headers": {}}
        if method == "GET" and path == "/api/v1/import-templates":
            return 200, {"body": {"items": []}, "headers": {}}
        if method == "POST" and path == "/api/v1/portfolios":
            if isinstance(body, dict) and len(str(body.get("name", ""))) > 1000:
                return 422, {"body": {"error": {"code": "validation_error"}}, "headers": {}}
            return 201, {"body": {"id": f"pf-new-{label}"}, "headers": {}}
        if method == "GET" and path == "/api/v1/admin/users":
            return 403, {"body": {"error": {"code": "forbidden"}}, "headers": {}}
        if method == "POST" and path == "/api/v1/paper-groups":
            return 201, {"body": {"id": "g-1", "portfolio_id": "pf-g-owner", "join_code": "JOIN1"}, "headers": {}}
        if method == "POST" and path == "/api/v1/paper-groups/join":
            return 200, {"body": {"portfolio_id": "pf-g-member"}, "headers": {}}
        if method == "GET" and path.endswith("/risk"):
            return (200 if label == "a" else 404), {"body": {}, "headers": {}}
        if method == "POST" and path.endswith("/transactions"):
            return 201, {"body": {}, "headers": {}}
        if method == "GET" and path == "/api/v1/portfolios":
            return 200, {"body": {"items": []}, "headers": {}}
        return 200, {"body": {"items": []}, "headers": {}}

    return handler


def test_s04_fails_when_worker_once_exits_nonzero_even_if_background_completes_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    downloads: list[tuple[str, str]] = []
    handler = _base_handler(
        report_polls=[(200, _job("running")), (200, _job("done", file_sha256="abc"))],
        downloads=downloads,
    )
    rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=3)
    s04 = cases["S04 report-download"]
    assert s04["pass"] is False
    assert "worker_rc=3" in s04["note"]
    assert "status=done" in s04["note"]
    assert "worker_rc=3" in str(s04["actual"])
    assert downloads == []
    assert rc != 0


def test_s04_passes_when_worker_succeeds_and_owner_downloads_valid_xlsx(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    downloads: list[tuple[str, str]] = []
    handler = _base_handler(
        report_polls=[(404, {"error": {"code": "not_found"}}), (200, _job("running")), (200, _job("done"))],
        downloads=downloads,
    )
    _rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=0)
    s04 = cases["S04 report-download"]
    assert s04["pass"] is True
    assert s04["actual"] == "404/200"
    assert [who for who, _p in downloads] == ["b", "a"]


def test_s04_fails_when_owner_receives_invalid_xlsx(monkeypatch: pytest.MonkeyPatch) -> None:
    handler = _base_handler(report_polls=[(200, _job("done"))], file_bytes=b"not-a-valid-xlsx")
    _rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=0)
    s04 = cases["S04 report-download"]
    assert s04["pass"] is False


def test_s04_fails_on_failed_timeout_and_persistent_503(monkeypatch: pytest.MonkeyPatch) -> None:
    for polls, expected_status, expected_code in (
        ([(200, _job("failed", error_code="report_build_failed"))], "failed", "report_build_failed"),
        ([(200, _job("running"))], "running", ""),
        ([(503, {"error": {"code": "service_unavailable"}})], "", "service_unavailable"),
    ):
        downloads: list[tuple[str, str]] = []
        handler = _base_handler(report_polls=polls, downloads=downloads)
        _rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=0)
        s04 = cases["S04 report-download"]
        assert s04["pass"] is False
        assert downloads == []
        if expected_status:
            assert f"status={expected_status}" in s04["note"]
        if expected_code:
            assert expected_code in s04["note"]


def test_s12_fails_when_edge_wait_false_on_fault_phase_and_still_restores(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = _base_handler()
    rc, cases, calls = _run_main_scenario(monkeypatch, handler=handler, edge_waits=[False, True])
    s12 = cases["S12 provider-503"]
    assert s12["pass"] is False
    assert ("up", "-d", "--no-deps", "backend") in calls["compose"]
    assert calls["edge_waits"] == [False, True]
    assert rc != 0


def test_s12_fails_when_edge_wait_false_on_restore_phase(monkeypatch: pytest.MonkeyPatch) -> None:
    handler = _base_handler()
    rc, cases, calls = _run_main_scenario(monkeypatch, handler=handler, edge_waits=[True, False])
    s12 = cases["S12 provider-503"]
    assert s12["pass"] is False
    assert ("up", "-d", "--no-deps", "backend") in calls["compose"]
    assert calls["edge_waits"] == [True, False]
    assert rc != 0


def test_s12_fails_when_compose_up_or_restore_returns_nonzero(monkeypatch: pytest.MonkeyPatch) -> None:
    for up_rc, restore_rc in ((1, 0), (0, 2)):
        handler = _base_handler()
        _rc, cases, calls = _run_main_scenario(
            monkeypatch, handler=handler, s12_up_rc=up_rc, s12_restore_rc=restore_rc
        )
        assert cases["S12 provider-503"]["pass"] is False
        assert ("up", "-d", "--no-deps", "backend") in calls["compose"]


def test_s12_does_not_mask_primary_error_when_cleanup_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    handler = _base_handler(s12_raise=RuntimeError("primary-boom"))
    with pytest.raises(RuntimeError, match="primary-boom"):
        _run_main_scenario(
            monkeypatch,
            handler=handler,
            s12_restore_raises=RuntimeError("cleanup-boom"),
            s12_edge_raises_on_restore=RuntimeError("edge-cleanup-boom"),
        )


def test_s12_passes_when_both_waits_and_restores_succeed(monkeypatch: pytest.MonkeyPatch) -> None:
    handler = _base_handler()
    _rc, cases, calls = _run_main_scenario(
        monkeypatch, handler=handler, edge_waits=[True, True], backend_waits=["healthy", "healthy"]
    )
    assert cases["S12 provider-503"]["pass"] is True
    assert ("up", "-d", "--no-deps", "backend") in calls["compose"]


def test_s04_sanitizes_secret_like_error_code(monkeypatch: pytest.MonkeyPatch) -> None:
    handler = _base_handler(report_polls=[(200, _job("failed", error_code="secret token sk-ant-xyz"))])
    _rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=0)
    s04 = cases["S04 report-download"]
    assert s04["pass"] is False
    assert "sk-ant-xyz" not in s04["note"]
    assert "error_code=redacted" in s04["note"]


def test_s12_fails_when_backend_unhealthy_on_fault_or_restore(monkeypatch: pytest.MonkeyPatch) -> None:
    for backend_waits in (["unhealthy", "healthy"], ["healthy", "unhealthy"]):
        handler = _base_handler()
        _rc, cases, calls = _run_main_scenario(monkeypatch, handler=handler, backend_waits=backend_waits)
        assert cases["S12 provider-503"]["pass"] is False
        assert ("up", "-d", "--no-deps", "backend") in calls["compose"]


# Canary tổng hợp dạng khóa: khớp biểu thức định dạng cũ nhưng KHÔNG phải mã lỗi của hợp đồng.
S04_CANARY = "sk-ant-qa-canary-123"
# Giá trị không nhận diện (hợp lệ cú pháp, dài, sai kiểu) phải thay bằng nhãn cố định.
S04_UNRECOGNIZED = (
    S04_CANARY,
    "syntactically_valid_but_unknown",
    "K" * 5000,
    12345,
    1.5,
    True,
    {"code": S04_CANARY},
    [S04_CANARY],
    object(),
)


def test_safe_error_code_keeps_only_codes_known_to_the_contract() -> None:
    module = _load_security_v2()
    for code in ("report_build_failed", "service_unavailable", "validation_error", "not_found"):
        assert module.safe_error_code(code) == code
    assert module.safe_error_code(" validation_error ") == "validation_error"
    assert module.safe_error_code(None) == ""
    assert module.safe_error_code("") == ""


def test_safe_error_code_fails_closed_for_unrecognized_values() -> None:
    module = _load_security_v2()
    for value in S04_UNRECOGNIZED:
        result = module.safe_error_code(value)
        assert result == "redacted", (value, result)
        assert S04_CANARY not in result


@pytest.mark.parametrize("bad_value", S04_UNRECOGNIZED, ids=lambda value: type(value).__name__)
def test_s04_never_reflects_unrecognized_error_code_in_actual_note_or_output(
    monkeypatch: pytest.MonkeyPatch, bad_value, capsys: pytest.CaptureFixture[str]
) -> None:
    handler = _base_handler(report_polls=[(200, _job("failed", error_code=bad_value))])
    rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=0)
    captured = capsys.readouterr()
    s04 = cases["S04 report-download"]
    result_json = json.dumps(cases, ensure_ascii=False)
    assert s04["pass"] is False
    assert rc != 0
    assert "error_code=redacted" in str(s04["actual"])
    assert "error_code=redacted" in s04["note"]
    for label, text in (
        ("actual", str(s04["actual"])),
        ("note", s04["note"]),
        ("stdout", captured.out),
        ("stderr", captured.err),
        ("json", result_json),
    ):
        assert S04_CANARY not in text, label


def test_s04_keeps_known_error_code(monkeypatch: pytest.MonkeyPatch) -> None:
    handler = _base_handler(report_polls=[(200, _job("failed", error_code="report_build_failed"))])
    _rc, cases, _calls = _run_main_scenario(monkeypatch, handler=handler, worker_rc=0)
    s04 = cases["S04 report-download"]
    assert s04["pass"] is False
    assert "error_code=report_build_failed" in str(s04["actual"])
    assert "error_code=report_build_failed" in s04["note"]
