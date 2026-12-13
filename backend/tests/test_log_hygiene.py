"""Log và đầu ra không lộ bí mật khi có lỗi (QA-202, H1 và H4).

Bí mật giả dùng trong test (không phải bí mật thật): chuỗi hash có marker, email tài khoản bị lỗi, mật khẩu,
mã phiên, CSRF token, SECRET_KEY, mật khẩu DB. Khẳng định: không có các chuỗi này trong log, stdout, stderr, và
không có "Traceback" khi xảy ra lỗi DB hoặc lỗi không lường trước.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import logging
import os
import re
import signal
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

from app.cli import main as cli_main
from app.core.config import Settings, get_settings
from app.db import session as db_session_module
from app.main import create_app
from app.services import audit as audit_service
from app.services import auth as auth_service
from app.services import portfolio as portfolio_service
from tests.conftest import PASSWORD_A, PG_URL, TEST_ORIGIN, TEST_SECRET
from tests.helpers import login, register
from tests.uvicorn_driver import CLOSED_DB_URL, DRIVER_SECRET, LEAK_EMAIL, LEAK_MARKER

UVICORN_READY_TIMEOUT_SECONDS = 60.0
UVICORN_REQUEST_TIMEOUT_SECONDS = 20.0
_DB_URL_RE = re.compile(r"postgresql(?:\+\w+)?://[^\s\"']+")

BACKEND_DIR = Path(__file__).resolve().parents[1]
DB_PASSWORD = "mat-khau-db-khong-duoc-lo"
CLOSED_URL = f"postgresql+psycopg://iprm:{DB_PASSWORD}@127.0.0.1:1/iprm"
LEAK_HASH = "$argon2id$v=19$m=65536,t=3,p=4$SALT$" + LEAK_MARKER


def _db_error(message: str = "") -> DataError:
    """DataError giả với chuỗi bí mật trong message và trong params."""
    return DataError(
        f"INSERT INTO users (email, password_hash) VALUES (%(email)s, %(password_hash)s) {message}",
        {"email": LEAK_EMAIL, "password_hash": LEAK_HASH},
        Exception(f"DETAIL: Key (email)=({LEAK_EMAIL}) {LEAK_HASH}"),
    )


def _forbidden_fragments() -> list[str]:
    return [LEAK_MARKER, LEAK_HASH, LEAK_EMAIL, "$argon2", "Traceback", PASSWORD_A, TEST_SECRET, DB_PASSWORD]


def _assert_clean(text_blob: str, extra: list[str] | None = None) -> None:
    for fragment in _forbidden_fragments() + (extra or []):
        assert fragment not in text_blob, f"log/đầu ra chứa chuỗi bị cấm: {fragment[:12]}..."


def _plain_client(url: str = CLOSED_URL) -> TestClient:
    """Ứng dụng thật, không cần PostgreSQL: engine tạo lười nên không kết nối tới khi chưa có truy vấn."""
    app = create_app()
    settings = Settings(
        _env_file=None,
        secret_key=TEST_SECRET,
        database_url=url,
        cookie_secure=True,
        allowed_origins=TEST_ORIGIN,
    )
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


def _register_body(email: str) -> dict[str, str]:
    return {"email": email, "password": PASSWORD_A}


# ---------------------------------------------------------------- H1(a): engine không ghi tham số


def test_engine_is_created_with_hide_parameters(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    real_create_engine = db_session_module.create_engine

    def spy(url: str, **kwargs: Any) -> Any:
        captured.update(kwargs)
        return real_create_engine(url, **kwargs)

    monkeypatch.setattr(db_session_module, "create_engine", spy)
    engine = db_session_module.make_engine(CLOSED_URL)
    try:
        assert captured.get("hide_parameters") is True
        assert captured["echo"] is False
        assert captured["pool_timeout"] == 10  # giữ cấu hình QA-102
    finally:
        engine.dispose()


@pytest.mark.postgres
def test_real_statement_error_does_not_show_parameters() -> None:
    """Lỗi thật của SQLAlchemy không được kèm [parameters: ...] có giá trị bí mật.

    Dùng lỗi chia cho 0 vì thông điệp của nó không lặp lại tham số. Lỗi kiểu dữ liệu thì PostgreSQL tự
    lặp giá trị sai trong thông điệp, đó là nội dung của PostgreSQL chứ không phải phần SQLAlchemy thêm vào.
    """
    assert PG_URL is not None
    engine = db_session_module.make_engine(PG_URL)
    try:
        with pytest.raises(DataError) as info, engine.connect() as conn:
            conn.execute(text("select 1 / :zero, cast(:mark as text)"), {"zero": 0, "mark": LEAK_MARKER})
        message = str(info.value)
        assert LEAK_MARKER not in message
        assert "[parameters:" not in message
        assert "SQL parameters hidden" in message
    finally:
        engine.dispose()


# ---------------------------------------------------------------- H1(b): lỗi không được ném lại ra ngoài


def _raise_db_error(*_args: object, **_kwargs: object) -> None:
    raise _db_error()


def test_unexpected_error_is_answered_500_and_not_reraised(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lỗi không lường trước phải thành phản hồi 500, không được ném lại ra ngoài app (QA-202)."""
    monkeypatch.setattr(auth_service, "register_user", _raise_db_error)
    app = _plain_client().app
    client = TestClient(app, base_url="https://testserver", raise_server_exceptions=True)  # type: ignore[arg-type]
    response = client.post("/api/v1/auth/register", json=_register_body(LEAK_EMAIL), headers={"Origin": TEST_ORIGIN})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"


