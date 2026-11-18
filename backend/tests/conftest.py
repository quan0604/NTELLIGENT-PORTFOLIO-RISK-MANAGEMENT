"""Fixture dùng chung.

- Ca cần PostgreSQL đánh dấu @pytest.mark.postgres. Thiếu DATABASE_URL_TEST thì bị bỏ qua, không dùng SQLite.
- Mỗi ca có một schema PostgreSQL riêng, được tạo bằng migration thật (alembic upgrade head) và xóa khi xong.
- Đồng hồ là đối tượng FakeClock qua dependency get_now. Không dùng sleep.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.db.session import get_db, make_engine
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
PG_URL = os.environ.get("DATABASE_URL_TEST") or None
TEST_SECRET = "pytest-only-secret-key-0123456789abcdefghijklmnop"
TEST_ORIGIN = "http://127.0.0.1:5173"
START = datetime(2026, 11, 16, 9, 0, 0, tzinfo=UTC)

# Bộ mẫu mật khẩu đủ mạnh cho test (không phải mật khẩu thật).
PASSWORD_A = "mat-khau-test-a-10"
PASSWORD_B = "mat-khau-test-b-10"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "postgres: cần PostgreSQL qua DATABASE_URL_TEST")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if PG_URL:
        return
    skip = pytest.mark.skip(reason="Bị chặn: thiếu PostgreSQL (đặt DATABASE_URL_TEST)")
    for item in items:
        if "postgres" in item.keywords:
            item.add_marker(skip)


class FakeClock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now = self.now + timedelta(**delta)


def _alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return cfg


def make_schema_engine(schema: str) -> Engine:
    assert PG_URL is not None
    return make_engine(PG_URL, search_path=schema)


def create_test_schema() -> str:
    assert PG_URL is not None
    schema = f"t_{uuid.uuid4().hex[:16]}"
    admin = create_engine(PG_URL)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    admin.dispose()
    return schema


def drop_test_schema(schema: str) -> None:
    assert PG_URL is not None
    admin = create_engine(PG_URL)
    with admin.begin() as conn:
        conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
    admin.dispose()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def pg_schema() -> Iterator[tuple[Engine, str]]:
    schema = create_test_schema()
    engine = make_schema_engine(schema)
    with engine.connect() as conn:
        cfg = _alembic_config()
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.commit()
    try:
        yield engine, schema
    finally:
        engine.dispose()
        drop_test_schema(schema)


@pytest.fixture
def settings_factory(pg_schema: tuple[Engine, str]) -> Callable[..., Settings]:
    def build(**overrides: object) -> Settings:
        values: dict[str, object] = {
            "secret_key": TEST_SECRET,
            "database_url": PG_URL,
            "cookie_secure": True,
            "allowed_origins": TEST_ORIGIN,
            "session_idle_minutes": 30,
            "session_absolute_hours": 168,
            "login_max_attempts": 5,
            "login_lock_minutes": 15,
        }
        values.update(overrides)
        return Settings(_env_file=None, **values)  # type: ignore[arg-type]

    return build


@pytest.fixture
def make_app(
    pg_schema: tuple[Engine, str], settings_factory: Callable[..., Settings], clock: FakeClock
) -> Callable[..., object]:
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def build(**setting_overrides: object):  # type: ignore[no-untyped-def]
        settings = settings_factory(**setting_overrides)

        def override_db() -> Iterator[Session]:
            db = factory()
            try:
                yield db
            finally:
                db.close()

        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_now] = clock
        return app

    return build


@pytest.fixture
def new_client(make_app: Callable[..., object]) -> Callable[..., TestClient]:
    """Mỗi lần gọi là một trình duyệt riêng (cookie jar riêng). Dùng để mô phỏng hai tài khoản."""

    def build(**setting_overrides: object) -> TestClient:
        app = make_app(**setting_overrides)
        return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)  # type: ignore[arg-type]

    return build


@pytest.fixture
def db_session(pg_schema: tuple[Engine, str]) -> Iterator[Session]:
    engine, _ = pg_schema
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
