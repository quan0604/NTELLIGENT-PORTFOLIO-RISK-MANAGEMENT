"""Engine và phiên cơ sở dữ liệu. Mỗi request có một phiên, đóng khi kết thúc request (D2).

echo luôn tắt để SQL và tham số (có thể chứa hash) không vào log.
"""

from __future__ import annotations

from collections.abc import Iterator
from threading import Lock
from typing import Any

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings

_factories: dict[str, sessionmaker[Session]] = {}
_lock = Lock()


# Giới hạn thời gian để DB không tới được không làm treo mỗi yêu cầu (QA-102).
DB_CONNECT_TIMEOUT_SECONDS = 5
DB_POOL_TIMEOUT_SECONDS = 10


def make_engine(url: str, *, search_path: str | None = None) -> Engine:
    connect_args: dict[str, Any] = {"connect_timeout": DB_CONNECT_TIMEOUT_SECONDS}
    if search_path:
        connect_args["options"] = f"-csearch_path={search_path}"
    # hide_parameters: lỗi SQLAlchemy không kèm [parameters: ...] có hash hay email (QA-202).
    return create_engine(
        url,
        echo=False,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_timeout=DB_POOL_TIMEOUT_SECONDS,
        connect_args=connect_args,
    )


def session_factory_for(url: str) -> sessionmaker[Session]:
    with _lock:
        factory = _factories.get(url)
        if factory is None:
            factory = sessionmaker(bind=make_engine(url), expire_on_commit=False)
            _factories[url] = factory
        return factory


def get_db(settings: Settings = Depends(get_settings)) -> Iterator[Session]:
    factory = session_factory_for(settings.require_database_url())
    db = factory()
    try:
        yield db
    finally:
        db.close()
