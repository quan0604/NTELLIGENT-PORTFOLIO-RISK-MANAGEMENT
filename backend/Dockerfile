# Image backend cho bản demo đóng gói (T17). Không chứa .env, SECRET_KEY hay mật khẩu (xem .dockerignore).
# Chạy bằng người dùng không phải root (uid 10001). Chỉ cài phụ thuộc chạy thật, không cài nhóm dev.

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH

# Ghim phiên bản uv để kết quả build lặp lại được.
RUN pip install --no-cache-dir uv==0.11.13

RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --home-dir /nonexistent --shell /usr/sbin/nologin app

WORKDIR /app

# Lớp phụ thuộc tách khỏi mã nguồn để build lại nhanh khi chỉ đổi code.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 0755 /usr/local/bin/docker-entrypoint.sh \
 && chown -R root:root /app \
 && chmod -R go-w /app

USER 10001:10001

EXPOSE 8000

# Healthcheck kiểm tra PostgreSQL thật (SELECT 1), không chỉ tiến trình. Xem docs/tv2/trien-khai.md mục 3.
HEALTHCHECK --interval=10s --timeout=8s --start-period=30s --retries=3 \
  CMD ["python", "-m", "app.maintenance", "db-check"]

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
