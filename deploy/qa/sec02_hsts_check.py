"""SEC-02: kiểm HSTS ở runtime theo hostname.

    python deploy/qa/sec02_hsts_check.py --base-url https://localhost:19623 --ca-file ca.pem --expect max-age=300
    python deploy/qa/sec02_hsts_check.py ... --expect off

- Hostname được duyệt (mặc định localhost) phải có đúng max-age khi --expect max-age=N.
- Hostname khác (mặc định not-approved.invalid) không bao giờ được nhận HSTS.
- --expect off: cả hai đều không có.
Chỉ đọc header; không in cookie hay mật khẩu.
"""

from __future__ import annotations

import argparse
import http.client
import ssl
import sys
from urllib.parse import urlparse


def headers_for(base: str, host: str, ca_file: str) -> dict[str, str]:
    parsed = urlparse(base)
    context = ssl.create_default_context(cafile=ca_file)
    conn = http.client.HTTPSConnection(parsed.hostname, parsed.port, context=context, timeout=20)
    try:
        # /docs bị biên trả 404 trực tiếp, không cần upstream: đủ để kiểm header HSTS ở cấp server.
        conn.request("GET", "/docs", headers={"Host": host, "User-Agent": "sec02-hsts-check"})
        response = conn.getresponse()
        response.read()
        return {k.lower(): v for k, v in response.getheaders()}
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm HSTS runtime.")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--ca-file", required=True)
    parser.add_argument("--expect", required=True, metavar="off|max-age=N")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--other-host", default="not-approved.invalid")
    parser.add_argument("--include-subdomains", action="store_true")
    args = parser.parse_args(argv)

    expected: str | None = None
    if args.expect != "off":
        if not args.expect.startswith("max-age="):
            parser.error("--expect phải là off hoặc max-age=<số>")
        expected = args.expect.removeprefix("max-age=")
        if not expected.isdigit():
            parser.error("--expect phải là off hoặc max-age=<số>")

    approved = headers_for(args.base_url, args.host, args.ca_file).get("strict-transport-security", "")
    other = headers_for(args.base_url, args.other_host, args.ca_file).get("strict-transport-security", "")
    failures: list[str] = []
    if expected is None:
        if approved:
            failures.append(f"{args.host} có HSTS nhưng mong đợi tắt: {approved}")
        if other:
            failures.append(f"{args.other_host} có HSTS nhưng mong đợi tắt: {other}")
    else:
        if not approved.startswith(f"max-age={expected}"):
            failures.append(f"{args.host} HSTS='{approved}' không bắt đầu bằng max-age={expected}")
        if args.include_subdomains and "includeSubDomains" not in approved:
            failures.append(f"{args.host} thiếu includeSubDomains: {approved}")
        if other:
            failures.append(f"{args.other_host} không được duyệt nhưng có HSTS: {other}")

    print(f"host={args.host} hsts={approved or '<không gửi>'}")
    print(f"host={args.other_host} hsts={other or '<không gửi>'}")
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print(f"PASS HSTS runtime (mong đợi: {'tắt' if expected is None else 'max-age=' + expected}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
