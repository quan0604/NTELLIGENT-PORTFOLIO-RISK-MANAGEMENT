"""Kiểm tra tĩnh cấu hình đóng gói (T17, cập nhật T17-IMP-2). Không cần Docker và không cần PostgreSQL.

Các ca khóa hành vi bảo mật và vận hành của bản demo:
- Chỉ Nginx publish cổng ra máy host, và chỉ trên 127.0.0.1; cổng đọc từ EDGE_HTTP_PORT/EDGE_HTTPS_PORT.
- Nginx giới hạn kích thước thân yêu cầu (5a) và chặn /docs, /openapi.json.
- Nginx có giới hạn tốc độ đăng nhập theo IP (5d), không làm đổi 429 của ứng dụng.
- Entrypoint từ chối SECRET_KEY mẫu hoặc yếu (5c), và không in giá trị khóa.
- Image backend chạy bằng uid không phải root và không chứa .env.
- Lịch dọn phiên được khai báo trong Compose (5b).
- T17-IMP-2: worker uvicorn + proxy tin cậy (mục 3, 5a), HSTS có công tắc (mục 4), giới hạn tài nguyên (5b),
  harness nguồn giá giả lập chỉ bật bằng tệp chồng (mục 8), cổng biên theo biến (mục 9), sao lưu (5e).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import json
import os
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
DEPLOY = REPO / "deploy"
BACKEND = REPO / "backend"
FRONTEND = REPO / "frontend"


def _compose() -> dict:
    return yaml.safe_load((DEPLOY / "compose.yaml").read_text(encoding="utf-8"))


def _nginx_template() -> str:
    return (DEPLOY / "nginx" / "default.conf.template").read_text(encoding="utf-8")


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


def _server_for_listen(conf: str, listen: str) -> str:
    blocks = [
        _location_block(conf[match.start():], "server {")
        for match in re.finditer(r"(?m)^server\s*\{", conf)
    ]
    matching = [block for block in blocks if re.search(rf"(?m)^\s*{re.escape(listen)}\s*$", block)]
    assert len(matching) == 1, f"Cần đúng một server có {listen}"
    return matching[0]


def _assert_forwarded_for(block: str) -> None:
    assert re.search(r"(?m)^\s*proxy_pass\s+\S+;", block)
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in block
    assert "proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;" not in block


def test_only_edge_publishes_host_ports_and_only_on_loopback() -> None:
    services = _compose()["services"]
    published = {name: svc.get("ports", []) for name, svc in services.items() if svc.get("ports")}
    assert set(published) == {"edge"}
    for mapping in published["edge"]:
        assert str(mapping).startswith("127.0.0.1:"), mapping


def test_edge_ports_come_from_environment_variables() -> None:
    # (mục 9) Hai project chạy song song không cần dừng nhau: cổng publish đọc từ EDGE_HTTP_PORT/EDGE_HTTPS_PORT.
    edge = _compose()["services"]["edge"]
    ports = [str(item) for item in edge["ports"]]
    assert "127.0.0.1:${EDGE_HTTP_PORT:-8080}:80" in ports
    assert "127.0.0.1:${EDGE_HTTPS_PORT:-8443}:443" in ports
    assert edge["environment"]["EDGE_HTTPS_PORT"] == "${EDGE_HTTPS_PORT:-8443}"
    # Chuyển hướng HTTP -> HTTPS dùng cùng cổng, không hard-code 8443.
    template = _nginx_template()
    assert re.search(r"return 301 https://\$host:\$\{EDGE_HTTPS_PORT\}\$request_uri;", template)
    assert "8443" not in template
    # ALLOWED_ORIGINS mặc định đi theo EDGE_HTTPS_PORT.
    compose_text = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    assert "${ALLOWED_ORIGINS:-https://localhost:${EDGE_HTTPS_PORT:-8443}}" in compose_text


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
    assert "app.maintenance purge-login-attempts" in command
    assert "sleep 3600" in command


def _worker_command() -> str:
    command = _compose()["services"]["worker"]["command"]
    assert command[:2] == ["sh", "-c"], command
    return command[2]


def test_worker_build_reports_runs_every_interval_from_environment() -> None:
    # Báo cáo queued được xử lý trong khoảng 10 giây (WORKER_REPORT_INTERVAL, mặc định 10), không chờ 300 giây.
    worker = _compose()["services"]["worker"]
    assert worker["environment"]["WORKER_REPORT_INTERVAL"] == "${WORKER_REPORT_INTERVAL:-10}"
    command = _worker_command()
    # Giá trị rỗng, không phải số hoặc 0 thì dùng 10 giây; không để sleep lỗi làm vòng lặp chạy không nghỉ.
    assert "iv=$${WORKER_REPORT_INTERVAL:-10}" in command
    assert "case $$iv in ''|*[!0-9]*|0) iv=10;; esac" in command
    assert "sleep $$iv" in command
    before_gate = command[: command.index("if [")]
    assert "--job build-reports" in before_gate


def test_worker_other_jobs_keep_300_second_cadence_and_build_reports_is_not_gated() -> None:
    # Ba job còn lại chỉ chạy khi đã qua 300 giây kể từ lần chạy nhóm trước.
    command = _worker_command()
    assert "-ge 300" in command
    gated = command[command.index("then") : command.index("fi;")]
    for job in ("summarize-news", "match-paper-orders", "evaluate-alerts"):
        assert f"--job {job}" in gated, job
    assert "--job build-reports" not in gated
    assert "sleep 300" not in command


def test_nginx_limits_body_size_to_64k_with_json_413() -> None:
    conf = _nginx_template()
    assert re.search(r"client_max_body_size\s+64k;", conf)
    assert "error_page 413" in conf
    assert '"payload_too_large"' in conf


IMPORT_LOCATION = "location ~ ^/api/v1/portfolios/[^/]+/imports$"


def test_nginx_raises_body_limit_to_3m_only_for_the_import_upload_path() -> None:
    # (IMP-3) Trần 3 MB chỉ cho POST tải lên nhập sao kê; mọi đường khác vẫn 64 KB ở cấp server.
    conf = _nginx_template()
    block = _location_block(conf, IMPORT_LOCATION)
    assert "client_max_body_size 3m;" in block
    assert "error_page 413 = @import_payload_too_large;" in block
    assert len(re.findall(r"client_max_body_size\s+3m;", conf)) == 1
    assert re.search(r"client_max_body_size\s+64k;", conf)
    assert len(re.findall(r"client_max_body_size", conf)) == 2


def test_nginx_import_location_matches_only_the_upload_path() -> None:
    conf = _nginx_template()
    start = conf.index(IMPORT_LOCATION) + len("location ~ ")
    pattern = conf[start : conf.index(" {", start)]
    assert pattern == r"^/api/v1/portfolios/[^/]+/imports$"
    assert re.match(pattern, "/api/v1/portfolios/0b1c/imports")
    assert not re.match(pattern, "/api/v1/portfolios/0b1c/imports/7f/commit")
    assert not re.match(pattern, "/api/v1/portfolios/0b1c/imports/")
    assert not re.match(pattern, "/api/v1/portfolios/0b1c/transactions")


def test_nginx_import_location_keeps_the_api_proxy_headers_and_json_413() -> None:
    conf = _nginx_template()
    import_block = _location_block(conf, IMPORT_LOCATION)
    api_block = _location_block(conf, "location /api/ {")
    proxy_lines = [line.strip() for line in api_block.splitlines() if line.strip().startswith("proxy_")]
    for line in proxy_lines:
        assert line in import_block, line
    named = _location_block(conf, "location @import_payload_too_large")
    assert "default_type application/json" in named
    assert '"code":"payload_too_large"' in named
    assert "vượt quá 3 MB" in named
    assert '"request_id":"$request_id"' in named


def test_nginx_blocks_api_documentation_routes() -> None:
    conf = _nginx_template()
    block = _location_block(conf, "location ~ ^/(docs|redoc|openapi")
    assert "return 404" in block
    assert "docs" in block and "openapi" in block


def test_nginx_redirects_http_to_https() -> None:
    conf = _nginx_template()
    assert "listen 80;" in conf
    assert "return 301 https://" in conf


def test_nginx_rate_limits_login_path_by_ip_with_nginx_429() -> None:
    conf = _nginx_template()
    assert re.search(r"limit_req_zone\s+\$binary_remote_addr\s+zone=login_by_ip", conf)
    block = _location_block(conf, "location = /api/v1/auth/login")
    assert "limit_req zone=login_by_ip" in block
    assert "limit_req_status 429" in block
    # SEC-02: mỗi nhóm endpoint có zone riêng; không dồn chung vào giới hạn đăng nhập.
    assert conf.count("limit_req zone=") == 4
    groups = {
        "auth_write_by_ip": "location ~ ^/api/v1/auth/(register|password-reset/request|password-reset/confirm)$ {",
        "imports_by_ip": "location ~ ^/api/v1/portfolios/[^/]+/imports$ {",
        "api_by_ip": "location /api/ {",
    }
    for zone, marker in groups.items():
        assert f"limit_req zone={zone}" in _location_block(conf, marker)


def test_nginx_429_uses_application_error_shape_and_retry_after() -> None:
    # (S4) 429 của Nginx phải có cùng định dạng lỗi với ứng dụng: code, message, details, request_id, retry_after_seconds.
    conf = _nginx_template()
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


def test_nginx_forwards_remote_addr_as_x_forwarded_for() -> None:
    # (mục 3) Nginx ghi đè X-Forwarded-For bằng $remote_addr, không nối thêm giá trị người gửi tự khai.
    https = _server_for_listen(_nginx_template(), "listen 443 ssl;")
    for marker in ("location /api/", "location = /api/v1/auth/login", IMPORT_LOCATION,
                   "location / {", "location = /api/v1/auth/google/callback {"):
        _assert_forwarded_for(_location_block(https, marker))


@pytest.mark.parametrize("mutation", ["missing", "append", "both", "no_proxy"])
def test_forwarded_for_check_rejects_bad_proxy_configuration(mutation: str) -> None:
    https = _server_for_listen(_nginx_template(), "listen 443 ssl;")
    block = _location_block(https, "location / {")
    good = "proxy_set_header X-Forwarded-For $remote_addr;"
    bad = "proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;"
    if mutation == "missing":
        block = block.replace(good, "")
    elif mutation == "append":
        block = block.replace(good, bad)
    elif mutation == "both":
        block = block.replace(good, good + "\n" + bad)
    else:
        block = block.replace("proxy_pass ", "disabled_proxy_pass ")
    with pytest.raises(AssertionError):
        _assert_forwarded_for(block)


def test_nginx_google_callback_locations_on_http_and_https() -> None:
    conf = _nginx_template()
    http = _server_for_listen(conf, "listen 80;")
    https = _server_for_listen(conf, "listen 443 ssl;")
    normal = _location_block(http, "location / {")
    assert "return 301 https://$host:${EDGE_HTTPS_PORT}$request_uri;" in normal
    for server in (http, https):
        for path in ("/api/v1/auth/google/callback", "/api/v1/auth/google/callback/"):
            block = _location_block(server, f"location = {path} {{")
            assert "access_log off;" in block
            assert "error_log /dev/null crit;" in block
            if server == http or path.endswith("/"):
                assert "return 404;" in block
                assert "$request_uri" not in block
                assert "proxy_pass " not in block
            else:
                assert "proxy_pass http://$api_upstream;" in block


def test_nginx_sends_no_hsts_by_default_and_has_a_switch() -> None:
    # (mục 4) Mặc định không gửi HSTS; công tắc EDGE_HSTS_MAX_AGE (0 là tắt) bật khi có tên miền tin cậy.
    template = _nginx_template()
    assert not re.search(r"^\s*add_header\s+Strict-Transport-Security", template, re.MULTILINE)
    assert "include /etc/nginx/conf.d/hsts.inc;" in template
    assert "EDGE_HSTS_MAX_AGE" in (DEPLOY / "nginx" / "45-hsts.sh").read_text(encoding="utf-8")
    assert _compose()["services"]["edge"]["environment"]["EDGE_HSTS_MAX_AGE"] == "${EDGE_HSTS_MAX_AGE:-0}"


@pytest.mark.skipif(shutil.which("sh") is None, reason="Bị chặn: không có sh để chạy script")
def test_hsts_switch_writes_header_only_when_positive(tmp_path: Path) -> None:
    """Hợp đồng HSTS: add_header luôn dùng $hsts_value; header chỉ có giá trị khi max-age > 0 VÀ host đã duyệt.

    Nginx không gửi header có giá trị rỗng. Vì vậy tệp hsts.inc luôn chứa directive, còn việc bật/tắt nằm ở
    map $host trong hsts-map.inc. Test cũ kiểm literal trong hsts.inc nên mâu thuẫn với SEC-02 (HSTS theo
    hostname); test này kiểm đúng hợp đồng và cả trường hợp max-age dương nhưng chưa có host duyệt.
    """
    script = DEPLOY / "nginx" / "45-hsts.sh"
    include_dir = tmp_path / "conf.d"
    include_dir.mkdir()

    def run(value: str, *, hosts: str | None = None, include_subdomains: str | None = None) -> tuple[str, str]:
        env = {"PATH": "/usr/bin:/bin", "HSTS_INCLUDE_DIR": str(include_dir), "EDGE_HSTS_MAX_AGE": value}
        if hosts is not None:
            env["EDGE_HSTS_HOSTS"] = hosts
        if include_subdomains is not None:
            env["EDGE_HSTS_INCLUDE_SUBDOMAINS"] = include_subdomains
        result = subprocess.run(
            ["sh", str(script)],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        return (
            (include_dir / "hsts.inc").read_text(encoding="utf-8"),
            (include_dir / "hsts-map.inc").read_text(encoding="utf-8"),
        )

    header = "add_header Strict-Transport-Security $hsts_value always;"

    # Tắt: không host nào có giá trị, dù có hostname được khai.
    off_inc, off_map = run("0", hosts="localhost")
    assert header in off_inc
    assert 'default "";' in off_map
    assert not re.search(r'^\s+\S+\s+"max-age', off_map, re.MULTILINE)

    # Bật cho hostname đã duyệt: default rỗng, riêng localhost có max-age.
    on_inc, on_map = run("31536000", hosts="localhost")
    assert header in on_inc
    assert 'default "";' in on_map
    assert 'localhost "max-age=31536000";' in on_map

    # Max-age dương nhưng chưa duyệt hostname: vẫn không gửi HSTS.
    _, no_host_map = run("31536000", hosts="")
    assert 'default "";' in no_host_map
    assert not re.search(r'^\s+\S+\s+"max-age', no_host_map, re.MULTILINE)

    # Chỉ thị phụ chỉ thêm khi được yêu cầu rõ ràng.
    _, sub_map = run("31536000", hosts="localhost", include_subdomains="true")
    assert 'localhost "max-age=31536000; includeSubDomains";' in sub_map

    # Hostname không hợp lệ bị bỏ, không chèn được cấu hình.
    _, bad_map = run("31536000", hosts="localhost,evil;host")
    assert "evil" not in bad_map


def test_edge_certificate_generated_at_runtime_into_volume() -> None:
    # (S1) Chứng chỉ không được tạo lúc build; script chạy khi container khởi động và ghi vào volume.
    dockerfile = (DEPLOY / "nginx" / "Dockerfile").read_text(encoding="utf-8")
    assert "openssl req" not in dockerfile
    assert "PRIVATE" not in dockerfile
    assert "40-generate-tls.sh" in dockerfile
    assert "45-hsts.sh" in dockerfile
    assert "default.conf.template" in dockerfile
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
    # UID 10001 lớn hơn SYS_UID_MAX nên không dùng --system (tránh cảnh báo useradd lúc build).
    assert "useradd --system" not in dockerfile
    dockerignore = (BACKEND / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in dockerignore
    assert ".env.*" in dockerignore


def test_backend_runs_multiple_workers_with_trusted_proxy_flags() -> None:
    # (mục 3 và 5a) uvicorn dùng WEB_CONCURRENCY (mặc định 2), tin proxy headers và chỉ tin địa chỉ cấu hình.
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    cmd_line = [line for line in dockerfile.splitlines() if line.startswith("CMD ")]
    assert len(cmd_line) == 1
    cmd = cmd_line[0]
    assert "--workers" in cmd and "${WEB_CONCURRENCY:-2}" in cmd
    assert "--proxy-headers" in cmd
    assert "--forwarded-allow-ips" in cmd and "${FORWARDED_ALLOW_IPS:-127.0.0.1}" in cmd
    # (DOT7) supervisor uvicorn giết worker sau 5 giây mặc định khi worker giữ GIL lâu; đặt 30 giây có biến cấu hình.
    assert "--timeout-worker-healthcheck" in cmd
    assert "${UVICORN_TIMEOUT_WORKER_HEALTHCHECK:-30}" in cmd
    backend_env = _compose()["services"]["backend"]["environment"]
    assert backend_env["WEB_CONCURRENCY"] == "${WEB_CONCURRENCY:-2}"
    assert backend_env["FORWARDED_ALLOW_IPS"] == "${FORWARDED_ALLOW_IPS:-${IPRM_API_SUBNET:-10.88.0.0/24}}"
    assert backend_env["UVICORN_TIMEOUT_WORKER_HEALTHCHECK"] == "${UVICORN_TIMEOUT_WORKER_HEALTHCHECK:-30}"


def test_trusted_proxy_network_contains_only_edge_and_backend() -> None:
    # (mục 3) Chỉ edge và backend nằm trên mạng được tin; container khác không giả được IP qua X-Forwarded-For.
    compose = _compose()
    services = compose["services"]
    network_of = {name: list(svc.get("networks", [])) for name, svc in services.items()}
    assert network_of["backend"] == ["iprm_data", "iprm_api"]
    assert network_of["edge"] == ["iprm_api", "iprm_web"]
    for name in ("postgres", "migrate", "maintenance", "frontend"):
        assert "iprm_api" not in network_of[name], name
    assert compose["networks"]["iprm_api"]["ipam"]["config"][0]["subnet"] == "${IPRM_API_SUBNET:-10.88.0.0/24}"


def test_services_have_memory_and_cpu_limits() -> None:
    # (mục 5b) Mỗi dịch vụ có giới hạn bộ nhớ và CPU.
    services = _compose()["services"]
    for name, service in services.items():
        limits = service.get("deploy", {}).get("resources", {}).get("limits", {})
        assert set(limits) >= {"cpus", "memory"}, name
        assert float(limits["cpus"]) > 0, name
        assert re.match(r"^\d+[MG]$", str(limits["memory"])), (name, limits["memory"])


def test_t18_stub_harness_is_opt_in_override_only() -> None:
    # (mục 8) Chỉ bật bằng tệp chồng; stack thường chạy app.main:app và không nhắc tới stub.
    base = (DEPLOY / "compose.yaml").read_text(encoding="utf-8")
    assert "stub_app" not in base
    assert "IPRM_PROVIDER_STUB:" not in base
    assert "app.testing" not in base
    assert "app.main:app" in (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    assert "testing" not in (BACKEND / "app" / "main.py").read_text(encoding="utf-8")
    override = (DEPLOY / "compose.t18-stub.yaml").read_text(encoding="utf-8")
    assert "app.testing.stub_app:app" in override
    assert "IPRM_PROVIDER_STUB" in override
    assert "stub-t18-" in override
    assert "IPRM_PROVIDER_STUB_LOG" in override
    assert "stub_state:/stub" in override
    assert "internal: true" in override
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    assert "chown 10001:10001 /stub" in dockerfile


def test_env_example_documents_new_operational_variables() -> None:
    text = (DEPLOY / ".env.example").read_text(encoding="utf-8")
    for name in (
        "WEB_CONCURRENCY",
        "UVICORN_TIMEOUT_WORKER_HEALTHCHECK",
        "LOGIN_HASH_CONCURRENCY",
        "FORWARDED_ALLOW_IPS",
        "EDGE_HSTS_MAX_AGE",
        "EDGE_HTTP_PORT",
        "EDGE_HTTPS_PORT",
        "IPRM_PROVIDER_STUB",
        "IPRM_PROVIDER_STUB_LOG",
        "IPRM_API_SUBNET",
        "WORKER_REPORT_INTERVAL",
    ):
        assert name in text, name


def test_gen_secrets_refuses_overwrite_without_force() -> None:
    sh_script = (DEPLOY / "gen-secrets.sh").read_text(encoding="utf-8")
    ps_script = (DEPLOY / "gen-secrets.ps1").read_text(encoding="utf-8")
    assert "--force" in sh_script
    assert "-Force" in ps_script
    assert "Không ghi đè" in sh_script and "Không ghi đè" in ps_script
    # Windows PowerShell 5.1 (.NET Framework) không có RandomNumberGenerator.Fill; dùng Create().GetBytes().
    assert "]::Fill(" not in ps_script
    assert "GetBytes($buffer)" in ps_script


@pytest.mark.skipif(shutil.which("sh") is None, reason="Bị chặn: không có sh để chạy gen-secrets")
def test_gen_secrets_requires_force_to_overwrite(tmp_path: Path) -> None:
    script = tmp_path / "gen-secrets.sh"
    shutil.copy2(DEPLOY / "gen-secrets.sh", script)
    env_file = tmp_path / ".env"
    env_file.write_text("OLD=1\n", encoding="utf-8")

    result = subprocess.run(
        ["sh", str(script)],
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    assert result.returncode != 0
    assert env_file.read_text(encoding="utf-8") == "OLD=1\n"
    assert "Không ghi đè" in result.stderr

    forced = subprocess.run(
        ["sh", str(script), "--force"],
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    if forced.returncode != 0 and "openssl" in forced.stderr:
        pytest.skip("Bị chặn: không có openssl để kiểm tra --force")
    assert forced.returncode == 0, forced.stderr
    content = env_file.read_text(encoding="utf-8")
    assert "OLD=1" not in content
    assert "SECRET_KEY=" in content and "POSTGRES_PASSWORD=" in content
    assert "SECRET_KEY=" not in result.stdout
    secret = [line.split("=", 1)[1] for line in content.splitlines() if line.startswith("SECRET_KEY=")][0]
    assert secret not in forced.stdout


def test_backup_scripts_use_pg_dump_custom_format() -> None:
    # (mục 5e) Sao lưu bằng pg_dump -Fc trong container postgres, ghi vào backups/ (đã .gitignore).
    sh_script = (DEPLOY / "backup.sh").read_text(encoding="utf-8")
    assert "pg_dump" in sh_script and "-Fc" in sh_script
    assert "backups/" in sh_script
    assert "backup.sh" in (DEPLOY / "backup.ps1").read_text(encoding="utf-8")
    assert "deploy/backups/" in (REPO / ".gitignore").read_text(encoding="utf-8")


def test_demo_scripts_cover_seed_and_flow_steps() -> None:
    # (mục 1) Lệnh seed nạp tài sản, giá mẫu và tạo quản trị viên; luồng demo đọc đủ bốn đường phân tích.
    seed = (DEPLOY / "demo-seed.sh").read_text(encoding="utf-8")
    assert "seed-assets --file app/market_data/data/asset_catalog.json" in seed
    assert "import-prices --file app/market_data/data/price_history_demo.csv --simulated" in seed
    assert "create-admin --email" in seed
    assert "ADMIN_PASSWORD" in seed
    flow = (DEPLOY / "demo-flow.ps1").read_text(encoding="utf-8")
    for token in ("/holdings", "/valuation", "/performance", "/allocation", "Idempotency-Key", "/auth/logout"):
        assert token in flow, token
    security = (DEPLOY / "kiem-tra-bao-mat.ps1").read_text(encoding="utf-8")
    assert "retry_after_seconds" in security
    assert "PASS" in security and "FAIL" in security


def test_demo_seed_ps1_sets_utf8_console_only_around_create_admin() -> None:
    # Đầu ra wsl là UTF-8. Với console OEM/ANSI, thông điệp "đã có tài khoản" không khớp và lần seed thứ hai thất bại.
    # Bảng mã UTF-8 được đặt trong khối try trước lệnh create-admin và khôi phục trong khối finally.
    text = (DEPLOY / "demo-seed.ps1").read_text(encoding="utf-8")
    assign = "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)"
    restore = "[Console]::OutputEncoding = $previousOutputEncoding"
    try_at = text.index("\ntry {\n")
    finally_at = text.index("\n} finally {\n")
    assert text.count(assign) == 1
    assert text.index("$previousOutputEncoding = [Console]::OutputEncoding") < try_at
    assert try_at < text.index(assign) < text.index("& wsl -d Ubuntu -e sh -c $create") < finally_at
    assert restore in text[finally_at:]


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


def test_compose_limits_login_hash_concurrency_and_backend_memory() -> None:
    # Tải đăng nhập đồng thời (T17-IMP-4): số lần băm song song mỗi tiến trình và trần bộ nhớ đi kèm.
    service = _compose()["services"]["backend"]
    assert service["environment"]["LOGIN_HASH_CONCURRENCY"] == "${LOGIN_HASH_CONCURRENCY:-1}"
    assert service["deploy"]["resources"]["limits"]["memory"] == "1024M"


def test_operational_scripts_pass_project_name_to_compose() -> None:
    # Hai project chạy song song: bốn script vận hành nhận tên project và truyền -p cho mọi lệnh compose.
    for name in ("demo-seed.sh", "backup.sh"):
        text = (DEPLOY / name).read_text(encoding="utf-8")
        assert "COMPOSE_PROJECT_NAME" in text, name
        assert "iprm-demo" in text, name
        assert 'docker compose -p "$project" -f compose.yaml' in text, name
    for name in ("demo-seed.ps1", "backup.ps1", "wait-healthy.ps1"):
        text = (DEPLOY / name).read_text(encoding="utf-8")
        assert "ProjectName" in text, name
        assert "COMPOSE_PROJECT_NAME" in text, name
    assert "-ProjectName" in (REPO / "README.md").read_text(encoding="utf-8")


def test_security_script_takes_project_name_and_passes_it_to_v2_checks() -> None:
    # Phần v2 (security-v2.py) phải trỏ đúng stack: -ProjectName mặc định giữ iprm-demo, truyền xuống --project.
    raw = (DEPLOY / "kiem-tra-bao-mat.ps1").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "tệp .ps1 có tiếng Việt phải giữ UTF-8 có BOM"
    text = raw.decode("utf-8-sig")
    assert '[string]$ProjectName = "iprm-demo"' in text
    assert '"--project" $ProjectName' in text
    assert '"--base-url" $origin' in text


def test_scripts_wait_for_healthy_and_report_duration() -> None:
    # Thời gian tới healthy có cách đo chính thức: in số giây, thoát khác 0 khi quá hạn.
    sh_script = (DEPLOY / "wait-healthy.sh").read_text(encoding="utf-8")
    assert "WAIT_HEALTHY_TIMEOUT_SECONDS" in sh_script
    assert "giây" in sh_script and "exit 1" in sh_script
    ps_script = (DEPLOY / "wait-healthy.ps1").read_text(encoding="utf-8")
    assert "wait-healthy.sh" in ps_script
    assert "TimeoutSeconds" in ps_script
    assert "--wait" in (REPO / "README.md").read_text(encoding="utf-8")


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
        encoding="utf-8",
        errors="replace",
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
        encoding="utf-8",
        errors="replace",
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


def test_package_version_uses_export_subst_and_keeps_format_placeholders() -> None:
    # (T20-IMP-2) Gói bản nộp: .gitattributes gốc khai báo export-subst cho VERSION; repo giữ hai chỗ $Format:.
    attributes = [line.strip() for line in (REPO / ".gitattributes").read_text(encoding="utf-8").splitlines()]
    assert "VERSION export-subst" in attributes
    version = (REPO / "VERSION").read_text(encoding="utf-8")
    assert version.count("$Format:") == 2
    assert "commit: $Format:%H$" in version
    assert "date: $Format:%cI$" in version
    # Không có %D: tên ref làm cùng một commit cho SHA-256 khác nhau giữa các clone, gói không tái lập được.
    assert "%D" not in version


def test_package_scripts_use_git_archive_and_exclude_internal_folders() -> None:
    # (T20-IMP-2) Hai script đóng gói: nhận thư mục đầu ra và ref, dùng git archive, loại hai thư mục nội bộ,
    # không push và không tag.
    sh_script = (DEPLOY / "make-package.sh").read_text(encoding="utf-8")
    ps_script = (DEPLOY / "make-package.ps1").read_bytes().decode("utf-8")
    assert ps_script.startswith("﻿")
    assert "-o|--out-dir)" in sh_script
    assert "[string]$OutDir" in ps_script
    assert "[string]$Ref" in ps_script
    for text in (sh_script, ps_script):
        assert "archive" in text and "--format=zip" in text
        assert ":(exclude)Ke_hoach_phan_cong" in text and ":(exclude).github" in text
        assert ":(exclude)" in text
        assert "git push" not in text
        assert "git tag" not in text


def test_package_doc_exists_and_readme_links_to_it() -> None:
    doc = (REPO / "docs" / "tv2" / "goi-nop.md").read_text(encoding="utf-8")
    for token in ("make-package.ps1", "make-package.sh", "SHA256SUMS", "MANIFEST.txt", "VERSION", "Ke_hoach_phan_cong"):
        assert token in doc, token
    assert "docs/tv2/goi-nop.md" in (REPO / "README.md").read_text(encoding="utf-8")


def _merge_dicts(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = value
    return merged


def _resolve_compose_value(raw: object, env: dict[str, str]) -> str:
    text = str(raw)

    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        op = match.group(2)
        default = match.group(3)
        if op == ":-":
            return env[name] if env.get(name) else default
        return env[name] if name in env else default

    return re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(:-|-)([^}]*)\}", _replace, text)


def _select_ui_from_dockerfile(build_args: dict[str, str], dockerfile_text: str) -> str:
    assert 'if [ "$VITE_UI_V2" = "true" ]; then VITE_UI=v2' in dockerfile_text
    assert 'elif [ "$VITE_UI_V2" = "false" ]; then VITE_UI=v1' in dockerfile_text
    assert 'else VITE_UI="$VITE_UI" npm run build; fi' in dockerfile_text
    vite_ui_v2 = build_args.get("VITE_UI_V2", "")
    vite_ui = build_args.get("VITE_UI")
    if vite_ui is None:
        match = re.search(r"^ARG VITE_UI=(\S+)$", dockerfile_text, re.MULTILINE)
        vite_ui = match.group(1) if match else ""
    if vite_ui_v2 == "true":
        return "v2"
    if vite_ui_v2 == "false":
        return "v1"
    return vite_ui


def _merged_frontend_build_args(compose_files: tuple[str, ...], env: dict[str, str]) -> dict[str, str]:
    merged: dict = {}
    for filename in compose_files:
        data = yaml.safe_load((DEPLOY / filename).read_text(encoding="utf-8"))
        merged = _merge_dicts(merged, data)
    raw_args = merged["services"]["frontend"]["build"].get("args", {})
    return {k: _resolve_compose_value(v, env) for k, v in raw_args.items()}


def test_v3_compose_selects_v3_without_legacy_override() -> None:
    dockerfile_text = (FRONTEND / "Dockerfile").read_text(encoding="utf-8")
    v3_stacks = (
        ("compose.yaml", "compose.v3.yaml"),
        ("compose.yaml", "compose.mail.yaml", "compose.v3.yaml", "compose.v3.mail.yaml"),
    )
    for stack in v3_stacks:
        for env in ({}, {"VITE_UI_V2": "true"}, {"VITE_UI_V2": "false"}):
            args = _merged_frontend_build_args(stack, env)
            assert _select_ui_from_dockerfile(args, dockerfile_text) == "v3", (stack, env, args)
            assert args.get("VITE_UI") == "v3", (stack, env, args)
            assert args.get("VITE_UI_V2", "") == "", (stack, env, args)

    # Cấu hình gốc V1/V2 giữ nguyên hành vi mặc định V2 và legacy=false -> V1.
    assert _select_ui_from_dockerfile(_merged_frontend_build_args(("compose.yaml",), {}), dockerfile_text) == "v2"
    assert (
        _select_ui_from_dockerfile(
            _merged_frontend_build_args(("compose.yaml",), {"VITE_UI_V2": "false"}),
            dockerfile_text,
        )
        == "v1"
    )


class _StagingLoader(yaml.SafeLoader):
    pass


def _construct_staging_tag(loader: yaml.SafeLoader, node: yaml.Node):
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node, deep=True)
    return loader.construct_scalar(node)


_StagingLoader.add_constructor("!override", _construct_staging_tag)
_StagingLoader.add_constructor("!reset", _construct_staging_tag)


def test_staging_requires_isolated_images_networks_and_tls() -> None:
    staging = yaml.load((DEPLOY / "compose.v3.staging.yaml").read_text(encoding="utf-8"), Loader=_StagingLoader)
    services = staging["services"]
    assert set(services) == {"postgres", "migrate", "backend", "worker", "maintenance", "feed", "frontend", "edge"}
    assert services["feed"]["environment"]["IPRM_FEED_MODE"] == "simulated"
    assert services["backend"]["environment"].get("UVICORN_ACCESS_LOG") == "false"
    assert "access_log off;" in str(services["edge"]["command"])
    assert "error_log /dev/null crit;" in str(services["edge"]["command"])
    assert services["backend"]["environment"]["IPRM_AI_PROVIDER"] == "stub"
    assert services["edge"]["volumes"][0]["read_only"] is True
    assert services["edge"]["volumes"][0]["bind"]["create_host_path"] is False
    assert "40-generate-tls" not in str(services["edge"]["command"])
    assert set(staging["networks"]) == {"iprm_api", "iprm_data", "iprm_web"}
    for network in staging["networks"].values():
        assert "IPRM_STAGING_" in network["ipam"]["config"][0]["subnet"]
        assert not network.get("external", False)


def _staging_test_env(tmp_path: Path) -> dict[str, str]:
    # Chỉ truyền biến hệ điều hành cần cho Docker CLI và dữ liệu giả, tránh .env website.
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "SYSTEMROOT", "USERPROFILE", "HOME", "DOCKER_CONFIG", "PATHEXT", "TEMP", "TMP") if key in os.environ}
    env.update({
        "SECRET_KEY": "f11-test-only-" + "a" * 40,
        "POSTGRES_PASSWORD": "f11-test-only-password",
        "IPRM_STAGING_PUBLIC_BASE_URL": "https://staging.example.invalid",
        "IPRM_STAGING_HTTPS_PORT": "19571",
        "IPRM_STAGING_TLS_DIR": str(tmp_path),
        "IPRM_STAGING_API_SUBNET": "10.233.41.0/24",
        "IPRM_STAGING_DATA_SUBNET": "10.233.42.0/24",
        "IPRM_STAGING_WEB_SUBNET": "10.233.43.0/24",
        "IPRM_STAGING_SMTP_URL": "smtp://sandbox.invalid:587",
        "IPRM_STAGING_SMTP_PASSWORD": "fake-only",
        "IPRM_FEED_MODE": "live", "IPRM_AI_PROVIDER": "paid", "ANTHROPIC_API_KEY": "fake-only",
        "TWELVE_DATA_API_KEY": "fake-only", "UVICORN_ACCESS_LOG": "true",
        "IPRM_GOOGLE_CLIENT_ID": "unrelated-fake", "IPRM_SMTP_URL": "smtp://unrelated.invalid",
        "VITE_UI_V2": "true",
    })
    for index, service in enumerate(("BACKEND", "FRONTEND", "EDGE", "POSTGRES"), start=1):
        env[f"IPRM_STAGING_{service}_IMAGE"] = f"registry.invalid/iprm/{service.lower()}@sha256:" + str(index) * 64
    return env


def _staging_compose_config(
    tmp_path: Path, env: dict[str, str], env_file_text: str = ""
) -> subprocess.CompletedProcess[str]:
    docker = shutil.which("docker")
    if docker is None:
        pytest.skip("Cần Docker Compose để kiểm cấu hình hợp nhất")
    empty = tmp_path / "empty.env"
    empty.write_text(env_file_text, encoding="utf-8")
    return subprocess.run(
        [docker, "compose", "--env-file", str(empty), "-p", "iprm-f11-config-test",
         "-f", str(DEPLOY / "compose.yaml"), "-f", str(DEPLOY / "compose.v3.yaml"),
         "-f", str(DEPLOY / "compose.v3.staging.yaml"), "config", "--format", "json"],
        cwd=DEPLOY, env=env, capture_output=True, text=True, encoding="utf-8", check=False,
    )


def test_staging_compose_effective_configuration(tmp_path: Path) -> None:
    env = _staging_test_env(tmp_path)
    result = _staging_compose_config(tmp_path, env)
    assert result.returncode == 0, result.stderr
    config = json.loads(result.stdout)
    services = config["services"]
    assert set(services) == {"postgres", "migrate", "backend", "worker", "maintenance", "feed", "frontend", "edge"}
    for name, service in services.items():
        assert "@sha256:" in service["image"], name
        assert "build" not in service, name
        assert service.get("pull_policy") == "never", name
        assert bool(service.get("ports")) == (name == "edge"), name
    ports = services["edge"]["ports"]
    assert len(ports) == 1
    assert ports[0]["host_ip"] == "127.0.0.1" and ports[0]["target"] == 443
    assert str(ports[0]["published"]) == env["IPRM_STAGING_HTTPS_PORT"]
    assert services["feed"]["environment"]["IPRM_FEED_MODE"] == "simulated"
    for name in ("backend", "worker"):
        assert services[name]["environment"]["IPRM_AI_PROVIDER"] == "stub"
        assert not services[name]["environment"].get("ANTHROPIC_API_KEY")
        assert not services[name]["environment"].get("TWELVE_DATA_API_KEY")
    assert services["backend"]["environment"]["UVICORN_ACCESS_LOG"] == "false"
    assert services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] == env["IPRM_STAGING_PUBLIC_BASE_URL"]
    assert services["backend"]["environment"]["ALLOWED_ORIGINS"] == env["IPRM_STAGING_PUBLIC_BASE_URL"]
    assert services["backend"]["environment"]["FORWARDED_ALLOW_IPS"] == env["IPRM_STAGING_API_SUBNET"]
    assert services["backend"]["environment"]["IPRM_SMTP_URL"] == env["IPRM_STAGING_SMTP_URL"]
    assert not services["backend"]["environment"].get("IPRM_GOOGLE_CLIENT_ID")
    tls = [v for v in services["edge"]["volumes"] if v["target"] == "/etc/nginx/tls"]
    assert len(tls) == 1 and tls[0]["type"] == "bind" and tls[0]["read_only"]
    assert tls[0]["bind"]["create_host_path"] is False
    for name, key in (("iprm_api", "API"), ("iprm_data", "DATA"), ("iprm_web", "WEB")):
        assert config["networks"][name]["ipam"]["config"][0]["subnet"] == env[f"IPRM_STAGING_{key}_SUBNET"]
        assert not config["networks"][name].get("external", False)


def test_staging_compose_rejects_missing_image(tmp_path: Path) -> None:
    env = _staging_test_env(tmp_path)
    del env["IPRM_STAGING_BACKEND_IMAGE"]
    result = _staging_compose_config(tmp_path, env)
    assert result.returncode != 0
    assert "IPRM_STAGING_BACKEND_IMAGE" in result.stderr


def test_staging_merged_config_clears_provider_keys_for_every_service(tmp_path: Path) -> None:
    # F11-FIX1: migrate/maintenance kế thừa *backend-env từ compose.yaml, nên khóa đặt qua
    # biến OS lẫn env-file cố tình đều không được lọt vào cấu hình hợp nhất của bất kỳ service nào.
    env = _staging_test_env(tmp_path)
    env["TWELVE_DATA_API_KEY"] = "fake-twelve-from-os-env"
    result = _staging_compose_config(
        tmp_path,
        env,
        env_file_text="TWELVE_DATA_API_KEY=fake-twelve-from-env-file\nANTHROPIC_API_KEY=fake-anthropic-from-env-file\n",
    )
    assert result.returncode == 0, result.stderr
    config = json.loads(result.stdout)
    for name, service in config["services"].items():
        service_env = service.get("environment") or {}
        assert not service_env.get("TWELVE_DATA_API_KEY"), name
        assert not service_env.get("ANTHROPIC_API_KEY"), name
    # Stdout thô của `compose config` vẫn chứa anchor x-* đã nội suy; runbook cấm in
    # toàn bộ config này và chỉ pipe vào preflight, nên không khẳng định trên stdout thô.


_PREFLIGHT_PROJECT = "iprm-staging-test"
_PREFLIGHT_ORIGIN = "https://staging.example.invalid"
_FAKE_SECRET = "FAKE-SECRET-DO-NOT-PRINT-0123456789"
_FAKE_TWELVE = "FAKE-TWELVE-DO-NOT-PRINT-0123456789"


def _valid_staging_config() -> dict:
    digest = "a" * 64

    def service(image_suffix: str, environment: dict[str, str] | None = None) -> dict:
        return {
            "image": f"registry.invalid/iprm/{image_suffix}@sha256:{digest}",
            "pull_policy": "never",
            "environment": {"SECRET_KEY": _FAKE_SECRET, "TWELVE_DATA_API_KEY": "", **(environment or {})},
        }

    backend_env = {
        "IPRM_PUBLIC_BASE_URL": _PREFLIGHT_ORIGIN,
        "ALLOWED_ORIGINS": _PREFLIGHT_ORIGIN,
        "COOKIE_SECURE": "true",
        "UVICORN_ACCESS_LOG": "false",
        "FORWARDED_ALLOW_IPS": "10.233.41.0/24",
        "IPRM_GOOGLE_CLIENT_ID": "",
        "IPRM_GOOGLE_CLIENT_SECRET": "",
        "IPRM_AI_PROVIDER": "stub",
        "ANTHROPIC_API_KEY": "",
    }
    services = {
        "postgres": service("postgres"),
        "migrate": service("backend"),
        "backend": service("backend", backend_env),
        "worker": service("backend", {"IPRM_AI_PROVIDER": "stub", "ANTHROPIC_API_KEY": ""}),
        "maintenance": service("backend"),
        "feed": service("backend", {"IPRM_FEED_MODE": "simulated"}),
        "frontend": service("frontend"),
        "edge": service("edge"),
    }
    services["edge"]["ports"] = [{"host_ip": "127.0.0.1", "published": "19571", "target": 443}]
    services["edge"]["volumes"] = [
        {"type": "bind", "target": "/etc/nginx/tls", "read_only": True, "bind": {"create_host_path": False}}
    ]
    return {
        "name": _PREFLIGHT_PROJECT,
        "services": services,
        "volumes": {
            "iprm_demo_pgdata": {"name": f"{_PREFLIGHT_PROJECT}_iprm_demo_pgdata"},
            "iprm_reports": {"name": f"{_PREFLIGHT_PROJECT}_iprm_reports"},
        },
        "networks": {
            "iprm_api": {"name": f"{_PREFLIGHT_PROJECT}_iprm_api", "ipam": {"config": [{"subnet": "10.233.41.0/24"}]}},
            "iprm_data": {"name": f"{_PREFLIGHT_PROJECT}_iprm_data", "ipam": {"config": [{"subnet": "10.233.42.0/24"}]}},
            "iprm_web": {"name": f"{_PREFLIGHT_PROJECT}_iprm_web", "ipam": {"config": [{"subnet": "10.233.43.0/24"}]}},
        },
    }


def _run_preflight(config: dict, project: str = _PREFLIGHT_PROJECT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(DEPLOY / "staging_preflight.py"), "--project", project],
        input=json.dumps(config),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
        timeout=30,
    )


def test_preflight_accepts_valid_staging_config() -> None:
    result = _run_preflight(_valid_staging_config())
    assert result.returncode == 0, result.stderr
    assert _FAKE_SECRET not in result.stdout + result.stderr


@pytest.mark.parametrize(
    "mutation",
    [
        "image_tag",
        "image_no_digest",
        "image_short_digest",
        "image_upper_digest",
        "origin_http",
        "origin_path",
        "origin_trailing_slash",
        "origin_query",
        "origin_fragment",
        "origin_userinfo",
        "origin_no_host",
        "google_only_id",
        "google_only_secret",
        "project_inherited_demo",
        "project_mismatch",
        "volume_wrong_project",
        "twelve_migrate",
        "twelve_maintenance",
        "twelve_feed",
        "twelve_backend",
        "anthropic_worker",
        "build_present",
        "pull_policy_build",
        "feed_live",
        "edge_port_not_loopback",
    ],
)
def test_preflight_rejects_unsafe_staging_config(mutation: str) -> None:
    config = _valid_staging_config()
    services = config["services"]
    project = _PREFLIGHT_PROJECT
    if mutation == "image_tag":
        services["backend"]["image"] = "registry.invalid/iprm/backend:latest"
    elif mutation == "image_no_digest":
        services["backend"]["image"] = "registry.invalid/iprm/backend"
    elif mutation == "image_short_digest":
        services["backend"]["image"] = "registry.invalid/iprm/backend@sha256:" + "a" * 63
    elif mutation == "image_upper_digest":
        services["backend"]["image"] = "registry.invalid/iprm/backend@sha256:" + "A" * 64
    elif mutation == "origin_http":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = "http://staging.example.invalid"
    elif mutation == "origin_path":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = _PREFLIGHT_ORIGIN + "/login"
    elif mutation == "origin_trailing_slash":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = _PREFLIGHT_ORIGIN + "/"
    elif mutation == "origin_query":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = _PREFLIGHT_ORIGIN + "?x=1"
    elif mutation == "origin_fragment":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = _PREFLIGHT_ORIGIN + "#frag"
    elif mutation == "origin_userinfo":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = "https://user@" + _PREFLIGHT_ORIGIN.removeprefix("https://")
    elif mutation == "origin_no_host":
        services["backend"]["environment"]["IPRM_PUBLIC_BASE_URL"] = "https:///login"
    elif mutation == "google_only_id":
        services["backend"]["environment"]["IPRM_GOOGLE_CLIENT_ID"] = _FAKE_SECRET
    elif mutation == "google_only_secret":
        services["backend"]["environment"]["IPRM_GOOGLE_CLIENT_SECRET"] = _FAKE_SECRET
    elif mutation == "project_inherited_demo":
        # Quên -p: compose.yaml đặt name=iprm-demo; volume/network cũng theo tiền tố đó.
        config["name"] = "iprm-demo"
    elif mutation == "project_mismatch":
        config["name"] = "iprm-other-project"
    elif mutation == "volume_wrong_project":
        config["volumes"]["iprm_demo_pgdata"]["name"] = "iprm-demo_iprm_demo_pgdata"
    elif mutation in ("twelve_migrate", "twelve_maintenance", "twelve_feed", "twelve_backend"):
        services[mutation.removeprefix("twelve_")]["environment"]["TWELVE_DATA_API_KEY"] = _FAKE_TWELVE
    elif mutation == "anthropic_worker":
        services["worker"]["environment"]["ANTHROPIC_API_KEY"] = _FAKE_SECRET
    elif mutation == "build_present":
        services["frontend"]["build"] = {"context": "../frontend"}
    elif mutation == "pull_policy_build":
        services["backend"]["pull_policy"] = "build"
    elif mutation == "feed_live":
        services["feed"]["environment"]["IPRM_FEED_MODE"] = "live"
    elif mutation == "edge_port_not_loopback":
        services["edge"]["ports"][0]["host_ip"] = "0.0.0.0"
    result = _run_preflight(config, project=project)
    assert result.returncode != 0, mutation
    assert "FAILED" in result.stderr, mutation
    assert _FAKE_SECRET not in result.stdout + result.stderr, mutation
    assert _FAKE_TWELVE not in result.stdout + result.stderr, mutation


@pytest.mark.parametrize("project", ["", "iprm-demo"])
def test_preflight_rejects_empty_or_demo_expected_project(project: str) -> None:
    config = _valid_staging_config()
    if project == "iprm-demo":
        config["name"] = "iprm-demo"
    result = _run_preflight(config, project=project)
    assert result.returncode != 0
    assert "FAILED" in result.stderr


def test_preflight_rejects_malformed_json_without_echoing_input() -> None:
    result = subprocess.run(
        [sys.executable, str(DEPLOY / "staging_preflight.py"), "--project", _PREFLIGHT_PROJECT],
        input=f"{_FAKE_SECRET} không-phải-json",
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
        timeout=30,
    )
    assert result.returncode != 0
    assert "FAILED" in result.stderr
    assert _FAKE_SECRET not in result.stdout + result.stderr


def test_runbook_invokes_preflight_before_mutating_compose_commands() -> None:
    # Preflight phải nằm trong đường thực thi: wrapper dc() chặn lệnh ghi và mục khởi động
    # gọi tường minh trước dc up đầu tiên, không còn snippet python tùy chọn rời rạc.
    text = (REPO / "docs" / "v3" / "trien-khai.md").read_text(encoding="utf-8")
    assert (DEPLOY / "staging_preflight.py").is_file()
    assert "deploy/staging_preflight.py" in text
    assert "dc config --format json | python3 -c" not in text
    wrapper = text[text.index("dc() {") : text.index("\n}\n", text.index("dc() {"))]
    assert "staging_preflight" in wrapper
    for verb in ("up", "pull", "build"):
        assert verb in wrapper, verb
    startup = text.split("### 2. Khởi động có kiểm soát", 1)[1].split("### Tín hiệu", 1)[0]
    assert startup.index("staging_preflight") < startup.index("dc up")
    assert text.index("staging_preflight") < text.index("dc up")


# ---------------------------------------------------------------------------
# F11-FIX2: hành vi fail-closed của wrapper dc() bằng bash + stub docker/python3.
# Wrapper được trích nguyên văn từ runbook; preflight chạy thật; docker là stub
# ghi log (đường dẫn được bake vào stub vì wrapper dùng `env -i`).
# ---------------------------------------------------------------------------

def _find_bash() -> str | None:
    for candidate in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
        if Path(candidate).is_file():
            return candidate
    return shutil.which("bash")


_BASH = _find_bash()
_MUTATING_VERBS = {"up", "pull", "build", "run", "create", "exec", "down", "rm", "stop", "restart", "kill"}


def _msys_path(path: Path) -> str:
    text = path.as_posix()
    if len(text) >= 3 and text[1] == ":":
        return "/" + text[0].lower() + text[2:]
    return text


def _dc_wrapper_functions() -> str:
    text = (REPO / "docs" / "v3" / "trien-khai.md").read_text(encoding="utf-8")
    start = text.index("staging_preflight() {")
    end = text.index("\nstaging_preflight\n", start)
    return text[start:end] + "\n"


def _write_dc_stubs(tmp_path: Path, config_text: str, config_exit: int = 0, backup_dir: Path | None = None) -> dict:
    stubbin = tmp_path / "stubbin"
    stubbin.mkdir(parents=True, exist_ok=True)
    config_file = tmp_path / "compose-config.json"
    config_file.write_text(config_text, encoding="utf-8", newline="\n")
    log_file = tmp_path / "docker-calls.log"
    log_file.write_text("", encoding="utf-8")
    tarball = ""
    copied = f': > "{_msys_path(tmp_path)}/db.dump.copied"'
    if backup_dir is not None:
        tarball = f'tar -cf "{_msys_path(backup_dir)}/reports.tar" --files-from /dev/null 2>/dev/null; '
        copied = f': > "{_msys_path(backup_dir)}/db.dump"'
    docker_stub = f"""#!/bin/sh
