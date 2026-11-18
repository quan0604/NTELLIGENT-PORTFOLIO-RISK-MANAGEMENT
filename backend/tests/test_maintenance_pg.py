"""Tác vụ bảo trì phiên (T17, mục 5b). Ca cần PostgreSQL đánh dấu postgres; ca còn lại chạy không cần DB.

Mục tiêu: purge chỉ xóa phiên mà resolve_session đã coi là không dùng được, và giữ phiên còn hiệu lực.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import User, UserSession
from app.maintenance import EXIT_CONFIG, main, purge_expired_sessions, run_db_check, run_purge_sessions

FAKE_HASH = "$argon2id$v=19$m=65536,t=3,p=4$AAAAAAAAAAAAAAAAAAAAAA$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


def _user(db: Session, now) -> User:  # type: ignore[no-untyped-def]
    user = User(
        id=uuid.uuid4(),
        email=f"{uuid.uuid4().hex[:8]}@example.com",
        password_hash=FAKE_HASH,
        display_name="Người dùng bảo trì",
        role="user",
        is_active=True,
        failed_login_count=0,
        locked_until=None,
        last_login_at=None,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.flush()
    return user


def _session(  # type: ignore[no-untyped-def]
    db: Session,
    user: User,
    *,
    now,
    last_seen,
    expires,
    revoked=None,
) -> uuid.UUID:
    row = UserSession(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=uuid.uuid4().hex + uuid.uuid4().hex[:32],
        created_at=now - timedelta(hours=1),
        last_seen_at=last_seen,
        expires_at=expires,
        revoked_at=revoked,
        user_agent=None,
        ip_address=None,
    )
    db.add(row)
    db.flush()
    return row.id


@pytest.mark.postgres
def test_purge_removes_only_sessions_resolve_would_reject(db_session: Session, settings_factory, clock) -> None:  # type: ignore[no-untyped-def]
    settings: Settings = settings_factory(session_idle_minutes=30, session_absolute_hours=168)
    now = clock()
    user = _user(db_session, now)
    day = timedelta(days=1)

    active = _session(db_session, user, now=now, last_seen=now - timedelta(minutes=1), expires=now + day)
    just_under_idle = _session(
        db_session, user, now=now, last_seen=now - timedelta(minutes=29, seconds=59), expires=now + day
    )
    # Đúng ngưỡng rảnh: resolve_session dùng idle_limit <= now, nên phiên này đã hết hạn.
    at_idle_boundary = _session(db_session, user, now=now, last_seen=now - timedelta(minutes=30), expires=now + day)
    idle = _session(db_session, user, now=now, last_seen=now - timedelta(minutes=45), expires=now + day)
    absolute = _session(db_session, user, now=now, last_seen=now, expires=now - timedelta(seconds=1))
    revoked = _session(
        db_session,
        user,
        now=now,
        last_seen=now,
        expires=now + day,
        revoked=now - timedelta(minutes=2),
    )
    db_session.commit()

    deleted = purge_expired_sessions(db_session, settings=settings, now=now)

    assert deleted == 4
    remaining = set(db_session.scalars(select(UserSession.id)).all())
    assert active in remaining
    assert just_under_idle in remaining
    assert at_idle_boundary not in remaining
    assert idle not in remaining
    assert absolute not in remaining
    assert revoked not in remaining


@pytest.mark.postgres
def test_purge_is_idempotent(db_session: Session, settings_factory, clock) -> None:  # type: ignore[no-untyped-def]
    settings: Settings = settings_factory()
    now = clock()
    user = _user(db_session, now)
    _session(db_session, user, now=now, last_seen=now, expires=now - timedelta(minutes=1))
    db_session.commit()

    assert purge_expired_sessions(db_session, settings=settings, now=now) == 1
    assert purge_expired_sessions(db_session, settings=settings, now=now) == 0


def test_purge_without_database_url_exits_with_config_error() -> None:
    settings = Settings(_env_file=None, database_url=None, secret_key=None)  # type: ignore[call-arg]
    assert run_purge_sessions(settings=settings) == EXIT_CONFIG


def test_db_check_without_database_url_exits_with_config_error() -> None:
    settings = Settings(_env_file=None, database_url=None, secret_key=None)  # type: ignore[call-arg]
    assert run_db_check(settings=settings) == EXIT_CONFIG


def test_db_check_unreachable_database_exits_nonzero_without_leaking_url(capsys: pytest.CaptureFixture[str]) -> None:
    password = "mat-khau-khong-duoc-in-ra"
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        database_url=f"postgresql+psycopg://iprm:{password}@127.0.0.1:1/iprm",
        secret_key=None,
    )
    assert run_db_check(settings=settings) == 3
    captured = capsys.readouterr()
    assert password not in captured.err
    assert password not in captured.out


def test_cli_rejects_unknown_command_via_argparse() -> None:
    with pytest.raises(SystemExit):
        main(["khong-ton-tai"])