def test_forced_db_error_500_shape_and_logs_hide_secrets(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(auth_service, "register_user", _raise_db_error)
    caplog.set_level(logging.DEBUG)
    response = _plain_client().post(
        "/api/v1/auth/register", json=_register_body(LEAK_EMAIL), headers={"Origin": TEST_ORIGIN}
    )
    assert response.status_code == 500
    body = response.json()["error"]
    assert set(body) == {"code", "message", "details", "request_id"}
    assert body["code"] == "internal_error"
    assert body["details"] == []
    assert response.headers["X-Request-ID"] == body["request_id"]

    captured = capfd.readouterr()
    logged = caplog.text + "\n".join(r.getMessage() for r in caplog.records)
    _assert_clean(logged + captured.out + captured.err)


@pytest.mark.postgres
def test_integrity_error_on_non_email_constraint_returns_500_without_detail(
    new_client: Callable[..., TestClient],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Nhánh 'ném lại' của đăng ký: ràng buộc không phải email. Phải 500 gọn, không lộ email hay DETAIL.

    Ràng buộc giả được gắn vào bước ghi audit, bên trong khối try của register_user, nên đi đúng nhánh ném lại.
    Cần PostgreSQL để việc đọc email trùng chạy thật trước khi tới bước ghi audit.
    """
    detail = f"DETAIL: Key (email)=({LEAK_EMAIL}) already exists."

    class FakeOrig(Exception):
        diag = SimpleNamespace(constraint_name="ck_khac_khong_phai_email")

    def conflict(*_a: object, **_k: object) -> None:
        raise IntegrityError("INSERT INTO audit_logs ...", {"email": LEAK_EMAIL}, FakeOrig(detail))

    monkeypatch.setattr(audit_service, "record", conflict)
    caplog.set_level(logging.DEBUG)
    email = f"tich-hop-{uuid.uuid4().hex[:8]}@example.com"

    response = new_client().post(
        "/api/v1/auth/register", json={"email": email, "password": PASSWORD_A}, headers={"Origin": TEST_ORIGIN}
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert email not in response.text
    captured = capfd.readouterr()
    logged = caplog.text + "\n".join(r.getMessage() for r in caplog.records)
    _assert_clean(logged + captured.out + captured.err, extra=[email, "DETAIL", "ck_khac_khong_phai_email"])


# ---------------------------------------------------------------- H1: uvicorn thật không in traceback


def _free_port() -> int:
    """Cổng trống do hệ điều hành cấp (bind cổng 0). Không dùng cổng cố định như 8000."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _stop_process(proc: subprocess.Popen[bytes]) -> None:
    """Dừng tiến trình uvicorn và cây con của nó, kể cả khi test đã lỗi hoặc hết giờ (QA vòng 4, K4).

    Đóng stdin trước: driver tự thoát khi gặp EOF. Nếu chưa thoát thì terminate và chờ 5 giây.
    Vẫn còn sống thì giết cả cây: taskkill /T trên Windows, killpg trên POSIX (nhờ start_new_session).
    """
    if proc.stdin is not None:
        with contextlib.suppress(OSError):
            proc.stdin.close()
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
        return
    except subprocess.TimeoutExpired:
        pass
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            capture_output=True,
            timeout=10,
            check=False,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    proc.wait(timeout=5)


def _run_uvicorn_case(mode: str, tmp_path: Path) -> tuple[int, str, str, str]:
    """Chạy tests.uvicorn_driver, gọi đăng ký, trả (mã HTTP, thân phản hồi, stdout, stderr)."""
    port = _free_port()
    out_file = tmp_path / "uvicorn_out.txt"
    err_file = tmp_path / "uvicorn_err.txt"
    with out_file.open("wb") as out, err_file.open("wb") as err:
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "tests.uvicorn_driver", mode, str(port)],
                cwd=BACKEND_DIR,
                stdin=subprocess.PIPE,
                stdout=out,
                stderr=err,
                start_new_session=sys.platform != "win32",
            )
        except OSError as exc:
            pytest.skip(f"Môi trường không cho chạy tiến trình con: {type(exc).__name__}")
        try:
            status, body = _wait_and_register(port, proc, err_file, out_file)
        finally:
            _stop_process(proc)
    return status, body, out_file.read_text(encoding="utf-8", errors="replace"), err_file.read_text(
        encoding="utf-8", errors="replace"
    )


