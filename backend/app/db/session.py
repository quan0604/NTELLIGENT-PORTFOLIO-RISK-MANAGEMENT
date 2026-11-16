"""Engine và phiên cơ sở dữ liệu. Mỗi request có một phiên, đóng khi kết thúc request (D2).

echo luôn tắt để SQL và tham số (có thể chứa hash) không vào log.
"""

from __future__ import annotations

from collections.abc import Iterator
from threading import Lock

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings

_factories: dict[str, sessionmaker[Session]] = {}
_lock = Lock()


def make_engine(url: str, *, search_path: str | None = None) -> Engine:
    connect_args = {"options": f"-csearch_path={search_path}"} if search_path else {}
    return create_engine(url, echo=False, pool_pre_ping=True, connect_args=connect_args)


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
