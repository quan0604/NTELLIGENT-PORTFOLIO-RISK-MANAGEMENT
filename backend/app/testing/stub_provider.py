"""Transport giả lập cho nhà cung cấp giá Twelve Data, chỉ dùng trong kiểm thử T18.

Đặc tả (T17-IMP-2, mục 8):

- Chọn kịch bản bằng tệp ``/stub/scenario`` (nội dung ``P-01``, ``P-02`` hoặc ``P-03``), đọc Ở MỖI LỜI GỌI.
  Thiếu tệp hoặc kịch bản lạ: HTTP 500, mã ``stub_no_scenario``, có ghi log.
- Mỗi lời gọi phải đúng ``GET /time_series``, ``symbol=AAPL``, ``start_date=2026-10-02``,
  ``end_date=2026-10-06`` và header ``Authorization`` bắt đầu bằng ``apikey stub-``. Sai bất kỳ điểm nào:
  HTTP 500, mã ``stub_unexpected_request``, có ghi log.
- Mỗi lời gọi ghi một dòng JSON vào ``/stub/requests.jsonl`` (đổi bằng ``IPRM_PROVIDER_STUB_LOG``) gồm số thứ
  tự, thời điểm UTC, URL đã che khóa, symbol, start_date, end_date, kịch bản và trạng thái trả.
- Transport không mở socket. Khóa API không bao giờ xuất hiện trong nhật ký, log hay phản hồi.

Mô-đun này chỉ được nạp bởi ``app.testing.stub_app``.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import parse_qs, urlsplit

try:  # Có trên Linux (container). Test trên Windows chạy một tiến trình nên không cần khóa tệp.
    import fcntl
except ImportError:  # pragma: no cover - chỉ Windows
    fcntl = None  # type: ignore[assignment]

from app.market_data.twelvedata import HttpResponse

DEFAULT_SCENARIO_PATH = "/stub/scenario"
DEFAULT_LOG_PATH = "/stub/requests.jsonl"

EXPECTED_PATH = "/time_series"
EXPECTED_SYMBOL = "AAPL"
EXPECTED_START_DATE = "2026-10-02"
EXPECTED_END_DATE = "2026-10-06"
API_KEY_PREFIX = "stub-"

# Ba body cố định, đúng từng ký tự theo hợp đồng harness. Không đọc thân từ tệp kịch bản.
SCENARIO_BODIES: dict[str, str] = {
    "P-01": (
        '{"status":"ok","meta":{"symbol":"AAPL"},"values":['
        '{"datetime":"2026-10-02","close":"128.91"},'
        '{"datetime":"2026-10-06","close":"123.33"}]}'
    ),
    "P-02": '{"status":"error","code":400,"message":"T18 simulated provider error"}',
    "P-03": (
        '{"status":"ok","meta":{"symbol":"AAPL"},"values":['
        '{"datetime":"2026-10-02","close":"128.91"},'
        '{"datetime":"2026-10-05","close":"120.33"},'
        '{"datetime":"2026-10-06","close":"123.33"}]}'
    ),
}

JSON_CONTENT_TYPE = "application/json"

# Mỗi lời gọi giữ một khoảng ngắn để lượt đồng bộ kéo dài đủ cho kiểm thử hai yêu cầu POST đồng thời
# (mục 7: đúng một 202 và một 409). Không ảnh hưởng nội dung phản hồi hay nhật ký.
STUB_DELAY_SECONDS = 0.25


def no_sleep(_seconds: float) -> None:
    """Sleeper không ngủ cho harness: adapter không được làm chậm lượt kiểm thử."""
    return None


def _error_response(code: str, message: str) -> HttpResponse:
    body = json.dumps(
        {"status": "error", "code": code, "message": message}, ensure_ascii=False
    ).encode("utf-8")
    return HttpResponse(status_code=500, body=body, headers={"Content-Type": JSON_CONTENT_TYPE})


def _single(query: Mapping[str, list[str]], name: str) -> str | None:
    values = query.get(name)
    if not values:
        return None
    return values[0]


def _redact(url: str, *, api_key: str) -> str:
    """Che khóa trong URL (adapter hiện gửi khóa qua header, nhưng vẫn che để chắc chắn)."""
    if not api_key:
        return url
    return url.replace(api_key, "***")


def _utc_now_text() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class StubTransport:
    """Transport giả lập đọc kịch bản mỗi lần gọi và ghi nhật ký một dòng mỗi lần gọi."""

    def __init__(
        self,
        *,
        scenario_path: str | os.PathLike[str] | None = None,
        log_path: str | os.PathLike[str] | None = None,
    ) -> None:
        self.scenario_path = Path(scenario_path or os.getenv("IPRM_PROVIDER_STUB_SCENARIO") or DEFAULT_SCENARIO_PATH)
        self.log_path = Path(log_path or os.getenv("IPRM_PROVIDER_STUB_LOG") or DEFAULT_LOG_PATH)
        self._lock = threading.Lock()

    # -- kịch bản ---------------------------------------------------------
    def _read_scenario(self) -> str | None:
        try:
            text = self.scenario_path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            return None
        return text or None

    # -- nhật ký ----------------------------------------------------------
    def _write_log(
        self,
        *,
        url: str,
        api_key: str,
        symbol: str | None,
        start_date: str | None,
        end_date: str | None,
        scenario: str | None,
        status_code: int,
    ) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        # Image chạy 2 worker: khóa tệp để số thứ tự và dòng nhật ký không đan xen giữa các tiến trình.
        with self.log_path.open("a+", encoding="utf-8") as handle:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                handle.seek(0)
                sequence = sum(1 for _line in handle) + 1
                line = {
                    "sequence": sequence,
                    "timestamp": _utc_now_text(),
                    "url": _redact(url, api_key=api_key),
                    "symbol": symbol,
                    "start_date": start_date,
                    "end_date": end_date,
                    "scenario": scenario,
                    "status": status_code,
                }
                handle.seek(0, os.SEEK_END)
                handle.write(json.dumps(line, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            finally:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    # -- điểm vào transport ----------------------------------------------
    def __call__(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: float,
    ) -> HttpResponse:
        del timeout  # Không dùng: transport không mở socket và không chờ.
        parsed = urlsplit(url)
        query = parse_qs(parsed.query, keep_blank_values=True)
        symbol = _single(query, "symbol")
        start_date = _single(query, "start_date")
        end_date = _single(query, "end_date")
        authorization = headers.get("Authorization") or headers.get("authorization") or ""
        header_key = authorization[len("apikey ") :] if authorization.lower().startswith("apikey ") else ""
        api_key = header_key if header_key.startswith(API_KEY_PREFIX) else ""

        with self._lock:
            scenario = self._read_scenario()
            response = self._respond(
                parsed_path=parsed.path,
                authorization=authorization,
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                scenario=scenario,
            )
            self._write_log(
                url=url,
                api_key=header_key,
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                scenario=scenario,
                status_code=response.status_code,
            )
        time.sleep(STUB_DELAY_SECONDS)
        return response

    def _respond(
        self,
        *,
        parsed_path: str,
        authorization: str,
        symbol: str | None,
        start_date: str | None,
        end_date: str | None,
        scenario: str | None,
    ) -> HttpResponse:
        # Kiểm yêu cầu trước: sai đường dẫn, tham số hoặc khóa thì không trả kịch bản.
        if parsed_path != EXPECTED_PATH:
            return _error_response("stub_unexpected_request", "Đường dẫn không phải /time_series.")
        if symbol != EXPECTED_SYMBOL:
            return _error_response("stub_unexpected_request", "symbol không phải AAPL.")
        if start_date != EXPECTED_START_DATE:
            return _error_response("stub_unexpected_request", "start_date không phải 2026-10-02.")
        if end_date != EXPECTED_END_DATE:
            return _error_response("stub_unexpected_request", "end_date không phải 2026-10-06.")
        if not authorization.lower().startswith("apikey "):
            return _error_response("stub_unexpected_request", "Thiếu header Authorization dạng apikey.")
        if not authorization[len("apikey ") :].startswith(API_KEY_PREFIX):
            return _error_response("stub_unexpected_request", "Khóa giả phải bắt đầu bằng 'stub-'.")
        if scenario not in SCENARIO_BODIES:
            return _error_response("stub_no_scenario", "Thiếu tệp /stub/scenario hoặc kịch bản không hợp lệ.")
        return HttpResponse(
            status_code=200,
            body=SCENARIO_BODIES[scenario].encode("utf-8"),
            headers={"Content-Type": JSON_CONTENT_TYPE},
        )


__all__ = [
    "DEFAULT_LOG_PATH",
    "DEFAULT_SCENARIO_PATH",
    "SCENARIO_BODIES",
    "StubTransport",
    "no_sleep",
]
