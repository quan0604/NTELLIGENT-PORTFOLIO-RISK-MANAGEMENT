"""Harness nguồn giá giả lập T18 (T17-IMP-2, mục 8).

- Transport giả: đúng body từng ký tự theo kịch bản, kiểm yêu cầu, ghi nhật ký, không lộ khóa.
- Điểm vào app.testing.stub_app từ chối khởi động khi thiếu cờ hoặc khóa không bắt đầu bằng stub-.
- Sản phẩm app.main không nạp mô-đun kiểm thử.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.testing.stub_provider import SCENARIO_BODIES, StubTransport

BACKEND = Path(__file__).resolve().parents[1]
API_KEY = "stub-unit-test-key-khong-phai-khoa-that"
EXPECTED_BODIES = {
    "P-01": b'{"status":"ok","meta":{"symbol":"AAPL"},"values":[{"datetime":"2026-10-02","close":"128.91"},{"datetime":"2026-10-06","close":"123.33"}]}',
    "P-02": b'{"status":"error","code":400,"message":"T18 simulated provider error"}',
    "P-03": b'{"status":"ok","meta":{"symbol":"AAPL"},"values":[{"datetime":"2026-10-02","close":"128.91"},{"datetime":"2026-10-05","close":"120.33"},{"datetime":"2026-10-06","close":"123.33"}]}',
}
VALID_URL = (
    "https://api.twelvedata.com/time_series?symbol=AAPL&exchange=NASDAQ&interval=1day"
    "&start_date=2026-10-02&end_date=2026-10-06&adjust=none&order=asc"
)
HEADERS = {"Authorization": f"apikey {API_KEY}", "Accept": "application/json"}


def _scenario(tmp_path: Path, content: str | None) -> Path:
    path = tmp_path / "scenario"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    return path


def _transport(tmp_path: Path, scenario: str | None) -> StubTransport:
    return StubTransport(
        scenario_path=_scenario(tmp_path, scenario), log_path=tmp_path / "requests.jsonl"
    )


@pytest.mark.parametrize("scenario", sorted(EXPECTED_BODIES))
def test_scenario_bodies_are_exact(tmp_path: Path, scenario: str) -> None:
    transport = _transport(tmp_path, scenario)
    response = transport(VALID_URL, headers=HEADERS, timeout=1.0)

    assert response.status_code == 200
    assert response.body == EXPECTED_BODIES[scenario]
    assert response.body == SCENARIO_BODIES[scenario].encode("utf-8")
    assert response.headers["Content-Type"] == "application/json"


def test_missing_scenario_is_500_stub_no_scenario(tmp_path: Path) -> None:
    response = _transport(tmp_path, None)(VALID_URL, headers=HEADERS, timeout=1.0)
    assert response.status_code == 500
    assert json.loads(response.body)["code"] == "stub_no_scenario"


def test_unknown_scenario_is_500_stub_no_scenario(tmp_path: Path) -> None:
    response = _transport(tmp_path, "P-99")(VALID_URL, headers=HEADERS, timeout=1.0)
    assert response.status_code == 500
    assert json.loads(response.body)["code"] == "stub_no_scenario"


@pytest.mark.parametrize(
    "url, headers",
    [
        (VALID_URL.replace("/time_series", "/quote"), HEADERS),
        (VALID_URL.replace("symbol=AAPL", "symbol=MSFT"), HEADERS),
        (VALID_URL.replace("start_date=2026-10-02", "start_date=2026-10-01"), HEADERS),
        (VALID_URL.replace("end_date=2026-10-06", "end_date=2026-10-07"), HEADERS),
        (VALID_URL, {"Authorization": "Bearer khong-phai-apikey"}),
        (VALID_URL, {"Authorization": "apikey khoa-that-khong-bat-dau-stub"}),
        (VALID_URL, {}),
    ],
)
def test_unexpected_request_is_500_and_rejected(
    tmp_path: Path, url: str, headers: dict[str, str]
) -> None:
    response = _transport(tmp_path, "P-01")(url, headers=headers, timeout=1.0)
    assert response.status_code == 500
    assert json.loads(response.body)["code"] == "stub_unexpected_request"


def test_log_has_one_line_per_call_with_expected_fields_and_no_key(tmp_path: Path) -> None:
    transport = _transport(tmp_path, "P-01")
    transport(VALID_URL, headers=HEADERS, timeout=1.0)
    transport(VALID_URL, headers=HEADERS, timeout=1.0)
    transport(VALID_URL, headers=HEADERS, timeout=1.0)

    log_path = tmp_path / "requests.jsonl"
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    for index, line in enumerate(lines, start=1):
        record = json.loads(line)
        assert record["sequence"] == index
        assert record["timestamp"].endswith("Z")
        assert record["symbol"] == "AAPL"
        assert record["start_date"] == "2026-10-02"
        assert record["end_date"] == "2026-10-06"
        assert record["scenario"] == "P-01"
        assert record["status"] == 200
        assert "time_series" in record["url"]
    text = log_path.read_text(encoding="utf-8")
    assert API_KEY not in text
    assert "apikey" not in text.lower()


def _run_stub_app(env_overrides: dict[str, str]) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("IPRM_PROVIDER_STUB")}
    env.pop("TWELVE_DATA_API_KEY", None)
    env["PYTHONPATH"] = str(BACKEND)
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-c", "import app.testing.stub_app"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )


def test_stub_app_refuses_without_flag() -> None:
    result = _run_stub_app({"TWELVE_DATA_API_KEY": "stub-hop-le"})
    assert result.returncode != 0
    assert "Từ chối khởi động" in result.stderr
    assert "IPRM_PROVIDER_STUB" in result.stderr


def test_stub_app_refuses_non_stub_key() -> None:
    result = _run_stub_app(
        {"IPRM_PROVIDER_STUB": "t18", "TWELVE_DATA_API_KEY": "khoa-that-khong-duoc-dung"}
    )
    assert result.returncode != 0
    assert "Từ chối khởi động" in result.stderr
    assert "stub-" in result.stderr
    assert "khoa-that-khong-duoc-dung" not in result.stderr


def test_stub_app_starts_with_flag_and_stub_key() -> None:
    result = _run_stub_app({"IPRM_PROVIDER_STUB": "t18", "TWELVE_DATA_API_KEY": "stub-hop-le"})
    assert result.returncode == 0, result.stderr


def test_stub_app_overrides_provider_hooks() -> None:
    script = (
        "import app.testing.stub_app as stub_app\n"
        "from app.api.v1.admin import provider_hooks\n"
        "print('overridden=' + str(provider_hooks in stub_app.app.dependency_overrides))\n"
        "print('entrypoint=' + str(stub_app.app.title))\n"
    )
    env = {key: value for key, value in os.environ.items() if not key.startswith("IPRM_PROVIDER_STUB")}
    env.update({"IPRM_PROVIDER_STUB": "t18", "TWELVE_DATA_API_KEY": "stub-hop-le", "PYTHONPATH": str(BACKEND), "PYTHONIOENCODING": "utf-8"})
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "overridden=True" in result.stdout


def test_product_app_does_not_import_stub_module() -> None:
    script = (
        "import sys\n"
        "import app.main\n"
        "print('stub_loaded=' + str('app.testing.stub_app' in sys.modules))\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND)
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "stub_loaded=False" in result.stdout
