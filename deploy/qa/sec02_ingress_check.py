"""SEC-02: kiểm ingress bằng hostname + chuỗi tin cậy, header bảo mật, CORS và giới hạn.

    python deploy/qa/sec02_ingress_check.py --base-url https://localhost:19622 --ca-file ca.pem

Chỉ dùng thư viện chuẩn. Không in cookie, mật khẩu hay token.
"""

from __future__ import annotations

import argparse
import http.client
import json
import socket
import ssl
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

SECURITY_HEADERS = (
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
    "Cross-Origin-Opener-Policy",
    "Cross-Origin-Resource-Policy",
)
CSP_HEADERS = ("Content-Security-Policy", "Content-Security-Policy-Report-Only")


@dataclass
class Result:
    name: str
    ok: bool
    detail: str


RESULTS: list[Result] = []


def check(name: str, condition: bool, detail: str) -> None:
    RESULTS.append(Result(name, bool(condition), detail))


def context(ca_file: str | None) -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=ca_file)
    return ctx


def request(
    base: str,
    path: str,
    *,
    ctx: ssl.SSLContext,
    method: str = "GET",
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    host_header: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    parsed = urlparse(base)
    conn = http.client.HTTPSConnection(parsed.hostname, parsed.port, context=ctx, timeout=20)
    merged = {"User-Agent": "sec02-ingress-check", **(headers or {})}
    if host_header:
        merged["Host"] = host_header
    try:
        conn.request(method, path, body=body, headers=merged)
        response = conn.getresponse()
        return response.status, {k.lower(): v for k, v in response.getheaders()}, response.read()
    finally:
        conn.close()


def tls_checks(base: str, ca_file: str) -> None:
    parsed = urlparse(base)
    host, port = parsed.hostname or "", parsed.port or 443
    # 1) Đúng hostname + CA tin cậy.
    with socket.create_connection((host, port), timeout=10) as raw:
        with context(ca_file).wrap_socket(raw, server_hostname=host) as tls:
            cert = tls.getpeercert()
            san = [value for kind, value in cert.get("subjectAltName", ()) if kind == "DNS"]
            check("TLS hostname + chuỗi tin cậy", True, f"subject={cert.get('subject')} issuer={cert.get('issuer')} SAN DNS={san}")
    # 2) Sai hostname phải bị từ chối.
    try:
        with socket.create_connection((host, port), timeout=10) as raw:
            with context(ca_file).wrap_socket(raw, server_hostname="wrong-host.invalid"):
                pass
        check("TLS từ chối sai hostname", False, "kết nối thành công (không mong đợi)")
    except ssl.SSLCertVerificationError as exc:
        check("TLS từ chối sai hostname", True, f"{exc.verify_code} {exc.verify_message}")
    # 3) Không có CA phải bị từ chối.
    try:
        with socket.create_connection((host, port), timeout=10) as raw:
            with context(None).wrap_socket(raw, server_hostname=host):
                pass
        check("TLS từ chối CA lạ", False, "kết nối thành công (không mong đợi)")
    except ssl.SSLCertVerificationError as exc:
        check("TLS từ chối CA lạ", True, f"{exc.verify_code} {exc.verify_message}")


def header_checks(base: str, ctx: ssl.SSLContext) -> None:
    status, headers, _ = request(base, "/", ctx=ctx)
    check("Trang chủ 200", status == 200, f"HTTP {status}")
    for name in SECURITY_HEADERS:
        check(f"Header trang: {name}", name.lower() in headers, headers.get(name.lower(), "<thiếu>"))
    check("CSP trang (report hoặc enforce)", any(name.lower() in headers for name in CSP_HEADERS),
          {name: headers.get(name.lower()) for name in CSP_HEADERS if name.lower() in headers}.__str__())
    csp = headers.get("content-security-policy") or headers.get("content-security-policy-report-only") or ""
    check("CSP có script-src 'self'", "script-src 'self'" in csp, csp[:160])
    check("CSP có frame-ancestors 'none'", "frame-ancestors 'none'" in csp, csp[:160])
    check("Không lộ Server version", "nginx/" not in headers.get("server", "").lower(), headers.get("server", "<không có>"))

    # API qua ingress: header bảo mật cũng áp dụng cho JSON, không chỉ trang.
    status, headers, body = request(base, "/api/v1/health", ctx=ctx)
    check("API health 200", status == 200 and b'"ok"' in body, f"HTTP {status}")
    for name in SECURITY_HEADERS:
        check(f"Header API: {name}", name.lower() in headers, headers.get(name.lower(), "<thiếu>"))
    check("API có CSP", any(name.lower() in headers for name in CSP_HEADERS),
          {name: headers[name.lower()] for name in CSP_HEADERS if name.lower() in headers}.__str__())

    # Lỗi do ingress (đường tài liệu bị chặn) vẫn có header.
    status, headers, _ = request(base, "/docs", ctx=ctx)
    check("Ingress chặn /docs 404", status == 404, f"HTTP {status}")
    for name in SECURITY_HEADERS:
        check(f"Header lỗi ingress: {name}", name.lower() in headers, headers.get(name.lower(), "<thiếu>"))
    check("Header lỗi ingress: CSP", any(name.lower() in headers for name in CSP_HEADERS),
          {name: headers[name.lower()] for name in CSP_HEADERS if name.lower() in headers}.__str__())

    # Lỗi do backend (đăng nhập thiếu trường) đi qua ingress, header giữ nguyên.
    status, headers, _ = request(
        base, "/api/v1/auth/login", ctx=ctx, method="POST",
        body=json.dumps({}).encode(), headers={"Content-Type": "application/json"},
    )
    check("Lỗi backend 422", status == 422, f"HTTP {status}")
    for name in SECURITY_HEADERS:
        check(f"Header lỗi backend: {name}", name.lower() in headers, headers.get(name.lower(), "<thiếu>"))
    check("Header lỗi backend: CSP", any(name.lower() in headers for name in CSP_HEADERS),
          {name: headers[name.lower()] for name in CSP_HEADERS if name.lower() in headers}.__str__())


def hsts_checks(base: str, ctx: ssl.SSLContext) -> None:
    _, headers, _ = request(base, "/api/v1/health", ctx=ctx, host_header="localhost")
    hsts = headers.get("strict-transport-security", "")
    check("HSTS đúng hostname đã duyệt", hsts.startswith("max-age="), hsts or "<thiếu>")
    _, headers, _ = request(base, "/api/v1/health", ctx=ctx, host_header="not-approved.invalid")
    check("HSTS không gửi cho hostname chưa duyệt", "strict-transport-security" not in headers,
          headers.get("strict-transport-security", "<không gửi>"))


def cors_checks(base: str, ctx: ssl.SSLContext) -> None:
    parsed = urlparse(base)
    allowed = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
    status, _, _ = request(
        base, "/api/v1/auth/login", ctx=ctx, method="POST",
        body=json.dumps({"email": "nobody@example.test", "password": "sai-mat-khau-10"}).encode(),
        headers={"Content-Type": "application/json", "Origin": "https://evil.example"},
    )
    check("CORS từ chối Origin lạ", status == 403, f"HTTP {status}")
    status, _, _ = request(
        base, "/api/v1/auth/login", ctx=ctx, method="POST",
        body=json.dumps({"email": "nobody@example.test", "password": "sai-mat-khau-10"}).encode(),
        headers={"Content-Type": "application/json", "Origin": allowed},
    )
    check("CORS cho Origin allowlist (không 403)", status != 403, f"HTTP {status}")


def correlation_checks(base: str, ctx: ssl.SSLContext) -> None:
    # Ingress luôn ghi đè X-Request-Id bằng $request_id của Nginx; giá trị client gửi không được phản chiếu.
    _, headers, _ = request(base, "/api/v1/health", ctx=ctx, headers={"X-Request-ID": "bad value!"})
    value = headers.get("x-request-id", "")
    check("Correlation ID không phản chiếu giá trị client", value != "bad value!" and bool(value), value)
    check("Correlation ID khớp allowlist", all(ch.isalnum() or ch in "._-" for ch in value), value)
    valid = "3f9c0e2a1b4d4c5e8f6a0123456789ab"
    _, headers, _ = request(base, "/api/v1/health", ctx=ctx, headers={"X-Request-ID": valid})
    check("Ingress ghi đè correlation ID client", headers.get("x-request-id") not in {None, "", valid},
          headers.get("x-request-id", "<thiếu>"))


def limit_checks(base: str, ctx: ssl.SSLContext) -> None:
    parsed = urlparse(base)
    allowed = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
    body = json.dumps({"email": "nobody@example.test", "password": "sai-mat-khau-10"}).encode()
    statuses = []
    headers: dict[str, str] = {}
    for _ in range(8):
        status, headers, payload = request(
            base, "/api/v1/auth/login", ctx=ctx, method="POST", body=body,
            headers={"Content-Type": "application/json", "Origin": allowed},
        )
        statuses.append(status)
        if status == 429:
            check("Giới hạn đăng nhập trả 429 JSON", b"too_many_attempts" in payload, payload[:120].decode("utf-8", "replace"))
            check("429 có Retry-After", "retry-after" in headers, headers.get("retry-after", "<thiếu>"))
            for name in SECURITY_HEADERS:
                check(f"429 có header: {name}", name.lower() in headers, headers.get(name.lower(), "<thiếu>"))
            check("429 có CSP", any(name.lower() in headers for name in CSP_HEADERS),
                  {name: headers[name.lower()] for name in CSP_HEADERS if name.lower() in headers}.__str__())
            break
    check("Giới hạn đăng nhập theo IP kích hoạt", 429 in statuses, f"statuses={statuses}")

    # 413 do ingress: thân > 64 KB trên đường thường.
    status, headers, payload = request(
        base, "/api/v1/auth/login", ctx=ctx, method="POST", body=b"x" * (65 * 1024),
        headers={"Content-Type": "application/json"},
    )
    check("Giới hạn thân 64 KB trả 413 JSON", status == 413 and b"payload_too_large" in payload,
          f"HTTP {status} {payload[:80].decode('utf-8', 'replace')}")
    for name in SECURITY_HEADERS:
        check(f"413 có header: {name}", name.lower() in headers, headers.get(name.lower(), "<thiếu>"))
    check("413 có CSP", any(name.lower() in headers for name in CSP_HEADERS),
          {name: headers[name.lower()] for name in CSP_HEADERS if name.lower() in headers}.__str__())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm ingress SEC-02.")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--ca-file", required=True)
    parser.add_argument("--skip-limits", action="store_true")
    args = parser.parse_args(argv)

    tls_checks(args.base_url, args.ca_file)
    ctx = context(args.ca_file)
    header_checks(args.base_url, ctx)
    hsts_checks(args.base_url, ctx)
    cors_checks(args.base_url, ctx)
    correlation_checks(args.base_url, ctx)
    if not args.skip_limits:
        limit_checks(args.base_url, ctx)

    failed = 0
    for result in RESULTS:
        mark = "PASS" if result.ok else "FAIL"
        if not result.ok:
            failed += 1
        print(f"{mark} {result.name}: {result.detail}")
    print(f"\nTổng: {len(RESULTS)} kiểm, {len(RESULTS) - failed} PASS, {failed} FAIL")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
