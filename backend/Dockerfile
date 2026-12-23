# Image backend cho bản demo đóng gói (T17). Không chứa .env, SECRET_KEY hay mật khẩu (xem .dockerignore).
# Chạy bằng người dùng không phải root (uid 10001). Chỉ cài phụ thuộc chạy thật, không cài nhóm dev.
#
# SEC-02 (2026-12-23): base chuyển từ Debian 12 bookworm sang Debian 13 trixie
# (python:3.12-slim-trixie, còn hạn hỗ trợ chính thức); uv chỉ tồn tại ở stage build,
# không còn trong image runtime (uv/uvx kéo theo các crate Rust bị Grype báo Critical/High).
# Base được ghim digest để build lặp lại được; digest lấy từ Docker Hub ngày 2026-12-23.

FROM python:3.12-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS builder

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# uv 0.14.0: bản vá GHSA-hq85-5cpj-mr62 (CA store cũ) và các crate Rust đi kèm.
RUN pip install --no-cache-dir --root-user-action=ignore uv==0.14.0

WORKDIR /app

# Lớp phụ thuộc tách khỏi mã nguồn để build lại nhanh khi chỉ đổi code.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Stage runtime: không chứa uv, uvx, trình biên dịch hay công cụ build.
FROM python:3.12-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS runtime

# SEC-02: định danh image theo revision để đối chiếu digest/tag với SHA đã đóng băng.
ARG GIT_SHA=unknown
LABEL org.opencontainers.image.revision=$GIT_SHA \
      org.opencontainers.image.source="https://github.com/quan0604/NTELLIGENT-PORTFOLIO-RISK-MANAGEMENT" \
      org.opencontainers.image.title="iprm-backend"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PATH=/opt/venv/bin:$PATH

# Cập nhật các gói Debian đã có bản vá trong kho trixie tại thời điểm build (không đổi base digest).
# UID 10001 lớn hơn SYS_UID_MAX nên dùng tài khoản thường (không --system); tránh cảnh báo useradd
# "uid ... is greater than SYS_UID_MAX" khi build.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --gid 10001 app \
 && useradd --uid 10001 --gid app --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app

# Chỉ chép virtualenv đã khóa từ stage build; không chép uv/uvx.
COPY --from=builder /opt/venv /opt/venv

# SEC-02: bỏ pip khỏi runtime. pip chỉ cần trong stage build (cài uv); image runtime không dùng pip,
# và bản pip của base Python bị QA nêu trong phạm vi "toàn bộ Python distribution của image".
RUN rm -rf /usr/local/lib/python3.12/site-packages/pip \
           /usr/local/lib/python3.12/site-packages/pip-*.dist-info \
    && rm -f /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.12

# Giữ tệp lock trong image để truy vết phiên bản phụ thuộc đã dùng khi build.
COPY pyproject.toml uv.lock ./

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
# Thư mục /stub cho harness T18 (chỉ dùng khi bật tệp chồng): image tạo sẵn và giao cho uid 10001 để volume
# gắn vào đây có đúng chủ sở hữu, nhờ đó `docker compose cp` đọc được requests.jsonl.
RUN mkdir -p /stub && chown 10001:10001 /stub && chmod 0755 /stub
RUN chmod 0755 /usr/local/bin/docker-entrypoint.sh \
 && chown -R root:root /app \
 && chmod -R go-w /app

# Thư mục tệp báo cáo (V2B4 · E6): volume iprm_reports dùng chung giữa backend (đọc) và worker (ghi).
# Tạo sẵn cho uid 10001 để volume mới kế thừa đúng quyền ghi.
RUN mkdir -p /data/reports && chown 10001:10001 /data/reports && chmod 0755 /data/reports

# SEC-02: loại các gói OS không được tiến trình ứng dụng dùng khi chạy. Các gói dưới đây chỉ phục vụ
# shell/CLI, quản trị hệ thống hoặc module không dùng: perl-base (Module::Load/CPAN/Archive::Tar/Pod::Text),
# bash/ncurses/readline (entrypoint và compose worker/maintenance chỉ dùng /bin/sh + sleep/date),
# util-linux/mount/login/passwd/libuuid/libmount/libblkid (không mount/đăng nhập trong container),
# libsqlite3 (ứng dụng dùng PostgreSQL, không import sqlite3) và openssl CLI (TLS runtime dùng libssl3t64).
# Giữ dash + coreutils (entrypoint/worker loops), libacl1 (coreutils), libgcc-s1/libstdc++6
# (numpy/pandas/PIL/jiter/pydantic_core/cryptography), libc6 và libssl3t64 (Python runtime/TLS).
RUN dpkg --purge --force-depends --force-remove-essential --force-remove-protected \
      perl-base bash ncurses-base ncurses-bin \
      util-linux mount bsdutils login passwd \
      libtinfo6 libncursesw6 libreadline8t64 readline-common \
      libmount1 libblkid1 libsmartcols1 liblastlog2-2 libuuid1 libsqlite3-0 \
      openssl openssl-provider-legacy

USER 10001:10001

EXPOSE 8000

# Healthcheck kiểm tra PostgreSQL thật (SELECT 1), không chỉ tiến trình. Xem docs/tv2/trien-khai.md mục 3.
HEALTHCHECK --interval=10s --timeout=8s --start-period=30s --retries=3 \
  CMD ["python", "-m", "app.maintenance", "db-check"]

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]

# T17-IMP-2: số worker theo WEB_CONCURRENCY (mặc định 2). --proxy-headers + --forwarded-allow-ips chỉ tin
# proxy trong mạng iprm_api (edge), nhờ đó audit ghi IP người dùng thay vì IP container edge.
# DOT7: --timeout-worker-healthcheck mặc định 30 giây (uvicorn mặc định 5). Với 5 giây, một đoạn tính toán
# giữ GIL trên 5 giây làm supervisor giết worker (log "Child process died") và các request đang chạy trên
# worker đó thành 502 ở edge. Đánh đổi: worker treo thật được phát hiện chậm hơn (tối đa ~30 giây).
# Biên bản đo: docs/tv2/qa/dot7-worker-healthcheck.md.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers \"${WEB_CONCURRENCY:-2}\" --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-127.0.0.1}\" --timeout-worker-healthcheck \"${UVICORN_TIMEOUT_WORKER_HEALTHCHECK:-30}\""]
