#!/usr/bin/env python3
"""Các bước HTTP của bằng chứng QA trên stack (chạy trong WSL). Chỉ dùng thư viện chuẩn.

TLS được kiểm đầy đủ (chuỗi và tên máy). Chứng chỉ tin cậy đọc từ biến SSL_CERT_FILE (chứng chỉ edge của stack).
Mật khẩu đọc từ biến môi trường QA_PASSWORD, không ghi ra đĩa và không in ra.
Trạng thái giữa các bước là một JSON (không chứa mật khẩu hay cookie).

Lệnh:
  setup-fx6  --base-url URL --state FILE --asset-id N    tạo người dùng, nhóm, đặt lệnh chờ, ghi ID trước khi khớp
  collect    --base-url URL --state FILE --label NHÃN    đọc lệnh và số giao dịch hiện tại (sau một lần chạy)
  setup-e9   --base-url URL --state FILE --asset-id N    bật trợ lý, tạo danh mục VND có MSA
  e9-api     --base-url URL --state FILE --as-of NGÀY    đọc GET /assistant/news và ghi vào trạng thái
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
import uuid
from typing import Any


class Client:
    """Phiên HTTPS có cookie và CSRF. Mọi lời gọi ghi (POST/PATCH) kèm Origin và X-CSRF-Token."""

    def __init__(self, base_url: str) -> None:
        self.base = base_url.rstrip("/")
        self.jar = http.cookiejar.CookieJar()
        context = ssl.create_default_context()  # kiểm chuỗi và tên máy; SSL_CERT_FILE là nguồn tin cậy
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=context)
        )
        self.csrf: str | None = None

    def call(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        headers = {"Origin": self.base, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method != "GET" and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=60) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raw = error.read()
            status = error.code
        payload = json.loads(raw.decode("utf-8")) if raw else None
        return status, payload

    def ok(self, method: str, path: str, body: Any = None, *, expect: int = 200) -> Any:
        status, payload = self.call(method, path, body)
        if status != expect:
            raise SystemExit(f"HTTP {status} cho {method} {path}: {str(payload)[:300]}")
        return payload


def password() -> str:
    value = os.environ.get("QA_PASSWORD", "")
    if not value:
        raise SystemExit("Thiếu biến môi trường QA_PASSWORD (driver PowerShell đặt).")
    return value


def login(base: str, email: str) -> Client:
    client = Client(base)
    # Lần gọi sau (collect, e9-api) đăng nhập lại tài khoản đã tạo: 409 là bình thường, không phải lỗi.
    status, payload = client.call("POST", "/api/v1/auth/register", {"email": email, "password": password()})
    if status not in (201, 409):
        raise SystemExit(f"HTTP {status} cho POST /api/v1/auth/register: {str(payload)[:300]}")
    payload = client.ok("POST", "/api/v1/auth/login", {"email": email, "password": password()})
    client.csrf = str(payload["csrf_token"])
    return client


def read_state(path: str) -> dict[str, Any]:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    return {}


def write_state(path: str, state: dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)


def order_rows(client: Client, portfolio_id: str) -> list[dict[str, Any]]:
    items = client.ok("GET", f"/api/v1/portfolios/{portfolio_id}/paper-orders")["items"]
    return [
        {
            "order_id": str(o["id"]), "status": o["status"], "quantity": str(o["quantity"]),
            "fill_session": o.get("fill_session"), "fill_price": o.get("fill_price"),
            "transaction_id": o.get("transaction_id"), "reject_reason": o.get("reject_reason"),
        }
        for o in items
    ]


def tx_total(client: Client, portfolio_id: str) -> int:
    return int(client.ok("GET", f"/api/v1/portfolios/{portfolio_id}/transactions")["total"])


def cmd_setup_fx6(args: argparse.Namespace) -> None:
    suffix = uuid.uuid4().hex[:8]
    owner = login(args.base_url, f"fx6.owner.{suffix}@example.com")
    group = owner.ok("POST", "/api/v1/paper-groups", {
        "name": f"FX6 QA {suffix}", "start_cash": "100000000", "currency": "VND",
        "start_date": "2026-10-01", "end_date": "2026-12-31"}, expect=201)
    member = login(args.base_url, f"fx6.member.{suffix}@example.com")
    joined = member.ok("POST", "/api/v1/paper-groups/join", {"join_code": str(group["join_code"])}, expect=200)
    owner_pid, member_pid = str(group["portfolio_id"]), str(joined["portfolio_id"])
    # Lệnh chờ đặt TRƯỚC khi chạy worker; ID được ghi vào trạng thái ngay tại đây.
    owner.ok("POST", f"/api/v1/portfolios/{owner_pid}/paper-orders",
             {"asset_id": args.asset_id, "side": "buy", "quantity": "100"}, expect=201)
    member.ok("POST", f"/api/v1/portfolios/{member_pid}/paper-orders",
              {"asset_id": args.asset_id, "side": "buy", "quantity": "200"}, expect=201)
    state = read_state(args.state)
    state["fx6"] = {
        "suffix": suffix, "asset_id": args.asset_id, "owner_portfolio": owner_pid, "member_portfolio": member_pid,
        "orders_before": {"owner": order_rows(owner, owner_pid), "member": order_rows(member, member_pid)},
        "tx_before": {"owner": tx_total(owner, owner_pid), "member": tx_total(member, member_pid)},
    }
    write_state(args.state, state)
    print(f"setup-fx6: {len(state['fx6']['orders_before']['owner']) + len(state['fx6']['orders_before']['member'])} lệnh chờ ghi trước khi khớp")


def cmd_collect(args: argparse.Namespace) -> None:
    state = read_state(args.state)
    fx6 = state["fx6"]
    owner = login(args.base_url, f"fx6.owner.{fx6['suffix']}@example.com")
    member = login(args.base_url, f"fx6.member.{fx6['suffix']}@example.com")
    snapshot = {
        "orders": {"owner": order_rows(owner, fx6["owner_portfolio"]), "member": order_rows(member, fx6["member_portfolio"])},
        "tx": {"owner": tx_total(owner, fx6["owner_portfolio"]), "member": tx_total(member, fx6["member_portfolio"])},
    }
    fx6.setdefault("after", {})[args.label] = snapshot
    write_state(args.state, state)
    print(f"collect {args.label}: tx owner={snapshot['tx']['owner']} member={snapshot['tx']['member']}")


def cmd_setup_e9(args: argparse.Namespace) -> None:
    suffix = uuid.uuid4().hex[:8]
    client = login(args.base_url, f"e9.qa.{suffix}@example.com")
    client.ok("PATCH", "/api/v1/profile", {"assistant_enabled": True})
    portfolio = client.ok("POST", "/api/v1/portfolios", {"name": f"E9 QA {suffix}", "base_currency": "VND"}, expect=201)
    pid = str(portfolio["id"])
    client.ok("POST", f"/api/v1/portfolios/{pid}/transactions",
              {"type": "deposit", "trade_date": "2026-11-27", "currency": "VND", "amount": "100000000"}, expect=201)
    client.ok("POST", f"/api/v1/portfolios/{pid}/transactions",
              {"type": "buy", "trade_date": "2026-11-27", "asset_id": args.asset_id, "quantity": "100", "price": "25000"},
              expect=201)
    state = read_state(args.state)
    state["e9"] = {"suffix": suffix, "portfolio": pid, "asset_id": args.asset_id}
    write_state(args.state, state)
    print("setup-e9: danh mục đã có MSA, trợ lý đã bật")


def cmd_e9_api(args: argparse.Namespace) -> None:
    state = read_state(args.state)
    e9 = state["e9"]
    client = login(args.base_url, f"e9.qa.{e9['suffix']}@example.com")
    news = client.ok("GET", f"/api/v1/portfolios/{e9['portfolio']}/assistant/news?as_of={args.as_of}")
    items = [{"title": i["title"], "summary": i["summary"], "symbols": i["symbols"], "source_url": i["source_url"]}
             for i in news["items"]]
    e9.setdefault("api", {})[args.as_of] = {"count": len(items), "items": items}
    write_state(args.state, state)
    print(f"e9-api {args.as_of}: {len(items)} tin đã duyệt được trả về")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("setup-fx6", "setup-e9"):
        p = sub.add_parser(name)
        p.add_argument("--base-url", required=True)
        p.add_argument("--state", required=True)
        p.add_argument("--asset-id", required=True)
    p = sub.add_parser("collect")
    p.add_argument("--base-url", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--label", required=True)
    p = sub.add_parser("e9-api")
    p.add_argument("--base-url", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--as-of", required=True)
    args = parser.parse_args()
    handlers = {"setup-fx6": cmd_setup_fx6, "collect": cmd_collect, "setup-e9": cmd_setup_e9, "e9-api": cmd_e9_api}
    handlers[args.command](args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
