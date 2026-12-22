"""Hành vi của deploy/qa/e1-e9-api.ps1 khi QA_PASSWORD thiếu/rỗng/khoảng trắng.

Dùng HTTP stub cục bộ, không chạm stack thật. Không in mật khẩu; chỉ so SHA-256/độ dài.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "deploy" / "qa" / "e1-e9-api.ps1"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")


class _StubHandler(BaseHTTPRequestHandler):
    events: list[dict] = []
    lock = threading.Lock()

    def log_message(self, *args: object) -> None:
        pass

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _record(self, method: str, body: bytes = b"") -> dict:
        event: dict[str, object] = {"method": method, "path": self.path}
        if body:
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {}
            if isinstance(payload, dict):
                value = str(payload.get("password") or "")
                event["password_len"] = len(value)
                event["password_sha256"] = hashlib.sha256(value.encode("utf-8")).hexdigest()
                event["email_domain"] = str(payload.get("email", "")).rsplit("@", 1)[-1]
        with self.lock:
            self.events.append(event)
        return event

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def do_GET(self) -> None:  # noqa: N802
        self._record("GET")
        if self.path.startswith("/api/v1/exchanges"):
            self._send(200, {"items": [{"id": "x"}]})
        else:
            self._send(200, {"items": []})

    def do_POST(self) -> None:  # noqa: N802
        self._record("POST", self._read_body())
        if self.path == "/api/v1/auth/register":
            self._send(201, {"id": "u1"})
        elif self.path == "/api/v1/auth/login":
            self._send(200, {"csrf_token": "csrf-stub"})
        elif self.path == "/api/v1/portfolios":
            self._send(201, {"id": "pf-stub"})
        elif self.path.endswith("/reports"):
            self._send(202, {"id": "r1"})
        elif self.path == "/api/v1/paper-groups":
            self._send(201, {"id": "g1"})
        else:
            self._send(201, {"ok": True})

    def do_PATCH(self) -> None:  # noqa: N802
        self._record("PATCH", self._read_body())
        self._send(200, {"ok": True})


@pytest.fixture()
def stub_server() -> ThreadingHTTPServer:
    _StubHandler.events = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _run_script(server: ThreadingHTTPServer, label: str, env_password: str | None) -> subprocess.CompletedProcess[str]:
    assert POWERSHELL is not None
    env = dict(os.environ)
    env.pop("QA_PASSWORD", None)
    if env_password is not None:
        env["QA_PASSWORD"] = env_password
    port = server.server_address[1]
    return subprocess.run(
        [
            POWERSHELL,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-BaseUrl",
            f"http://127.0.0.1:{port}",
            "-Email",
            f"e1e9-{label}@example.com",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=180,
        check=False,
    )


def test_script_has_utf8_bom_for_windows_powershell() -> None:
    assert SCRIPT.read_bytes().startswith(b"\xef\xbb\xbf")


@pytest.mark.skipif(POWERSHELL is None, reason="Cần PowerShell để chạy deploy/qa/e1-e9-api.ps1")
def test_valid_qa_password_is_sent_and_not_printed(stub_server: ThreadingHTTPServer) -> None:
    value = "Stub" + "-QA-Pass-" + "1!"
    result = _run_script(stub_server, "valid", value)
    combined = (result.stdout or "") + (result.stderr or "")
    assert result.returncode == 0, combined
    assert value not in combined
    assert "12 PASS, 0 FAIL" in combined
    events = list(_StubHandler.events)
    login = next(event for event in events if event["path"] == "/api/v1/auth/login")
    register = next(event for event in events if event["path"] == "/api/v1/auth/register")
    expected_sha = hashlib.sha256(value.encode("utf-8")).hexdigest()
    assert login["password_len"] == len(value)
    assert login["password_sha256"] == expected_sha
    assert register["password_sha256"] == expected_sha


@pytest.mark.skipif(POWERSHELL is None, reason="Cần PowerShell để chạy deploy/qa/e1-e9-api.ps1")
@pytest.mark.parametrize(
    ("label", "password"),
    [
        ("missing", None),
        ("empty", ""),
        ("spaces", "   "),
        ("whitespace", " \t \r\n "),
    ],
)
def test_missing_or_blank_qa_password_fails_before_http(
    stub_server: ThreadingHTTPServer, label: str, password: str | None
) -> None:
    result = _run_script(stub_server, label, password)
    combined = (result.stdout or "") + (result.stderr or "")
    assert result.returncode != 0
    assert "QA_PASSWORD" in combined
    assert "No HTTP request was sent" in combined
    assert _StubHandler.events == []
    if password and password.strip():
        assert password not in combined
