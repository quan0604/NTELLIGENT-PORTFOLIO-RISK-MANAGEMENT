#!/usr/bin/env python3
"""Preflight bắt buộc cho staging V3 (F11-FIX1).

Đọc cấu hình Compose đã hợp nhất (`docker compose config --format json`) từ stdin,
kiểm các cổng an toàn rồi thoát 0/1. Không in giá trị môi trường, secret hay cấu
hình đã nội suy: thông báo chỉ nêu tên service/biến và loại vi phạm.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from urllib.parse import urlsplit

EXPECTED_SERVICES = {"postgres", "migrate", "backend", "worker", "maintenance", "feed", "frontend", "edge"}
EXPECTED_NETWORKS = {"iprm_api", "iprm_data", "iprm_web"}
EXPECTED_VOLUMES = {"iprm_demo_pgdata", "iprm_reports"}
DEMO_PROJECT = "iprm-demo"
IMAGE_RE = re.compile(r"[^@\s]+@sha256:[0-9a-f]{64}")


def _env(service: dict) -> dict:
    env = service.get("environment") or {}
    return env if isinstance(env, dict) else {}


def _text(env: dict, key: str) -> str:
    value = env.get(key)
    return "" if value is None else str(value)


def _is_https_origin(value: str) -> bool:
    if not value or any(char.isspace() for char in value):
        return False
    try:
        parts = urlsplit(value)
        _ = parts.port
    except ValueError:
        return False
    return (
        parts.scheme == "https"
        and bool(parts.hostname)
        and parts.username is None
        and parts.password is None
        and parts.path == ""
        and not parts.query
        and not parts.fragment
    )


def _is_expected_fx_url(value: str, expected_scheme: str, expected_host: str, allowed_paths: tuple[str, ...]) -> bool:
    """Kiểm endpoint Twelve Data FX chuẩn (không userinfo/cổng/query/fragment lạ)."""
    try:
        parts = urlsplit(value.strip())
        _ = parts.port
    except ValueError:
        return False
    return (
        parts.scheme == expected_scheme
        and parts.hostname == expected_host
        and parts.username is None
        and parts.password is None
        and parts.port is None
        and not parts.query
        and not parts.fragment
        and parts.path in allowed_paths
    )


def _is_valid_hsts_host(entry: str) -> bool:
    """Kiểm một mục EDGE_HSTS_HOSTS khớp đúng quy tắc của deploy/nginx/45-hsts.sh."""
    if entry.startswith("*."):
        rest = entry[2:]
    elif entry.startswith("*"):
        return False
    else:
        rest = entry
    if not rest or rest.startswith(".") or rest.endswith(".") or ".." in rest:
        return False
    return re.fullmatch(r"[a-z0-9.-]+", rest) is not None


def _subnet(networks: dict, name: str) -> str:
    try:
        return str(networks[name]["ipam"]["config"][0]["subnet"])
    except (KeyError, IndexError, TypeError):
        return ""


def check(config: object, expected_project: str) -> list[str]:
    errors: list[str] = []
    if not expected_project:
        errors.append("project kỳ vọng trống")
    if expected_project == DEMO_PROJECT:
        errors.append("project kỳ vọng trùng project demo iprm-demo")
    if not isinstance(config, dict):
        return [*errors, "đầu vào không phải cấu hình Compose hợp nhất"]
    if config.get("name") != expected_project:
        errors.append("project trong cấu hình hợp nhất khác project kỳ vọng (kiểm -p)")
    if config.get("name") == DEMO_PROJECT:
        errors.append("cấu hình hợp nhất dùng project demo iprm-demo")

    volumes = config.get("volumes") or {}
    if not isinstance(volumes, dict):
        errors.append("volumes: cấu hình không phải mapping hợp lệ")
        volumes = {}
    if not EXPECTED_VOLUMES <= set(volumes):
        errors.append("thiếu volume dữ liệu staging kỳ vọng")
    for key, volume in volumes.items():
        if not isinstance(volume, dict):
            errors.append(f"volume {key}: cấu hình không hợp lệ")
            continue
        if volume.get("external") is True:
            errors.append(f"volume {key}: volume external không được dùng cho staging")
        name = volume.get("name")
        if not isinstance(name, str) or not name.startswith(f"{expected_project}_"):
            errors.append(f"volume {key}: tên thiếu hoặc không thuộc project kỳ vọng")

    networks = config.get("networks") or {}
    if not isinstance(networks, dict):
        errors.append("networks: cấu hình không phải mapping hợp lệ")
        networks = {}
    if not EXPECTED_NETWORKS <= set(networks):
        errors.append("thiếu network staging kỳ vọng")
    for key, network in networks.items():
        if not isinstance(network, dict):
            errors.append(f"network {key}: cấu hình không hợp lệ")
            continue
        if network.get("external") is True:
            errors.append(f"network {key}: network external không được dùng cho staging")
        name = network.get("name")
        if not isinstance(name, str) or not name.startswith(f"{expected_project}_"):
            errors.append(f"network {key}: tên thiếu hoặc không thuộc project kỳ vọng")
        if not _subnet(networks, key):
            errors.append(f"network {key}: thiếu subnet")

    services = config.get("services") or {}
    if not isinstance(services, dict):
        errors.append("services: cấu hình không phải mapping hợp lệ")
        return errors
    if set(services) != EXPECTED_SERVICES:
        errors.append("tập service khác staging kỳ vọng")
        return errors
    non_object = [name for name, service in services.items() if not isinstance(service, dict)]
    if non_object:
        for name in non_object:
            errors.append(f"{name}: cấu hình không hợp lệ")
        return errors
    for name, service in services.items():
        if not isinstance(service, dict):
            errors.append(f"{name}: cấu hình không hợp lệ")
            continue
        if not IMAGE_RE.fullmatch(str(service.get("image") or "")):
            errors.append(f"{name}: image không đúng dạng repository@sha256:<64 hex thường>")
        if "build" in service:
            errors.append(f"{name}: còn khóa build")
        if service.get("pull_policy") != "never":
            errors.append(f"{name}: pull_policy không phải never")
        if bool(service.get("ports")) != (name == "edge"):
            errors.append(f"{name}: chỉ edge được publish cổng")
        env = _env(service)
        if "environment" in service and not isinstance(service.get("environment"), dict):
            errors.append(f"{name}: environment không phải mapping hợp lệ")
        if _text(env, "TWELVE_DATA_API_KEY"):
            errors.append(f"{name}: TWELVE_DATA_API_KEY không được có giá trị trên staging")
        if _text(env, "ANTHROPIC_API_KEY"):
            errors.append(f"{name}: ANTHROPIC_API_KEY không được có giá trị trên staging")

    edge = services["edge"]
    ports = edge.get("ports") or []
    if (
        len(ports) != 1
        or not isinstance(ports[0], dict)
        or ports[0].get("host_ip") != "127.0.0.1"
        or ports[0].get("target") != 443
    ):
        errors.append("edge: cổng publish không phải đúng một cổng loopback tới 443")
    tls = [
        volume
        for volume in (edge.get("volumes") or [])
        if isinstance(volume, dict)
        and volume.get("target") == "/etc/nginx/tls"
        and volume.get("type") == "bind"
        and volume.get("read_only") is True
    ]
    if len(tls) != 1:
        errors.append("edge: thiếu mount TLS bind chỉ đọc tại /etc/nginx/tls")

    edge_env = _env(edge)
    csp_mode = _text(edge_env, "EDGE_CSP_MODE")
    if csp_mode and csp_mode not in ("off", "report", "enforce"):
        errors.append("edge: EDGE_CSP_MODE không hợp lệ (chỉ off/report/enforce)")
    csp_policy = _text(edge_env, "EDGE_CSP_POLICY")
    if any(ch in csp_policy for ch in ('"', "\\", "$", "\n", "\r")):
        errors.append("edge: EDGE_CSP_POLICY chứa ký tự không được phép")
    hsts_max_age_raw = _text(edge_env, "EDGE_HSTS_MAX_AGE")
    if hsts_max_age_raw:
        if not re.fullmatch(r"[0-9]+", hsts_max_age_raw):
            errors.append("edge: EDGE_HSTS_MAX_AGE phải là số nguyên không âm")
        elif int(hsts_max_age_raw) > 0:
            entries = [
                item.strip(" \t\r").lower()
                for item in _text(edge_env, "EDGE_HSTS_HOSTS").split(",")
            ]
            non_empty = [item for item in entries if item]
            if not non_empty:
                errors.append("edge: EDGE_HSTS_MAX_AGE>0 yêu cầu EDGE_HSTS_HOSTS không rỗng")
            elif any(not _is_valid_hsts_host(item) for item in non_empty):
                errors.append("edge: EDGE_HSTS_HOSTS chứa hostname không hợp lệ")

    backend_env = _env(services["backend"])
    origin = _text(backend_env, "IPRM_PUBLIC_BASE_URL")
    if not _is_https_origin(origin):
        errors.append("backend: IPRM_PUBLIC_BASE_URL không phải origin HTTPS hợp lệ")
    if _text(backend_env, "ALLOWED_ORIGINS") != origin:
        errors.append("backend: ALLOWED_ORIGINS khác IPRM_PUBLIC_BASE_URL")
    if _text(backend_env, "COOKIE_SECURE").lower() != "true":
        errors.append("backend: COOKIE_SECURE không bật")
    if _text(backend_env, "UVICORN_ACCESS_LOG") != "false":
        errors.append("backend: UVICORN_ACCESS_LOG không tắt")
    api_subnet = _subnet(networks, "iprm_api")
    if api_subnet and _text(backend_env, "FORWARDED_ALLOW_IPS") != api_subnet:
        errors.append("backend: FORWARDED_ALLOW_IPS khác subnet iprm_api")
    if bool(_text(backend_env, "IPRM_GOOGLE_CLIENT_ID")) != bool(_text(backend_env, "IPRM_GOOGLE_CLIENT_SECRET")):
        errors.append("backend: IPRM_GOOGLE_CLIENT_ID và IPRM_GOOGLE_CLIENT_SECRET phải cùng trống hoặc cùng cấp")
    for name in ("backend", "worker"):
        if _text(_env(services[name]), "IPRM_AI_PROVIDER") != "stub":
            errors.append(f"{name}: IPRM_AI_PROVIDER không phải stub")
    feed_mode_value = _text(_env(services["feed"]), "IPRM_FEED_MODE")
    if feed_mode_value not in ("simulated", "live"):
        errors.append("feed: IPRM_FEED_MODE không hợp lệ (chỉ simulated/live)")
    # Cờ FX/lịch USD: backend và feed phải khớp nhau (backend gắn nhãn theo cờ, feed nối thật
    # theo cờ). Chỉ kiểm tra tính hiện diện/khớp — không in giá trị secret. Mặc định false.
    feed_env = _env(services["feed"])

    def _flag(env: dict, key: str) -> str:
        return _text(env, key).strip().lower()

    for flag in ("IPRM_EURUSD_LIVE", "IPRM_USD_CALENDAR_LIVE"):
        backend_value = _flag(backend_env, flag)
        feed_value = _flag(feed_env, flag)
        if backend_value not in ("", "true", "false") or feed_value not in ("", "true", "false"):
            errors.append(f"{flag}: giá trị không hợp lệ (chỉ true/false)")
        elif (backend_value == "true") != (feed_value == "true"):
            errors.append(f"{flag}: backend và feed không khớp cờ")
    if (
        feed_mode_value == "live"
        and _flag(feed_env, "IPRM_EURUSD_LIVE") != "true"
        and _flag(feed_env, "IPRM_USD_CALENDAR_LIVE") != "true"
    ):
        errors.append(
            "feed: IPRM_FEED_MODE=live chỉ dành cho lượt staging FX có cờ EURUSD/lịch USD "
            "bật kèm cấu hình nhà cung cấp (overlay compose.v3.staging-live.yaml)"
        )
    if _flag(feed_env, "IPRM_EURUSD_LIVE") == "true":
        if _text(feed_env, "IPRM_FEED_MODE") != "live":
            errors.append("feed: IPRM_EURUSD_LIVE=true cần IPRM_FEED_MODE=live (Twelve Data FX chỉ chạy ở chế độ live)")
        if not _text(feed_env, "IPRM_TWELVE_DATA_FX_API_KEY"):
            errors.append("feed: IPRM_EURUSD_LIVE=true nhưng thiếu cấu hình Twelve Data FX")
    for key, expected_scheme, expected_host, allowed_paths in (
        ("IPRM_TWELVE_DATA_REST_URL", "https", "api.twelvedata.com", ("", "/")),
        ("IPRM_TWELVE_DATA_WS_URL", "wss", "ws.twelvedata.com", ("/v1/quotes/price", "/v1/quotes/price/")),
    ):
        value = _text(feed_env, key).strip()
        if _flag(feed_env, "IPRM_EURUSD_LIVE") == "true" or value:
            if not _is_expected_fx_url(value, expected_scheme, expected_host, allowed_paths):
                errors.append(
                    f"feed: {key} phải là endpoint Twelve Data {expected_scheme}://{expected_host}"
                    " (định dạng/endpoint không hợp lệ)"
                )
    cal_provider = _text(feed_env, "IPRM_USD_CALENDAR_PROVIDER").strip().lower() or "trading_economics"
    if cal_provider not in ("trading_economics", "fred"):
        errors.append("feed: IPRM_USD_CALENDAR_PROVIDER không hợp lệ (chỉ fred/trading_economics)")
    if _flag(feed_env, "IPRM_USD_CALENDAR_LIVE") == "true":
        if cal_provider == "fred":
            if not _text(feed_env, "IPRM_FRED_API_KEY"):
                errors.append("feed: IPRM_USD_CALENDAR_LIVE=true (fred) nhưng thiếu khóa FRED")
            fred_url = _text(feed_env, "IPRM_FRED_BASE_URL").strip()
            if fred_url and not _is_expected_fx_url(fred_url, "https", "api.stlouisfed.org", ("/fred", "/fred/")):
                errors.append("feed: IPRM_FRED_BASE_URL phải là https://api.stlouisfed.org/fred")
        elif not _text(feed_env, "IPRM_TRADING_ECONOMICS_API_KEY"):
            errors.append("feed: IPRM_USD_CALENDAR_LIVE=true nhưng thiếu khóa Trading Economics")
    return errors


def main() -> int:
    # Thông điệp tiếng Việt phải ra UTF-8 nhất quán kể cả khi console của host dùng bảng mã khác.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kiểm preflight staging từ cấu hình Compose hợp nhất trên stdin.")
    parser.add_argument("--project", required=True, help="Tên project staging kỳ vọng (đối chiếu -p)")
    args = parser.parse_args()
    try:
        config = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, UnicodeDecodeError):
        print("staging preflight FAILED: không đọc được cấu hình Compose hợp nhất", file=sys.stderr)
        return 1
    errors = check(config, args.project)
    if errors:
        print("staging preflight FAILED:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("Staging configuration OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