def _sanitize_diagnostic_text(raw: str, limit: int = 800) -> str:
    """Khử URL chứa thông tin xác thực và mọi chuỗi bí mật trước khi đưa vào thông báo lỗi."""
    cleaned = _DB_URL_RE.sub("[REDACTED_DB_URL]", raw)
    for fragment in [*_forbidden_fragments(), DRIVER_SECRET, CLOSED_DB_URL]:
        if fragment and fragment != "Traceback":
            cleaned = cleaned.replace(fragment, "[REDACTED]")
    cleaned = cleaned.strip()
    if not cleaned:
        return "(trống)"
    if len(cleaned) > limit:
        return "...\n" + cleaned[-limit:]
    return cleaned


def _read_sanitized_stream(path: Path | None) -> tuple[int, str]:
    if path is None or not path.exists():
        return 0, "(không có tệp)"
    raw = path.read_text(encoding="utf-8", errors="replace")
    return path.stat().st_size, _sanitize_diagnostic_text(raw)


def _format_uvicorn_diagnostic(
    stage: str,
    elapsed: float,
    timeout: float,
    proc: subprocess.Popen[bytes],
    out_file: Path | None,
    err_file: Path,
) -> str:
    code = proc.poll()
    proc_state = f"exited({code})" if code is not None else f"running(pid={proc.pid})"
    out_size, out_tail = _read_sanitized_stream(out_file)
    err_size, err_tail = _read_sanitized_stream(err_file)
    return (
        f"uvicorn lỗi ở giai đoạn {stage} "
        f"(elapsed={elapsed:.1f}s/{timeout:.0f}s, process={proc_state})\n"
        f"stdout ({out_size}B): {out_tail}\n"
        f"stderr ({err_size}B): {err_tail}"
    )


