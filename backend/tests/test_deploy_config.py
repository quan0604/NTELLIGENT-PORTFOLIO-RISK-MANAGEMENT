"""Kiểm tra tĩnh cấu hình đóng gói (T17). Không cần Docker và không cần PostgreSQL.

Các ca khóa hành vi bảo mật của bản demo:
- Chỉ Nginx publish cổng ra máy host, và chỉ trên 127.0.0.1.
- Nginx giới hạn kích thước thân yêu cầu (5a) và chặn /docs, /openapi.json.
- Nginx có giới hạn tốc độ đăng nhập theo IP (5d), không làm đổi 429 của ứng dụng.
- Entrypoint từ chối SECRET_KEY mẫu hoặc yếu (5c), và không in giá trị khóa.
- Image backend chạy bằng uid không phải root và không chứa .env.
- Lịch dọn phiên được khai báo trong Compose (5b).
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
DEPLOY = REPO / "deploy"
BACKEND = REPO / "backend"
FRONTEND = REPO / "frontend"


def _compose() -> dict:
    return yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))


def _nginx_conf() -> str:
    return (DEPLOY / "nginx" / "default.conf").read_text(encoding="utf-8")


def _location_block(conf: str, marker: str) -> str:
    start = conf.index(marker)
    depth = 0
    for index in range(conf.index("{", start), len(conf)):
        if conf[index] == "{":
            depth += 1
        elif conf[index] == "}":
            depth -= 1
            if depth == 0:
                return conf[start : index + 1]
    raise AssertionError(f"Không tìm thấy khối đóng cho {marker}")


def test_only_edge_publishes_host_ports_and_only_on_loopback() -> None:
    services = _compose()["services"]
    published = {name: svc.get("ports", []) for name, svc in services.items() if svc.get("ports")}
    assert set(published) == {"edge"}
    for mapping in published["edge"]:
        assert str(mapping).startswith("127.0.0.1:"), mapping


def test_database_is_not_published_and_has_healthcheck() -> None:
    postgres = _compose()["services"]["postgres"]
    assert "ports" not in postgres
    assert postgres["image"] == "postgres:17"
    assert "pg_isready" in " ".join(postgres["healthcheck"]["test"])


def test_postgres_uses_new_named_volume() -> None:
    compose = _compose()
    assert compose["name"] == "iprm-demo"
    assert "iprm_demo_pgdata" in compose["volumes"]
    assert compose["services"]["postgres"]["volumes"] == ["iprm_demo_pgdata:/var/lib/postgresql/data"]


def test_backend_depends_on_healthy_database_and_migration() -> None:
    services = _compose()["services"]
    depends = services["backend"]["depends_on"]
    assert depends["postgres"]["condition"] == "service_healthy"
    assert depends["migrate"]["condition"] == "service_completed_successfully"


def test_backend_healthcheck_checks_database_not_only_process() -> None:
    services = _compose()["services"]
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    assert '"app.maintenance", "db-check"' in dockerfile
    assert services["backend"]["restart"] == "unless-stopped"


def test_session_cleanup_is_scheduled_in_compose() -> None:
    maintenance = _compose()["services"]["maintenance"]
    command = " ".join(maintenance["command"])
    assert "app.maintenance purge-sessions" in command
    assert "sleep 3600" in command


def test_nginx_limits_body_size_to_64k_with_json_413() -> None:
    conf = _nginx_conf()
    assert re.search(r"client_max_body_size\s+64k;", conf)
    assert "error_page 413" in conf
    assert '"payload_too_large"' in conf


def test_nginx_blocks_api_documentation_routes() -> None:
    conf = _nginx_conf()
    block = _location_block(conf, "location ~ ^/(docs|redoc|openapi")
    assert "return 404" in block
    assert "docs" in block and "openapi" in block


def test_nginx_redirects_http_to_https() -> None:
    conf = _nginx_conf()
    assert "listen 80;" in conf
    assert "return 301 https://" in conf


def test_nginx_rate_limits_login_path_by_ip_with_nginx_429() -> None:
    conf = _nginx_conf()
    assert re.search(r"limit_req_zone\s+\$binary_remote_addr\s+zone=login_by_ip", conf)
    block = _location_block(conf, "location = /api/v1/auth/login")
    assert "limit_req zone=login_by_ip" in block
    assert "limit_req_status 429" in block
    # Giới hạn chỉ áp cho đường đăng nhập, không áp cho các đường khác.
    assert conf.count("limit_req zone=") == 1


def test_nginx_429_uses_application_error_shape_and_retry_after() -> None:
    # (S4) 429 của Nginx phải có cùng định dạng lỗi với ứng dụng: code, message, details, request_id, retry_after_seconds.
    conf = _nginx_conf()
    block = _location_block(conf, "location @too_many_attempts")
    assert "default_type application/json" in block
    assert "Retry-After 12" in block
    assert '"code":"too_many_attempts"' in block
    assert '"details":[]' in block
    assert '"request_id":"$request_id"' in block
    assert '"retry_after_seconds":12' in block
    assert "error_page 429 = @too_many_attempts" in conf
    # Không bật intercept: 429 của ứng dụng phải đi qua nguyên vẹn.
    assert "proxy_intercept_errors on" not in conf


def test_nginx_sends_no_hsts_on_localhost_demo() -> None:
    # (S2) HSTS gắn với tên máy, không gắn với cổng: không được gửi trên bản demo localhost.
    conf = _nginx_conf()
    assert not re.search(r"^\s*add_header\s+Strict-Transport-Security", conf, re.MULTILINE)
    assert "(S2)" in conf


def test_edge_certificate_generated_at_runtime_into_volume() -> None:
    # (S1) Chứng chỉ không được tạo lúc build; script chạy khi container khởi động và ghi vào volume.
    dockerfile = (DEPLOY / "nginx" / "Dockerfile").read_text(encoding="utf-8")
    assert "openssl req" not in dockerfile
    assert "PRIVATE" not in dockerfile
    assert "40-generate-tls.sh" in dockerfile
    script = (DEPLOY / "nginx" / "40-generate-tls.sh").read_text(encoding="utf-8")
    assert "openssl req -x509" in script
    assert "-days" in script and "90" in script
    assert "subjectAltName=DNS:localhost,IP:127.0.0.1" in script
    assert "chmod 0600" in script
    compose = _compose()
    assert "edge_tls:/etc/nginx/tls" in compose["services"]["edge"]["volumes"]
    assert "edge_tls" in compose["volumes"]


def test_frontend_has_healthcheck() -> None:
    # (S3) Dịch vụ frontend phải có healthcheck để tổng số dịch vụ healthy là 5/5.
    frontend = _compose()["services"]["frontend"]
    assert "healthcheck" in frontend
    assert "8080" in " ".join(frontend["healthcheck"]["test"])


def test_backend_image_runs_as_non_root_and_excludes_env() -> None:
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^USER 10001:10001$", dockerfile, re.MULTILINE)
    dockerignore = (BACKEND / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in dockerignore
    assert ".env.*" in dockerignore


def test_no_secret_value_is_baked_into_dockerfiles() -> None:
    # Không có lệnh ARG/ENV/COPY/RUN nào đưa khóa hay mật khẩu vào image (chú thích được phép nhắc tên).
    for path in (BACKEND / "Dockerfile", FRONTEND / "Dockerfile", DEPLOY / "nginx" / "Dockerfile"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#"):
                continue
            assert not re.search(r"SECRET_KEY|POSTGRES_PASSWORD", line), (path, line)


def test_compose_requires_secrets_from_env_file_not_defaults() -> None:
    compose_text = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    assert "${SECRET_KEY:?" in compose_text
    assert "${POSTGRES_PASSWORD:?" in compose_text
    assert "iprm_dev_password" not in compose_text


ENTRYPOINT = BACKEND / "docker-entrypoint.sh"
GOOD_KEY = "a1b2c3d4" * 8  # 64 ký tự, không có mẫu từ khóa


@pytest.mark.skipif(shutil.which("sh") is None, reason="Bị chặn: không có sh để chạy entrypoint")
@pytest.mark.parametrize(
    "key",
    [
        None,
        "",
        "ngan-qua-32-ky-tu",
        "dev-only-" + "x" * 40,
        "change-me-" + "x" * 40,
        "thay-bang-gia-tri-tu-gen-secrets-xxxxxxxxxxxx",
        "replace-with-a-real-secret-key-value-here-1",
        "my-example-secret-key-value-for-testing-only",
    ],
)
def test_entrypoint_refuses_missing_short_or_placeholder_secret(key: str | None) -> None:
    env = {"PATH": "/usr/bin:/bin"}
    if key is not None:
        env["SECRET_KEY"] = key
    result = subprocess.run(
        ["sh", str(ENTRYPOINT), "echo", "da-chay"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 78, result.stderr
    assert "da-chay" not in result.stdout
    assert "Từ chối khởi động" in result.stderr
    if key:
        assert key not in result.stderr


@pytest.mark.skipif(shutil.which("sh") is None, reason="Bị chặn: không có sh để chạy entrypoint")
def test_entrypoint_starts_command_with_strong_secret() -> None:
    result = subprocess.run(
        ["sh", str(ENTRYPOINT), "echo", "da-chay"],
        env={"PATH": "/usr/bin:/bin", "SECRET_KEY": GOOD_KEY},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "da-chay"


def test_shell_scripts_are_forced_to_lf_endings() -> None:
    gitattributes = [
        (DEPLOY / ".gitattributes").read_text(encoding="utf-8"),
        (BACKEND / ".gitattributes").read_text(encoding="utf-8"),
    ]
    for text in gitattributes:
        assert "eol=lf" in text