verb=none
for a in "$@"; do
  case "$a" in
    up|pull|build|run|create|exec|down|rm|stop|restart|kill|ps|config|logs|inspect|cp|volume)
      if [ "$verb" = none ]; then verb="$a"; fi ;;
  esac
done
printf 'verb=%s args=%s\\n' "$verb" "$*" >> "{_msys_path(log_file)}"
case " $* " in
  *" volume inspect "*) echo "{_PREFLIGHT_PROJECT}" ;;
  *" inspect "*"com.docker.compose.project"*) echo "{_PREFLIGHT_PROJECT}" ;;
  *" inspect "*"Mounts"*) echo "{_PREFLIGHT_PROJECT}_iprm_demo_pgdata" ;;
  *" inspect "*"Config.Image"*) echo "{_BAKED_CONTAINER_IMAGE}" ;;
  *" ps -q "*) echo "fake-pg-id" ;;
  *" exec "*"current_database"*) echo "iprm" ;;
  *" config "*) cat "{_msys_path(config_file)}"; exit {config_exit} ;;
  *" cp "*) {copied} ;;
  *" run "*) {tarball}exit 0 ;;
esac
exit 0
"""
    # _BAKED_CONTAINER_IMAGE được thay ở ca backup; mặc định trả image hợp lệ.
    docker_stub = docker_stub.replace("{_BAKED_CONTAINER_IMAGE}", "registry.invalid/iprm/postgres@sha256:" + "4" * 64)
    (stubbin / "docker").write_text(docker_stub, encoding="utf-8", newline="\n")
    (stubbin / "python3").write_text(
        f'#!/bin/sh\nexec "{sys.executable.replace(chr(92), "/")}" "$@"\n', encoding="utf-8", newline="\n"
    )
    stage_env = tmp_path / "stage.env"
    stage_env.write_text("", encoding="utf-8")
    if _BASH is not None:
        subprocess.run(
            [_BASH, "-c", f"chmod +x '{_msys_path(stubbin / 'docker')}' '{_msys_path(stubbin / 'python3')}'"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
    header = (
        f'export REPO="{REPO.as_posix()}"\n'
        f'export PROJECT="{_PREFLIGHT_PROJECT}"\n'
        f'export STAGE_ENV="{_msys_path(stage_env)}"\n'
        f'export PATH="{_msys_path(stubbin)}:$PATH"\n'
    )
    return {"harness": header + _dc_wrapper_functions(), "log": log_file, "stubbin": stubbin}


_BAKED_CONTAINER_IMAGE = "registry.invalid/iprm/postgres@sha256:" + "4" * 64


def _run_dc_body(tmp_path: Path, body: str, *, config_text: str, config_exit: int = 0,
                 project: str = _PREFLIGHT_PROJECT, backup_dir: Path | None = None) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    paths = _write_dc_stubs(tmp_path, config_text, config_exit=config_exit, backup_dir=backup_dir)
    if project != _PREFLIGHT_PROJECT:
        paths["harness"] = paths["harness"].replace(f'export PROJECT="{_PREFLIGHT_PROJECT}"', f'export PROJECT="{project}"')
    script = tmp_path / "scenario.sh"
    script.write_text(paths["harness"] + body + "\n", encoding="utf-8", newline="\n")
    if _BASH is not None:
        subprocess.run([_BASH, "-c", f"chmod +x '{_msys_path(script)}'"], capture_output=True, timeout=30, check=False)
    result = subprocess.run(
        [_BASH, str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60, check=False,
    )
    calls = [line.split(" ", 1)[0].removeprefix("verb=") for line in paths["log"].read_text(encoding="utf-8").splitlines()]
    return result, calls


def _marker(stdout: str, name: str) -> str:
    match = re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}=(\S+)", stdout)
    if match is None:
        raise AssertionError(f"Không thấy marker {name} trong stdout: {stdout[:500]}")
    return match.group(1)


_BAD_CONFIG = "not-json{{"


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
@pytest.mark.parametrize(
    "command",
    ["dc up -d postgres", "dc exec -T postgres true", "dc down", "dc pull postgres", "dc build postgres"],
)
def test_dc_mutating_blocked_without_errex_when_preflight_fails(tmp_path: Path, command: str) -> None:
    # Không set -e: wrapper phải tự trả lỗi và không gọi lệnh Compose có tác động.
    result, calls = _run_dc_body(tmp_path, f"{command}; echo DC_RC=$?", config_text=_BAD_CONFIG)
    assert _marker(result.stdout, "DC_RC") != "0"
    assert not (set(calls) & _MUTATING_VERBS), calls


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
def test_dc_mutating_blocked_with_errex_when_preflight_fails(tmp_path: Path) -> None:
    result, calls = _run_dc_body(tmp_path, "set -e\ndc up -d postgres\necho SHOULD_NOT_PRINT", config_text=_BAD_CONFIG)
    assert result.returncode != 0
    assert "SHOULD_NOT_PRINT" not in result.stdout
    assert not (set(calls) & _MUTATING_VERBS), calls


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
@pytest.mark.parametrize(
    "body",
    [
        "if dc up -d postgres; then echo ALLOWED; else echo BLOCKED; fi",
        "dc up -d postgres && echo ALLOWED || echo BLOCKED",
        "if staging_preflight; then echo ALLOWED; else echo BLOCKED; fi",
    ],
)
def test_dc_mutating_blocked_in_condition_contexts(tmp_path: Path, body: str) -> None:
    # Trong điều kiện, errexit bị tắt bên trong hàm: wrapper vẫn phải fail-closed.
    result, calls = _run_dc_body(tmp_path, body, config_text=_BAD_CONFIG)
    assert "BLOCKED" in result.stdout
    assert "ALLOWED" not in result.stdout
    assert not (set(calls) & _MUTATING_VERBS), calls


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
def test_dc_mutating_blocked_in_command_substitution(tmp_path: Path) -> None:
    result, calls = _run_dc_body(tmp_path, "out=$(dc exec -T postgres true); echo DC_RC=$?", config_text=_BAD_CONFIG)
    assert _marker(result.stdout, "DC_RC") != "0"
    assert not (set(calls) & _MUTATING_VERBS), calls
    result2, calls2 = _run_dc_body(
        tmp_path, "set -e\nout=$(dc exec -T postgres true)\necho SHOULD_NOT_PRINT", config_text=_BAD_CONFIG
    )
    assert result2.returncode != 0
    assert "SHOULD_NOT_PRINT" not in result2.stdout
    assert not (set(calls2) & _MUTATING_VERBS), calls2


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
@pytest.mark.parametrize("config_text,config_exit", [("", 0), (_BAD_CONFIG, 0), ("", 3), (_BAD_CONFIG, 3)])
def test_dc_mutating_blocked_when_compose_config_empty_or_failing(
    tmp_path: Path, config_text: str, config_exit: int
) -> None:
    # Lỗi của từng phần pipeline (docker compose config) đều phải chặn lệnh có tác động.
    result, calls = _run_dc_body(
        tmp_path, "dc up -d postgres; echo DC_RC=$?", config_text=config_text, config_exit=config_exit
    )
    assert _marker(result.stdout, "DC_RC") != "0"
    assert not (set(calls) & _MUTATING_VERBS), calls


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
def test_dc_mutating_allowed_and_readonly_passthrough_when_preflight_passes(tmp_path: Path) -> None:
    valid = json.dumps(_valid_staging_config())
    result, calls = _run_dc_body(tmp_path, "dc up -d postgres; echo DC_RC=$?", config_text=valid)
    assert _marker(result.stdout, "DC_RC") == "0"
    assert "up" in calls
    result, calls = _run_dc_body(tmp_path, "dc exec -T postgres true; echo DC_RC=$?", config_text=valid)
    assert _marker(result.stdout, "DC_RC") == "0"
    assert "exec" in calls
    # Thông báo preflight nằm ở stderr: stdout của dc exec khi gán bằng $() phải sạch.
    result, calls = _run_dc_body(
        tmp_path,
        "out=$(dc exec -T postgres psql -U iprm -d iprm -Atc 'select current_database()'); echo \"OUT=[$out]\"",
        config_text=valid,
    )
    assert "OUT=[iprm]" in result.stdout, result.stdout[-500:]
    # Lệnh chỉ đọc vẫn hoạt động theo thiết kế kể cả khi preflight sẽ thất bại.
    result, calls = _run_dc_body(tmp_path, "dc ps; echo DC_RC=$?", config_text=_BAD_CONFIG)
    assert _marker(result.stdout, "DC_RC") == "0"
    assert "ps" in calls
    assert not (set(calls) & _MUTATING_VERBS), calls
    result, calls = _run_dc_body(tmp_path, "dc config --quiet; echo DC_RC=$?", config_text=valid)
    assert _marker(result.stdout, "DC_RC") == "0"


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
@pytest.mark.parametrize("project", ["iprm-demo", ""])
def test_dc_blocked_before_compose_config_for_demo_or_empty_project(tmp_path: Path, project: str) -> None:
    result, calls = _run_dc_body(
        tmp_path, "dc up -d postgres; echo DC_RC=$?", config_text=json.dumps(_valid_staging_config()), project=project
    )
    assert _marker(result.stdout, "DC_RC") != "0"
    assert not (set(calls) & _MUTATING_VERBS), calls
    assert "config" not in calls, calls


@pytest.mark.skipif(_BASH is None, reason="Bị chặn: không có bash để kiểm hành vi wrapper")
def test_backup_block_never_reaches_docker_cp_or_run_when_preflight_fails(tmp_path: Path) -> None:
    # Khối backup trong runbook chạy với stub: preflight hỏng hoặc image sai digest
    # phải dừng trước docker cp / docker run; cấu hình đúng thì tới được hai lệnh này.
    text = (REPO / "docs" / "v3" / "trien-khai.md").read_text(encoding="utf-8")
    blocks = re.findall(r"~~~bash\n(.*?)~~~", text, re.S)
    backup_block = next(block for block in blocks if "BACKUP_ID" in block and "docker cp" in block)
    # Kiểm tra tĩnh phụ: điều kiện đích/image phải đứng trước cp/run trong khối.
    assert backup_block.index("staging_preflight") < backup_block.index("docker cp")
    assert backup_block.index("POSTGRES_IMAGE") < backup_block.index("docker run")
    assert 'test "$(dc exec' not in backup_block

    def run_backup(config_text: str, postgres_image: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        backup_dir = tmp_path / "backups"
        backup_dir.mkdir(exist_ok=True)
        paths = _write_dc_stubs(tmp_path, config_text, backup_dir=backup_dir)
        header = paths["harness"] + (
            f'export BACKUP_ID="fix2test"\n'
            f'export BACKUP_DIR="{_msys_path(backup_dir)}"\n'
            f'export REPORTS_VOLUME="{_PREFLIGHT_PROJECT}_iprm_reports"\n'
            f'export POSTGRES_IMAGE="{postgres_image}"\n'
        )
        script = tmp_path / "backup-scenario.sh"
        script.write_text(header + backup_block + "\n", encoding="utf-8", newline="\n")
        if _BASH is not None:
            subprocess.run([_BASH, "-c", f"chmod +x '{_msys_path(script)}'"], capture_output=True, timeout=30, check=False)
        result = subprocess.run(
            [_BASH, str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60, check=False,
        )
        calls = [line.split(" ", 1)[0].removeprefix("verb=") for line in paths["log"].read_text(encoding="utf-8").splitlines()]
        return result, calls

    good_image = "registry.invalid/iprm/postgres@sha256:" + "4" * 64
    result, calls = run_backup(_BAD_CONFIG, good_image)
    assert result.returncode != 0
    assert "cp" not in calls and "run" not in calls, calls
    result, calls = run_backup(json.dumps(_valid_staging_config()), "postgres:17")
    assert result.returncode != 0
    assert "cp" not in calls and "run" not in calls, calls
    result, calls = run_backup(json.dumps(_valid_staging_config()), good_image)
    assert result.returncode == 0, result.stdout[-1000:] + result.stderr[-1000:]
    assert "cp" in calls and "run" in calls, calls


@pytest.mark.parametrize(
    "mutation",
    [
        "external_network",
        "external_volume",
        "missing_network_name",
        "missing_volume_name",
        "environment_list",
        "environment_string",
        "service_string",
        "services_list",
        "edge_port_string",
        "volume_not_object",
        "network_not_object",
    ],
)
def test_preflight_rejects_malformed_shapes_fail_closed(mutation: str) -> None:
    # Giới hạn QA: external, thiếu name, sai kiểu environment/service/volume/network
    # phải bị từ chối bằng thông báo FAILED sạch, không traceback, không lộ secret.
    config = _valid_staging_config()
    if mutation == "external_network":
        config["networks"]["iprm_data"]["external"] = True
    elif mutation == "external_volume":
        config["volumes"]["iprm_reports"]["external"] = True
    elif mutation == "missing_network_name":
        del config["networks"]["iprm_data"]["name"]
    elif mutation == "missing_volume_name":
        del config["volumes"]["iprm_reports"]["name"]
    elif mutation == "environment_list":
        config["services"]["migrate"]["environment"] = [f"TWELVE_DATA_API_KEY={_FAKE_TWELVE}"]
    elif mutation == "environment_string":
        config["services"]["migrate"]["environment"] = "không-phải-mapping"
    elif mutation == "service_string":
        config["services"]["migrate"] = "không-phải-object"
    elif mutation == "services_list":
        config["services"] = list(config["services"])
    elif mutation == "edge_port_string":
        config["services"]["edge"]["ports"] = ["19571:443"]
    elif mutation == "volume_not_object":
        config["volumes"]["iprm_reports"] = "không-phải-object"
    elif mutation == "network_not_object":
        config["networks"]["iprm_data"] = "không-phải-object"
    result = _run_preflight(config)
    assert result.returncode != 0, mutation
    assert "FAILED" in result.stderr, mutation
    assert "Traceback" not in result.stdout + result.stderr, mutation
    assert _FAKE_SECRET not in result.stdout + result.stderr, mutation
    assert _FAKE_TWELVE not in result.stdout + result.stderr, mutation


def test_v3_compose_passes_fxusd_flags_and_provider_config_with_safe_defaults() -> None:
    compose = yaml.safe_load((DEPLOY / "compose.v3.yaml").read_text(encoding="utf-8"))
    backend_env = compose["services"]["backend"]["environment"]
    feed_env = compose["services"]["feed"]["environment"]
    for flag in ("IPRM_EURUSD_LIVE", "IPRM_USD_CALENDAR_LIVE"):
        assert backend_env[flag] == "${" + flag + ":-false}"
        assert feed_env[flag] == "${" + flag + ":-false}"
    # Secret chỉ qua biến môi trường (không literal trong Compose); mặc định trống.
    assert feed_env["IPRM_TWELVE_DATA_FX_API_KEY"] == "${IPRM_TWELVE_DATA_FX_API_KEY:-}"
    assert feed_env["IPRM_TRADING_ECONOMICS_API_KEY"] == "${IPRM_TRADING_ECONOMICS_API_KEY:-}"
    assert "api.twelvedata.com" in feed_env["IPRM_TWELVE_DATA_REST_URL"]
    assert "ws.twelvedata.com/v1/quotes/price" in feed_env["IPRM_TWELVE_DATA_WS_URL"]
    assert "stream.tradingeconomics.com" in feed_env["IPRM_TRADING_ECONOMICS_WS_URL"]
    # Backend không cần secret nhà cung cấp (chỉ gắn nhãn theo cờ).
    assert "IPRM_TWELVE_DATA_FX_API_KEY" not in backend_env
    assert "IPRM_TRADING_ECONOMICS_API_KEY" not in backend_env


def test_staging_compose_shares_fxusd_flags_anchor_between_backend_and_feed() -> None:
    staging = yaml.load((DEPLOY / "compose.v3.staging.yaml").read_text(encoding="utf-8"), Loader=_StagingLoader)
    backend_env = staging["services"]["backend"]["environment"]
    feed_env = staging["services"]["feed"]["environment"]
    assert backend_env["IPRM_EURUSD_LIVE"] == "${IPRM_STAGING_EURUSD_LIVE:-false}"
    assert feed_env["IPRM_EURUSD_LIVE"] == "${IPRM_STAGING_EURUSD_LIVE:-false}"
    assert backend_env["IPRM_USD_CALENDAR_LIVE"] == "${IPRM_STAGING_USD_CALENDAR_LIVE:-false}"
    assert feed_env["IPRM_USD_CALENDAR_LIVE"] == "${IPRM_STAGING_USD_CALENDAR_LIVE:-false}"
    assert feed_env["IPRM_TWELVE_DATA_FX_API_KEY"] == "${IPRM_STAGING_TWELVE_DATA_FX_API_KEY:-}"
    assert feed_env["IPRM_TRADING_ECONOMICS_API_KEY"] == "${IPRM_STAGING_TRADING_ECONOMICS_API_KEY:-}"
    # Lượt staging hiện tại vẫn mô phỏng; bật Twelve Data FX cần overlay live riêng (xem preflight).
    assert feed_env["IPRM_FEED_MODE"] == "simulated"


@pytest.mark.parametrize(
    "mutation",
    ["flag_mismatch", "eurusd_true_while_simulated", "calendar_true_missing_key", "invalid_flag_value"],
)
def test_preflight_rejects_mismatched_or_incomplete_fxusd_flags(mutation: str) -> None:
    config = _valid_staging_config()
    services = config["services"]
    feed_env = services["feed"]["environment"]
    backend_env = services["backend"]["environment"]
    feed_env["IPRM_TWELVE_DATA_FX_API_KEY"] = _FAKE_SECRET
    if mutation == "flag_mismatch":
        backend_env["IPRM_EURUSD_LIVE"] = "true"
        feed_env["IPRM_EURUSD_LIVE"] = "false"
    elif mutation == "eurusd_true_while_simulated":
        backend_env["IPRM_EURUSD_LIVE"] = "true"
        feed_env["IPRM_EURUSD_LIVE"] = "true"
    elif mutation == "calendar_true_missing_key":
        backend_env["IPRM_USD_CALENDAR_LIVE"] = "true"
        feed_env["IPRM_USD_CALENDAR_LIVE"] = "true"
    elif mutation == "invalid_flag_value":
        backend_env["IPRM_USD_CALENDAR_LIVE"] = "yes"
        feed_env["IPRM_USD_CALENDAR_LIVE"] = "yes"
    result = _run_preflight(config)
    assert result.returncode != 0, mutation
    assert "FAILED" in result.stderr, mutation
    assert _FAKE_SECRET not in result.stdout + result.stderr, mutation


def test_preflight_accepts_complete_live_staging_fx_config() -> None:
    config = _valid_staging_config()
    services = config["services"]
    feed_env = services["feed"]["environment"]
    backend_env = services["backend"]["environment"]
    feed_env["IPRM_FEED_MODE"] = "live"
    for flag in ("IPRM_EURUSD_LIVE", "IPRM_USD_CALENDAR_LIVE"):
        backend_env[flag] = "true"
        feed_env[flag] = "true"
    feed_env["IPRM_TWELVE_DATA_FX_API_KEY"] = _FAKE_SECRET
    feed_env["IPRM_TRADING_ECONOMICS_API_KEY"] = _FAKE_SECRET
    feed_env["IPRM_TWELVE_DATA_REST_URL"] = "https://api.twelvedata.com"
    feed_env["IPRM_TWELVE_DATA_WS_URL"] = "wss://ws.twelvedata.com/v1/quotes/price"
    result = _run_preflight(config)
    assert result.returncode == 0, result.stderr
    assert _FAKE_SECRET not in result.stdout + result.stderr


@pytest.mark.parametrize(
    "mutation",
    ["wrong_rest_host", "wrong_ws_path", "malformed_url", "http_scheme", "missing_url", "url_with_query"],
)
def test_preflight_rejects_invalid_twelvedata_fx_endpoints(mutation: str) -> None:
    config = _valid_staging_config()
    services = config["services"]
    feed_env = services["feed"]["environment"]
    backend_env = services["backend"]["environment"]
    feed_env["IPRM_FEED_MODE"] = "live"
    for flag in ("IPRM_EURUSD_LIVE", "IPRM_USD_CALENDAR_LIVE"):
        backend_env[flag] = "true"
        feed_env[flag] = "true"
    feed_env["IPRM_TWELVE_DATA_FX_API_KEY"] = _FAKE_SECRET
    feed_env["IPRM_TRADING_ECONOMICS_API_KEY"] = _FAKE_SECRET
    feed_env["IPRM_TWELVE_DATA_REST_URL"] = "https://api.twelvedata.com"
    feed_env["IPRM_TWELVE_DATA_WS_URL"] = "wss://ws.twelvedata.com/v1/quotes/price"
    if mutation == "wrong_rest_host":
        feed_env["IPRM_TWELVE_DATA_REST_URL"] = "https://example.invalid"
    elif mutation == "wrong_ws_path":
        feed_env["IPRM_TWELVE_DATA_WS_URL"] = "wss://ws.twelvedata.com/v2/other"
    elif mutation == "malformed_url":
        feed_env["IPRM_TWELVE_DATA_WS_URL"] = "không-phải-url"
    elif mutation == "http_scheme":
        feed_env["IPRM_TWELVE_DATA_REST_URL"] = "http://api.twelvedata.com"
    elif mutation == "missing_url":
        del feed_env["IPRM_TWELVE_DATA_WS_URL"]
    elif mutation == "url_with_query":
        feed_env["IPRM_TWELVE_DATA_REST_URL"] = "https://api.twelvedata.com?apikey=bad"
    result = _run_preflight(config)
    assert result.returncode != 0, mutation
    assert "FAILED" in result.stderr, mutation
    assert _FAKE_SECRET not in result.stdout + result.stderr, mutation


def test_preflight_rejects_live_feed_without_any_fx_flag() -> None:
    config = _valid_staging_config()
    services = config["services"]
    services["feed"]["environment"]["IPRM_FEED_MODE"] = "live"
    result = _run_preflight(config)
    assert result.returncode != 0
    assert "FAILED" in result.stderr


def test_staging_live_overlay_switches_feed_mode_only() -> None:
    overlay = yaml.safe_load((DEPLOY / "compose.v3.staging-live.yaml").read_text(encoding="utf-8"))
    assert set(overlay["services"]) == {"feed"}
    assert overlay["services"]["feed"]["environment"] == {"IPRM_FEED_MODE": "live"}
    sample = (DEPLOY / "staging-live.env.example").read_text(encoding="utf-8")
    assert "IPRM_STAGING_EURUSD_LIVE=false" in sample
    assert "IPRM_STAGING_USD_CALENDAR_LIVE=false" in sample
    assert _FAKE_SECRET not in sample


def test_nginx_override_blocks_repeat_all_security_headers() -> None:
    conf = _nginx_template()
    required_directives = (
        "include /etc/nginx/conf.d/hsts.inc;",
        "include /etc/nginx/conf.d/csp.inc;",
        'add_header X-Content-Type-Options "nosniff" always;',
        'add_header X-Frame-Options "DENY" always;',
        'add_header Referrer-Policy "no-referrer" always;',
        'add_header Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=(), usb=()" always;',
        'add_header Cross-Origin-Opener-Policy "same-origin" always;',
        'add_header Cross-Origin-Resource-Policy "same-origin" always;',
    )
    override_markers = (
        "location @payload_too_large",
        "location @too_many_attempts",
        "location @rate_limited",
        "location @import_payload_too_large",
        "location = /api/v1/stream",
    )
    for marker in override_markers:
        block = _location_block(conf, marker)
        for directive in required_directives:
            assert directive in block, f"{marker} missing: {directive}"


@pytest.mark.parametrize(
    "mode,max_age,hosts",
    [
        ("enforce", "0", ""),
        ("report", "0", ""),
        ("off", "0", ""),
        ("enforce", "300", "staging.example.invalid"),
        ("", "", ""),
    ],
)
def test_preflight_accepts_valid_edge_security_env(mode: str, max_age: str, hosts: str) -> None:
    config = _valid_staging_config()
    config["services"]["edge"]["environment"] = {
        "EDGE_CSP_MODE": mode,
        "EDGE_HSTS_MAX_AGE": max_age,
        "EDGE_HSTS_HOSTS": hosts,
    }
    result = _run_preflight(config)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "mutation",
    [
        "invalid_csp_mode",
        "csp_mode_uppercase",
        "csp_mode_whitespace",
        "csp_policy_quote",
        "csp_policy_backslash",
        "csp_policy_dollar",
        "csp_policy_newline",
        "csp_policy_cr",
        "hsts_non_numeric",
        "hsts_negative",
        "hsts_boolean",
        "hsts_whitespace_max_age",
        "hsts_positive_missing_hosts",
        "hsts_positive_whitespace_hosts",
        "hsts_positive_invalid_hosts",
        "hsts_positive_mixed_invalid_host",
        "hsts_positive_bare_wildcard",
        "hsts_positive_leading_dot",
    ],
)
def test_preflight_rejects_unsafe_edge_security_env(mutation: str) -> None:
    canary = "SEC02_CANARY_NO_ECHO"
    config = _valid_staging_config()
    edge_env = config["services"]["edge"]["environment"]
    if mutation == "invalid_csp_mode":
        edge_env["EDGE_CSP_MODE"] = "block"
    elif mutation == "csp_mode_uppercase":
        edge_env["EDGE_CSP_MODE"] = "ENFORCE"
    elif mutation == "csp_mode_whitespace":
        edge_env["EDGE_CSP_MODE"] = " enforce "
    elif mutation == "csp_policy_quote":
        edge_env["EDGE_CSP_POLICY"] = f"default-src 'self'; x=\"{canary}"
    elif mutation == "csp_policy_backslash":
        edge_env["EDGE_CSP_POLICY"] = f"default-src 'self'\\{canary}"
    elif mutation == "csp_policy_dollar":
        edge_env["EDGE_CSP_POLICY"] = f"default-src $host {canary}"
    elif mutation == "csp_policy_newline":
        edge_env["EDGE_CSP_POLICY"] = f"default-src 'self'\nadd_header X-Bad {canary}"
    elif mutation == "csp_policy_cr":
        edge_env["EDGE_CSP_POLICY"] = f"default-src 'self'\radd_header X-Bad {canary}"
    elif mutation == "hsts_non_numeric":
        edge_env["EDGE_HSTS_MAX_AGE"] = "abc"
        edge_env["EDGE_HSTS_HOSTS"] = f"{canary}.example.invalid"
    elif mutation == "hsts_negative":
        edge_env["EDGE_HSTS_MAX_AGE"] = "-1"
    elif mutation == "hsts_boolean":
        edge_env["EDGE_HSTS_MAX_AGE"] = "true"
    elif mutation == "hsts_whitespace_max_age":
        edge_env["EDGE_HSTS_MAX_AGE"] = " 300 "
        edge_env["EDGE_HSTS_HOSTS"] = f"{canary}.example.invalid"
    elif mutation == "hsts_positive_missing_hosts":
        edge_env["EDGE_HSTS_MAX_AGE"] = "300"
        edge_env["EDGE_HSTS_HOSTS"] = ""
    elif mutation == "hsts_positive_whitespace_hosts":
        edge_env["EDGE_HSTS_MAX_AGE"] = "300"
        edge_env["EDGE_HSTS_HOSTS"] = "   "
    elif mutation == "hsts_positive_invalid_hosts":
        edge_env["EDGE_HSTS_MAX_AGE"] = "300"
        edge_env["EDGE_HSTS_HOSTS"] = ";;;"
    elif mutation == "hsts_positive_mixed_invalid_host":
        edge_env["EDGE_HSTS_MAX_AGE"] = "300"
        edge_env["EDGE_HSTS_HOSTS"] = f"staging.example.invalid, bad host! {canary}"
    elif mutation == "hsts_positive_bare_wildcard":
        edge_env["EDGE_HSTS_MAX_AGE"] = "300"
        edge_env["EDGE_HSTS_HOSTS"] = "*"
    elif mutation == "hsts_positive_leading_dot":
        edge_env["EDGE_HSTS_MAX_AGE"] = "300"
        edge_env["EDGE_HSTS_HOSTS"] = f".{canary}.invalid"
    result = _run_preflight(config)
    assert result.returncode != 0, mutation
    assert "FAILED" in result.stderr, mutation
    assert "Traceback" not in result.stdout + result.stderr, mutation
    assert canary not in result.stdout + result.stderr, mutation


def test_nginx_imports_rate_limit_allows_app_per_user_quota() -> None:
    """S20 (security-v2.py): ứng dụng giới hạn 20 lượt upload/10 phút/user và trả Retry-After=600.

    Giới hạn IP tại biên vẫn phải chặn flood (rate < api_by_ip), nhưng burst phải đủ để một
    user/IP hợp lệ gửi đủ 20 lượt (cùng các request hợp lệ trước đó như S06/S07) tới ứng dụng
    thay vì bị biên chặn sớm với Retry-After=5.
    """
    conf = _nginx_template()
    zone_match = re.search(r"limit_req_zone\s+\$binary_remote_addr\s+zone=imports_by_ip:10m\s+rate=(\d+)r/m;", conf)
    api_match = re.search(r"limit_req_zone\s+\$binary_remote_addr\s+zone=api_by_ip:10m\s+rate=(\d+)r/m;", conf)
    assert zone_match and api_match
    imports_rate = int(zone_match.group(1))
    api_rate = int(api_match.group(1))
    assert imports_rate < api_rate
    block = _location_block(conf, IMPORT_LOCATION)
    burst_match = re.search(r"limit_req\s+zone=imports_by_ip\s+burst=(\d+)\s+nodelay;", block)
    assert burst_match
    imports_burst = int(burst_match.group(1))
    assert imports_burst >= 25


def test_ci_workflow_supports_exact_sha_sec02_push_and_evidence_on_fail() -> None:
    ci = yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    # PyYAML parses bare `on` key as boolean True under YAML 1.1.
    triggers = ci.get("on") or ci.get(True)
    push_branches = triggers["push"]["branches"]
    assert "sec/sec-02-ci-*" in push_branches
    assert "main" in push_branches and "v3/thi-truong" in push_branches
    steps = ci["jobs"]["security"]["steps"]
    by_name = {step.get("name", ""): step for step in steps}
    sha_guard = by_name["Xác minh SHA checkout đúng sự kiện"]
    assert "git rev-parse HEAD" in sha_guard["run"]
    assert "GITHUB_SHA" in sha_guard["run"]
    assert "ci-checkout.txt" in sha_guard["run"]
    for name in (
        "Dependency scan backend (pip-audit)",
        "Dependency scan frontend (npm audit)",
        "SBOM nguồn (CycloneDX)",
        "Build image theo SHA và ghi định danh cục bộ",
        "SBOM image, gắn provenance cục bộ và kiểm lại",
    ):
        assert by_name[name].get("if") == "${{ !cancelled() }}", name
    upload = by_name["Lưu bằng chứng bảo mật"]
    assert upload.get("if") == "always()"
    for token in ("ci-checkout.txt", "gitleaks-ref-set.txt", "gitleaks-history.json", "sbom-verification.txt"):
        assert token in upload["with"]["path"], token


def test_ci_security_job_sets_up_uv_before_pip_audit_and_keeps_minimal_permissions() -> None:
    ci = yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    security_job = ci["jobs"]["security"]
    assert security_job.get("permissions") == {"contents": "read"}
    steps = security_job["steps"]

    uv_indices = [
        idx for idx, step in enumerate(steps)
        if str(step.get("uses", "")).startswith("astral-sh/setup-uv@")
    ]
    assert uv_indices, "Job security phải cài uv (astral-sh/setup-uv) trước khi chạy uv sync / uvx"
    uv_idx = uv_indices[0]
    assert steps[uv_idx]["uses"] == "astral-sh/setup-uv@v6"

    pip_audit_idx = next(
        idx for idx, step in enumerate(steps)
        if step.get("name") == "Dependency scan backend (pip-audit)"
    )
    assert uv_idx < pip_audit_idx

    # setup-uv phải chạy được kể cả khi secret scan trước đó FAIL (nếu đứng sau secret scan thì phải có !cancelled()).
    secret_idx = next(
        idx for idx, step in enumerate(steps)
        if step.get("name") == "Secret scan toàn bộ lịch sử (gitleaks) và phân loại đã che"
    )
    if uv_idx > secret_idx:
        assert steps[uv_idx].get("if") == "${{ !cancelled() }}"

    pip_run = steps[pip_audit_idx]["run"]
    assert "uv sync --locked --group dev" in pip_run
    assert "uv export --locked --all-groups --no-emit-project" in pip_run
    assert "uvx --from pip-audit==" in pip_run
    assert "--print-ignore-args" not in pip_run
    assert "--ignore-vuln" not in pip_run
    assert "--requirement" in pip_run
    assert "--no-deps --disable-pip --strict" in pip_run
    assert "audit_gate.py" in pip_run
    assert "--tool pip-audit" in pip_run
    assert "--tool-exit" in pip_run
    for pkg in ("fastapi", "sqlalchemy", "uvicorn", "psycopg"):
        assert f"--require-package {pkg}" in pip_run

    npm_audit_idx = next(
        idx for idx, step in enumerate(steps)
        if step.get("name") == "Dependency scan frontend (npm audit)"
    )
    npm_run = steps[npm_audit_idx]["run"]
    assert "audit_gate.py" in npm_run
    assert "--tool npm-audit" in npm_run
    assert "--tool-exit" in npm_run


def test_playwright_matrix_runs_for_sec02_ci_push() -> None:
    workflow = yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    condition = workflow["jobs"]["playwright"]["if"]
    assert "github.ref == 'refs/heads/v3/thi-truong'" in condition
    assert "github.event_name == 'push'" in condition
    assert "startsWith(github.ref, 'refs/heads/sec/sec-02-ci-')" in condition
    assert workflow["jobs"]["playwright"]["strategy"]["matrix"]["suite"] == ["v1", "v2"]


def _run_gate(args: list[str]) -> subprocess.CompletedProcess[str]:
    gate_script = REPO / "security" / "audit_gate.py"
    return subprocess.run(
        [sys.executable, str(gate_script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_pip_audit_exception_matches_package_version_and_finding(tmp_path: Path) -> None:
    exception = {
        "id": "EX-TEST", "tool": "pip-audit", "finding": "GHSA-test",
        "package": "pillow", "version": "13.0.0", "scope": "test",
        "approver": "reviewer", "reason": "approved test exception",
        "owner": "qa", "expires": "2999-01-01",
    }
    exceptions = tmp_path / "exceptions.json"
    report = tmp_path / "report.json"

    def check(package: str, version: str, finding: str, expiry: str = "2999-01-01") -> int:
        exception["expires"] = expiry
        exceptions.write_text(json.dumps({"schema_version": 1, "exceptions": [exception]}), encoding="utf-8")
        payload = {"dependencies": [{"name": package, "version": version, "vulns": [{"id": finding}]}]}
        report.write_text(json.dumps(payload), encoding="utf-8")
        args = ["--tool", "pip-audit", "--input", str(report), "--exceptions", str(exceptions), "--tool-exit", "1"]
        return _run_gate(args).returncode

    assert check("pillow", "13.0.0", "GHSA-test") == 0
    assert check("pillow", "13.0.1", "GHSA-test") != 0
    assert check("other", "13.0.0", "GHSA-test") != 0
    assert check("pillow", "13.0.0", "GHSA-other") != 0
    assert check("pillow", "13.0.0", "GHSA-test", "2000-01-01") != 0


def test_security_audit_gate_fails_closed_on_missing_report_or_findings(tmp_path: Path) -> None:
    exceptions_file = REPO / "security" / "exceptions.json"
    empty_exceptions = tmp_path / "empty-exceptions.json"
    empty_exceptions.write_text(json.dumps({"schema_version": 1, "exceptions": []}), encoding="utf-8")

    # 1. Thiếu file report -> FAIL.
    missing = tmp_path / "missing-pip-audit.json"
    assert _run_gate(["--tool", "pip-audit", "--input", str(missing), "--exceptions", str(exceptions_file)]).returncode != 0

    # 2. Report rỗng / hỏng JSON / root không phải object / {} -> FAIL cả pip-audit lẫn npm-audit.
    for tool in ("pip-audit", "npm-audit"):
        for name, content in (("empty.txt", ""), ("empty-obj.json", "{}"), ("list.json", "[]"), ("bad.json", "{not-json")):
            bad_file = tmp_path / f"{tool}-{name}"
            bad_file.write_text(content, encoding="utf-8")
            res = _run_gate(["--tool", tool, "--input", str(bad_file), "--exceptions", str(exceptions_file)])
            assert res.returncode != 0, (tool, name)

    # 3. pip-audit thiếu dependencies hoặc thiếu gói backend bắt buộc -> FAIL.
    no_deps = tmp_path / "pip-empty-deps.json"
    no_deps.write_text(json.dumps({"dependencies": []}), encoding="utf-8")
    assert _run_gate(["--tool", "pip-audit", "--input", str(no_deps), "--exceptions", str(exceptions_file)]).returncode != 0

    only_tool_pkgs = tmp_path / "pip-tool-only.json"
    only_tool_pkgs.write_text(
        json.dumps({"dependencies": [{"name": "pip-audit", "version": "2.9.0", "vulns": []}]}),
        encoding="utf-8",
    )
    assert (
        _run_gate(
            [
                "--tool", "pip-audit", "--input", str(only_tool_pkgs),
                "--exceptions", str(exceptions_file),
                "--require-package", "fastapi",
            ]
        ).returncode
        != 0
    )

    # 4. pip-audit báo skipped hoặc tool exit lỗi / mâu thuẫn -> FAIL.
    skipped_pkg = tmp_path / "pip-skipped.json"
    skipped_pkg.write_text(
        json.dumps({"dependencies": [{"name": "fastapi", "skip_reason": "editable"}]}),
        encoding="utf-8",
    )
    assert _run_gate(["--tool", "pip-audit", "--input", str(skipped_pkg), "--exceptions", str(exceptions_file)]).returncode != 0

    clean_pip = tmp_path / "pip-clean.json"
    clean_pip.write_text(
        json.dumps(
            {
                "dependencies": [
                    {"name": "fastapi", "version": "0.163.1", "vulns": []},
                    {"name": "sqlalchemy", "version": "2.1.8", "vulns": []},
                    {"name": "uvicorn", "version": "0.54.0", "vulns": []},
                    {"name": "psycopg", "version": "3.3.9", "vulns": []},
                ]
            }
        ),
        encoding="utf-8",
    )
    assert (
        _run_gate(
            [
                "--tool", "pip-audit", "--input", str(clean_pip), "--exceptions", str(exceptions_file),
                "--tool-exit", "2",
            ]
        ).returncode
        != 0
    )
    assert (
        _run_gate(
            [
                "--tool", "pip-audit", "--input", str(clean_pip), "--exceptions", str(exceptions_file),
                "--tool-exit", "1",
            ]
        ).returncode
        != 0
    )
    assert (
        _run_gate(
            [
                "--tool", "pip-audit", "--input", str(clean_pip), "--exceptions", str(exceptions_file),
                "--tool-exit", "0",
                "--require-package", "fastapi", "--require-package", "sqlalchemy",
                "--require-package", "uvicorn", "--require-package", "psycopg",
            ]
        ).returncode
        == 0
    )

    # 5. pip-audit có lỗ hổng chưa được duyệt -> FAIL.
    vuln_report = tmp_path / "pip-audit-vuln.json"
    vuln_report.write_text(
        json.dumps({"dependencies": [{"name": "pillow", "version": "13.0.0", "vulns": [{"id": "GHSA-rr9w-vmjp-9cg9"}]}]}),
        encoding="utf-8",
    )
    assert (
        _run_gate(
            ["--tool", "pip-audit", "--input", str(vuln_report), "--exceptions", str(empty_exceptions), "--tool-exit", "1"]
        ).returncode
        != 0
    )

    # 6. npm-audit: lỗi tool ("error"), thiếu metadata/total=0, exit != 0 không có vuln, high/critical chưa duyệt -> FAIL; sạch -> PASS.
    npm_err = tmp_path / "npm-err.json"
    npm_err.write_text(json.dumps({"error": {"code": "ENOTFOUND"}}), encoding="utf-8")
    assert _run_gate(["--tool", "npm-audit", "--input", str(npm_err), "--exceptions", str(exceptions_file)]).returncode != 0

    npm_zero = tmp_path / "npm-zero.json"
    npm_zero.write_text(
        json.dumps({"auditReportVersion": 2, "vulnerabilities": {}, "metadata": {"vulnerabilities": {"high": 0}, "dependencies": {"total": 0}}}),
        encoding="utf-8",
    )
    assert _run_gate(["--tool", "npm-audit", "--input", str(npm_zero), "--exceptions", str(exceptions_file)]).returncode != 0

    npm_clean = tmp_path / "npm-clean.json"
    npm_clean.write_text(
        json.dumps(
            {
                "auditReportVersion": 2,
                "vulnerabilities": {},
                "metadata": {"vulnerabilities": {"info": 0, "low": 0, "moderate": 0, "high": 0, "critical": 0}, "dependencies": {"total": 126}},
            }
        ),
        encoding="utf-8",
    )
    assert _run_gate(["--tool", "npm-audit", "--input", str(npm_clean), "--exceptions", str(exceptions_file), "--tool-exit", "1"]).returncode != 0
    assert _run_gate(["--tool", "npm-audit", "--input", str(npm_clean), "--exceptions", str(exceptions_file), "--tool-exit", "0"]).returncode == 0

    npm_vuln = tmp_path / "npm-vuln.json"
    npm_vuln.write_text(
        json.dumps(
            {
                "auditReportVersion": 2,
                "vulnerabilities": {"demo": {"severity": "high", "range": "*", "via": [{"title": "XSS"}]}},
                "metadata": {"vulnerabilities": {"high": 1}, "dependencies": {"total": 10}},
            }
        ),
        encoding="utf-8",
    )
    assert _run_gate(["--tool", "npm-audit", "--input", str(npm_vuln), "--exceptions", str(empty_exceptions), "--tool-exit", "1"]).returncode != 0


def test_gitleaks_allowlist_scopes_are_locked_per_commit_and_path() -> None:
    import tomllib

    cfg = tomllib.loads((REPO / ".gitleaks.toml").read_text(encoding="utf-8"))
    allowlists = cfg.get("allowlists", [])
    assert len(allowlists) >= 2
    for entry in allowlists:
        desc = entry.get("description", "")
        if desc == "Thư mục phụ thuộc/build, không phải mã nguồn":
            continue
        assert entry.get("condition") == "AND", desc
        assert len(entry.get("commits", [])) == 1, desc
        assert len(entry.get("paths", [])) >= 1, desc
        for pat in entry["paths"]:
            assert pat.startswith("^") and pat.endswith("$"), (desc, pat)