def _wait_and_register(
    port: int,
    proc: subprocess.Popen[bytes],
    err_file: Path,
    out_file: Path | None = None,
) -> tuple[int, str]:
    started_at = time.monotonic()
    timeout = UVICORN_READY_TIMEOUT_SECONDS
    deadline = started_at + timeout
    conn: http.client.HTTPConnection | None = None
    try:
        while True:
            if proc.poll() is not None:
                pytest.fail(
                    _format_uvicorn_diagnostic(
                        "early_exit", time.monotonic() - started_at, timeout, proc, out_file, err_file
                    )
                )
            candidate = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                candidate.request("GET", "/api/v1/health", headers={"Connection": "keep-alive"})
                resp = candidate.getresponse()
                resp.read()
                if resp.status == 200:
                    conn = candidate
                    break
                candidate.close()
            except (OSError, http.client.HTTPException):
                candidate.close()
            now = time.monotonic()
            if now > deadline:
                pytest.fail(
                    _format_uvicorn_diagnostic(
                        "readiness_timeout", now - started_at, timeout, proc, out_file, err_file
                    )
                )
            time.sleep(0.2)

        conn.timeout = UVICORN_REQUEST_TIMEOUT_SECONDS
        if conn.sock is not None:
            conn.sock.settimeout(UVICORN_REQUEST_TIMEOUT_SECONDS)
        conn.request(
            "POST",
            "/api/v1/auth/register",
            body=json.dumps(_register_body(LEAK_EMAIL)).encode("utf-8"),
            headers={
                "Origin": TEST_ORIGIN,
                "Content-Type": "application/json",
                "Connection": "close",
            },
        )
        reg_resp = conn.getresponse()
        return reg_resp.status, reg_resp.read().decode("utf-8")
    finally:
        if conn is not None:
            with contextlib.suppress(OSError, http.client.HTTPException):
                conn.close()


@pytest.mark.parametrize("mode", ["forced", "db_outage"])
def test_uvicorn_prints_no_traceback_and_no_secret_on_db_error(mode: str, tmp_path: Path) -> None:
    status, body, out, err = _run_uvicorn_case(mode, tmp_path)
    assert status == 500, body
    assert json.loads(body)["error"]["code"] == "internal_error"
    assert "Traceback" not in err, err[-2000:]
    assert "Exception in ASGI application" not in err
    _assert_clean(out + err)


def test_uvicorn_readiness_timeout_sanitizes_diagnostics_and_stops_child(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys.modules[__name__], "UVICORN_READY_TIMEOUT_SECONDS", 0.4)
    out_file = tmp_path / "out.txt"
    err_file = tmp_path / "err.txt"
    secret_url = "postgresql+psycopg://iprm:super-secret-pass@127.0.0.1:5439/iprm"
    script = (
        "import sys, time; "
        f"sys.stderr.write('err {LEAK_MARKER} {DRIVER_SECRET} {secret_url}\\n'); "
        "sys.stderr.flush(); "
        "time.sleep(30)"
    )
    with out_file.open("wb") as out, err_file.open("wb") as err:
        proc = subprocess.Popen(
            [sys.executable, "-c", script],
            stdin=subprocess.PIPE,
            stdout=out,
            stderr=err,
            start_new_session=sys.platform != "win32",
        )
        try:
            with pytest.raises(pytest.fail.Exception) as exc_info:
                _wait_and_register(_free_port(), proc, err_file, out_file)
        finally:
            _stop_process(proc)
    msg = str(exc_info.value)
    assert "readiness_timeout" in msg
    assert "[REDACTED]" in msg
    assert "[REDACTED_DB_URL]" in msg
    assert LEAK_MARKER not in msg
    assert DRIVER_SECRET not in msg
    assert "super-secret-pass" not in msg
    assert proc.poll() is not None


def test_uvicorn_early_exit_sanitizes_diagnostics(tmp_path: Path) -> None:
    out_file = tmp_path / "out.txt"
    err_file = tmp_path / "err.txt"
    script = (
        "import sys; "
        f"sys.stderr.write('boom {LEAK_EMAIL} {DB_PASSWORD}\\n'); "
        "sys.stderr.flush(); "
        "sys.exit(2)"
    )
    with out_file.open("wb") as out, err_file.open("wb") as err:
        proc = subprocess.Popen(
            [sys.executable, "-c", script],
            stdin=subprocess.PIPE,
            stdout=out,
            stderr=err,
            start_new_session=sys.platform != "win32",
        )
        try:
            with pytest.raises(pytest.fail.Exception) as exc_info:
                _wait_and_register(_free_port(), proc, err_file, out_file)
        finally:
            _stop_process(proc)
    msg = str(exc_info.value)
    assert "early_exit" in msg
    assert "exited(2)" in msg
    assert "[REDACTED]" in msg
    assert LEAK_EMAIL not in msg
    assert DB_PASSWORD not in msg
    assert proc.poll() is not None


