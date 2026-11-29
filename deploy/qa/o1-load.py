#!/usr/bin/env python3
"""O-1 · đo tải POST /assistant/summary trên stack đã healthy, tách kiểm quota khỏi mẫu tải.

Chỉ dùng thư viện chuẩn. TLS kiểm chuỗi + tên máy (SSL_CERT_FILE trỏ chứng chỉ edge của stack).
Không in mật khẩu/cookie. Dữ liệu thử tạo qua HTTP thật (đăng ký, bật trợ lý, danh mục USD mua AAPL theo mẫu demo).

Hai phần tách biệt:
  L (tải):   N lần POST CÙNG as_of -> lần đầu gọi thật, các lần sau trúng cache (không tốn quota). Đếm theo HTTP status,
             đo thời gian (ms) cho các phản hồi 2xx. Không trông đợi 429 ở phần này.
  Q (quota): dùng as_of KHÁC nhau để mỗi lần là một lượt gọi thật (facts_sha256 khác) -> chạy tới khi gặp 429
             ai_quota_exceeded; đếm số 2xx trước 429. Tách khỏi mẫu tải.

In một JSON tổng kết ra stdout và (tùy chọn) ghi --out. Thoát khác 0 nếu phần L có 5xx (đặc biệt 502).

  SSL_CERT_FILE=cert.pem QA_PASSWORD=... python o1-load.py --base-url https://localhost:18443 --count 400
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import ssl
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

AS_OF = "2026-10-15"
DEMO_DEPOSIT = {"type": "deposit", "trade_date": "2026-10-13", "amount": "1000.00"}
DEMO_BUY = {"type": "buy", "trade_date": "2026-10-14", "symbol": "AAPL", "quantity": "5", "price": "100.00", "fee": "2.00"}


class Client:
    def __init__(self, base_url: str) -> None:
        self.base = base_url.rstrip("/")
        self.jar = http.cookiejar.CookieJar()
        context = ssl.create_default_context()
        # Giữ kiểm chuỗi + tên máy. Nếu có chứng chỉ edge của stack, nạp làm CA (O1_CA_PEM hoặc SSL_CERT_FILE).
        ca = os.environ.get("O1_CA_PEM") or os.environ.get("SSL_CERT_FILE")
        if ca:
            context.load_verify_locations(cafile=ca)
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=context)
        )
        self.csrf: str | None = None

    def call(self, method: str, path: str, body: Any = None) -> tuple[int, Any, float]:
        headers = {"Origin": self.base, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method != "GET" and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        started = time.perf_counter()
        try:
            with self.opener.open(request, timeout=60) as response:
                raw, status = response.read(), response.status
        except urllib.error.HTTPError as error:
            raw, status = error.read(), error.code
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        payload = json.loads(raw.decode("utf-8")) if raw else None
        return status, payload, elapsed_ms

    def ok(self, method: str, path: str, body: Any = None, *, expect: int = 200) -> Any:
        status, payload, _ = self.call(method, path, body)
        if status != expect:
            raise SystemExit(f"HTTP {status} cho {method} {path}: {str(payload)[:300]}")
        return payload


def _password() -> str:
    value = os.environ.get("QA_PASSWORD", "")
    if not value:
        raise SystemExit("Thiếu biến môi trường QA_PASSWORD.")
    return value


def setup(base: str, email: str) -> tuple[Client, str]:
    password = _password()
    client = Client(base)
    status, payload, _ = client.call("POST", "/api/v1/auth/register", {"email": email, "password": password})
    if status not in (201, 409):
        raise SystemExit(f"HTTP {status} đăng ký: {str(payload)[:300]}")
    login = client.ok("POST", "/api/v1/auth/login", {"email": email, "password": password})
    client.csrf = str(login["csrf_token"])
    client.ok("PATCH", "/api/v1/profile", {"assistant_enabled": True})
    portfolio = client.ok("POST", "/api/v1/portfolios", {"name": "O-1 tải", "base_currency": "USD"}, expect=201)
    pid = str(portfolio["id"])
    for body in (DEMO_DEPOSIT, DEMO_BUY):
        client.ok("POST", f"/api/v1/portfolios/{pid}/transactions", body, expect=201)
    return client, pid


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[index]


def _tally(counter: dict[int, int], status: int) -> None:
    counter[status] = counter.get(status, 0) + 1


def part_load(client: Client, pid: str, count: int, as_of: str) -> dict[str, Any]:
    path = f"/api/v1/portfolios/{pid}/assistant/summary"
    statuses: dict[int, int] = {}
    latencies: list[float] = []
    first_errors: list[dict[str, Any]] = []
    for index in range(count):
        status, payload, elapsed = client.call("POST", path, {"as_of": as_of, "period": "ALL"})
        _tally(statuses, status)
        if 200 <= status < 300:
            latencies.append(elapsed)
        elif status >= 500 and len(first_errors) < 5:
            first_errors.append({"i": index, "status": status, "body": str(payload)[:200]})
    return {
        "requests": count,
        "statuses": {str(k): v for k, v in sorted(statuses.items())},
        "latency_ms_2xx": {
            "count": len(latencies),
            "min": round(min(latencies), 2) if latencies else None,
            "median": round(statistics.median(latencies), 2) if latencies else None,
            "p95": round(_percentile(latencies, 95), 2),
            "max": round(max(latencies), 2) if latencies else None,
        },
        "server_errors_sample": first_errors,
        "any_5xx": any(500 <= s < 600 for s in statuses),
    }


def part_quota(client: Client, pid: str, max_calls: int = 60) -> dict[str, Any]:
    """as_of khác nhau -> mỗi lần gọi thật; chạy tới 429 ai_quota_exceeded. Đếm 2xx trước 429."""
    path = f"/api/v1/portfolios/{pid}/assistant/summary"
    statuses: dict[int, int] = {}
    twoxx_before_429 = 0
    first_429_code: str | None = None
    days = [f"2026-{month:02d}-{day:02d}" for month in (9, 10) for day in range(1, 29)]
    for as_of in days[:max_calls]:
        status, payload, _ = client.call("POST", path, {"as_of": as_of, "period": "ALL"})
        _tally(statuses, status)
        if status == 429:
            first_429_code = (payload or {}).get("error", {}).get("code") if isinstance(payload, dict) else None
            break
        if 200 <= status < 300:
            twoxx_before_429 += 1
    return {
        "statuses": {str(k): v for k, v in sorted(statuses.items())},
        "twoxx_before_429": twoxx_before_429,
        "hit_429": 429 in statuses,
        "429_code": first_429_code,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://localhost:18443")
    parser.add_argument("--count", type=int, default=400)
    parser.add_argument("--as-of", default=AS_OF)
    parser.add_argument("--email", default=f"o1.{uuid.uuid4().hex[:10]}@example.com")
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)

    client, pid = setup(args.base_url, args.email)
    load = part_load(client, pid, args.count, args.as_of)
    quota = part_quota(client, pid)
    result = {"base_url": args.base_url, "portfolio_id": pid, "as_of": args.as_of, "load": load, "quota": quota}
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text)
    return 1 if load["any_5xx"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))