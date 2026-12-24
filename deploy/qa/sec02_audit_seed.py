"""SEC-02: tạo dữ liệu audit thử trên staging bằng luồng HTTP thật (không in bí mật).

    python deploy/qa/sec02_audit_seed.py --base-url https://localhost:19622 --ca-file ca.pem \
        --email sec02-admin@example.com --password ... 
    # Tùy chọn, sau khi đã chèn token reset thử vào DB:
    python deploy/qa/sec02_audit_seed.py ... --reset-token ... --new-password ...

Các sự kiện kỳ vọng: auth.login_succeeded (kèm credential/result), auth.logout,
auth.session_revoked; với --reset-token: auth.sessions_revoked + auth.password_reset_completed.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import ssl
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse


class Client:
    def __init__(self, base_url: str, ca_file: str) -> None:
        self.base = base_url.rstrip("/")
        parsed = urlparse(self.base)
        self.origin = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
        self.jar = http.cookiejar.CookieJar()
        context = ssl.create_default_context(cafile=ca_file)
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=context)
        )

    def call(self, method: str, path: str, body: dict | None = None, csrf: str | None = None) -> tuple[int, dict]:
        headers = {"Origin": self.origin, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if csrf:
            headers["X-CSRF-Token"] = csrf
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=30) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as error:
            raw = error.read()
            try:
                payload = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                payload = {}
            return error.code, payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tạo audit thử trên staging SEC-02.")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--ca-file", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--reset-token", default=None)
    parser.add_argument("--new-password", default=None)
    args = parser.parse_args(argv)

    client = Client(args.base_url, args.ca_file)
    status, body = client.call("POST", "/api/v1/auth/login", {"email": args.email, "password": args.password})
    if status != 200:
        print(f"Đăng nhập thất bại: HTTP {status}", file=sys.stderr)
        return 1
    csrf = body["csrf_token"]
    print("Đăng nhập: 200 (audit auth.login_succeeded)")

    status, _ = client.call("GET", "/api/v1/auth/sessions")
    print(f"Liệt kê phiên: {status}")

    status, _ = client.call("POST", "/api/v1/auth/logout", csrf=csrf)
    print(f"Đăng xuất: {status} (audit auth.logout)")

    status, body = client.call("POST", "/api/v1/auth/login", {"email": args.email, "password": args.password})
    if status != 200:
        print(f"Đăng nhập lại thất bại: HTTP {status}", file=sys.stderr)
        return 1
    csrf = body["csrf_token"]
    status, sessions = client.call("GET", "/api/v1/auth/sessions")
    items = sessions.get("items", []) if status == 200 else []
    target = next((item["id"] for item in items if not item.get("is_current")), items[0]["id"] if items else None)
    if target:
        status, _ = client.call("DELETE", f"/api/v1/auth/sessions/{target}", csrf=csrf)
        print(f"Thu hồi phiên: {status} (audit auth.session_revoked)")

    if args.reset_token and args.new_password:
        status, _ = client.call(
            "POST", "/api/v1/auth/password-reset/confirm",
            {"token": args.reset_token, "password": args.new_password},
        )
        print(f"Xác nhận đặt lại mật khẩu: {status} (audit auth.sessions_revoked + auth.password_reset_completed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