# ---------------------------------------------------------------- H1(c): CLI không in lỗi DB thô


def test_cli_create_admin_database_error_exits_without_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD_A)
    monkeypatch.setattr(
        "app.cli.get_settings",
        lambda: Settings(_env_file=None, secret_key=TEST_SECRET, database_url=CLOSED_URL, cookie_secure=True),
    )
    code = cli_main(["create-admin", "--email", "quan-tri@example.com"])
    captured = capsys.readouterr()
    assert code == 3
    assert "Traceback" not in captured.err
    _assert_clean(captured.out + captured.err)


# ---------------------------------------------------------------- H4: quét log tổng hợp (PostgreSQL)


@pytest.mark.postgres
def test_full_error_sweep_logs_and_output_hide_all_secrets(
    new_client: Callable[..., TestClient],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Chạy đủ loại lỗi: 401, 403, 404, 409, 422, 429, 500 cưỡng bức, DB không tới được. Log và đầu ra phải sạch."""
    caplog.set_level(logging.DEBUG)
    victim = f"nan-nhan-{uuid.uuid4().hex[:8]}@example.com"
    other = f"khac-{uuid.uuid4().hex[:8]}@example.com"
    client = new_client()
    seen_bodies: list[str] = []

    def record(response: Any) -> Any:
        # Chỉ gom thân phản hồi lỗi. Phản hồi 201/200 có email của chính người dùng là dữ liệu hợp lệ.
        if response.status_code >= 400:
            seen_bodies.append(response.text)
        return response

    record(register(client, victim, PASSWORD_A, origin=TEST_ORIGIN))  # 201
    record(register(client, victim, PASSWORD_A, origin=TEST_ORIGIN))  # 409
    record(register(client, other, PASSWORD_A, origin="https://trang-la.example.com"))  # 403
    record(register(client, "khong-phai-email", "ngan", origin=TEST_ORIGIN))  # 422
    for _ in range(6):
        record(login(new_client(), victim, "sai-mat-khau-thu-nghiem", origin=TEST_ORIGIN))  # 401 rồi 429
    record(login(new_client(), victim, PASSWORD_A, origin=TEST_ORIGIN))  # 429 khi đang khóa

    logged_in = new_client()
    assert register(logged_in, other, PASSWORD_A, origin=TEST_ORIGIN).status_code == 201
    response = login(logged_in, other, PASSWORD_A, origin=TEST_ORIGIN)
    assert response.status_code == 200
    csrf = response.json()["csrf_token"]
    session_token = logged_in.cookies.get("ipr_session")
    assert session_token

    record(new_client().get("/api/v1/auth/me"))  # 401
    record(logged_in.get(f"/api/v1/portfolios/{uuid.uuid4()}"))  # 404
    record(logged_in.post("/api/v1/portfolios", json={"name": "Danh mục thử"}))  # 403 thiếu CSRF

    def leak_on_create(*_a: object, **_k: object) -> None:
        raise _db_error(f"-- nguoi_dung={other}")

    monkeypatch.setattr(portfolio_service, "create_portfolio", leak_on_create)
    record(logged_in.post("/api/v1/portfolios", json={"name": "Danh mục lỗi"}, headers={"X-CSRF-Token": csrf}))  # 500

    outage = _plain_client(url=CLOSED_URL)
    record(outage.post("/api/v1/auth/register", json=_register_body(victim), headers={"Origin": TEST_ORIGIN}))  # 500

    captured = capfd.readouterr()
    logged = caplog.text + "\n".join(r.getMessage() for r in caplog.records)
    everything = logged + captured.out + captured.err + "\n".join(seen_bodies)
    _assert_clean(
        everything,
        extra=[victim, other, session_token, csrf, "Danh mục lỗi"],
    )
    assert "Traceback" not in everything
    assert "mat-khau-db-khong-duoc-lo" not in everything
