"""Tác vụ bảo trì chạy định kỳ (T17, mục 5b) và kiểm tra kết nối cơ sở dữ liệu cho healthcheck.

    python -m app.maintenance purge-sessions   # xóa phiên hết hạn, bị thu hồi hoặc quá thời gian rảnh
    python -m app.maintenance db-check         # thoát 0 khi PostgreSQL trả lời, khác 0 khi không

Phiên bị xóa là phiên mà resolve_session (services/auth.py) đã coi là không dùng được, nên xóa không
đổi hành vi đăng nhập: mọi trường hợp đều trả session_expired (D6). Bảng audit_logs không có khóa ngoại
tới sessions, nên xóa phiên không làm mất nhật ký.

Thông báo lỗi không in nội dung ngoại lệ SQLAlchemy vì có thể chứa tham số câu lệnh (QA-202).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.clock import get_now
from app.core.config import ConfigurationError, Settings, get_settings
from app.db.models import LoginAttempt, UserSession
from app.db.session import session_factory_for
from app.services import audit, phone_challenges

EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_DATABASE = 3


def expired_session_filter(*, settings: Settings, now: datetime):  # type: ignore[no-untyped-def]
    """Điều kiện khớp các phiên mà resolve_session không còn chấp nhận. Giữ đồng bộ với services/auth.py."""
    idle_cutoff = now - timedelta(minutes=settings.session_idle_minutes)
    return or_(
        UserSession.expires_at <= now,
        UserSession.revoked_at.is_not(None),
        UserSession.last_seen_at <= idle_cutoff,
    )


def purge_expired_sessions(db: Session, *, settings: Settings, now: datetime) -> int:
    """Xóa phiên không còn dùng được và trả về số dòng đã xóa."""
    result = db.execute(delete(UserSession).where(expired_session_filter(settings=settings, now=now)))
    deleted = int(result.rowcount or 0)
    # SEC-02: thao tác vận hành có ghi audit (actor hệ thống, không phải người dùng).
    if deleted:
        audit.record(
            db,
            action="ops.sessions_purged",
            now=now,
            entity_type="maintenance",
            entity_id="purge-sessions",
            details={"count": deleted, "result": "success"},
        )
    db.commit()
    return deleted


def expired_login_attempt_filter(*, settings: Settings, now: datetime):  # type: ignore[no-untyped-def]
    """Dòng login_attempts không còn tác dụng: đã hết khóa, hoặc không khóa và đã cũ.

    Dòng không khóa (locked_until null) bị xóa khi updated_at cũ hơn login_lock_minutes, cùng
    khoảng thời gian đủ để bộ đếm hết hiệu lực nếu không có lần sai mới.
    """
    stale_cutoff = now - timedelta(minutes=settings.login_lock_minutes)
    return or_(
        and_(LoginAttempt.locked_until.is_not(None), LoginAttempt.locked_until <= now),
        and_(LoginAttempt.locked_until.is_(None), LoginAttempt.updated_at < stale_cutoff),
    )


def purge_login_attempts(db: Session, *, settings: Settings, now: datetime) -> int:
    """Xóa bộ đếm đăng nhập sai không còn cần và trả về số dòng đã xóa."""
    result = db.execute(delete(LoginAttempt).where(expired_login_attempt_filter(settings=settings, now=now)))
    deleted = int(result.rowcount or 0)
    if deleted:
        audit.record(
            db,
            action="ops.login_attempts_purged",
            now=now,
            entity_type="maintenance",
            entity_id="purge-login-attempts",
            details={"count": deleted, "result": "success"},
        )
    db.commit()
    return deleted


def _database_url(settings: Settings) -> str | None:
    try:
        return settings.require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return None


def run_purge_sessions(*, settings: Settings | None = None, now: datetime | None = None) -> int:
    current = settings if settings is not None else get_settings()
    url = _database_url(current)
    if url is None:
        return EXIT_CONFIG
    try:
        factory = session_factory_for(url)
        with factory() as db:
            deleted = purge_expired_sessions(db, settings=current, now=now if now is not None else get_now())
    except SQLAlchemyError:
        print("Không dọn được phiên. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return EXIT_DATABASE
    print(f"Đã xóa {deleted} phiên không còn dùng được.")
    return EXIT_OK


def run_purge_login_attempts(*, settings: Settings | None = None, now: datetime | None = None) -> int:
    current = settings if settings is not None else get_settings()
    url = _database_url(current)
    if url is None:
        return EXIT_CONFIG
    try:
        factory = session_factory_for(url)
        with factory() as db:
            deleted = purge_login_attempts(db, settings=current, now=now if now is not None else get_now())
    except SQLAlchemyError:
        print(
            "Không dọn được bộ đếm đăng nhập. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.",
            file=sys.stderr,
        )
        return EXIT_DATABASE
    print(f"Đã xóa {deleted} bộ đếm đăng nhập sai không còn cần.")
    return EXIT_OK


def purge_phone_auth(db: Session, *, now: datetime, batch_size: int = 200) -> dict[str, int]:
    """Dọn theo lô các bản ghi phone_challenges và phone_rate_buckets đã hết hạn."""
    total_challenges = 0
    total_buckets = 0
    while True:
        removed = phone_challenges.cleanup_expired_records(db, now=now, batch_size=batch_size)
        total_challenges += removed["challenges"]
        total_buckets += removed["buckets"]
        if removed["challenges"] < batch_size and removed["buckets"] < batch_size:
            break
    if total_challenges or total_buckets:
        audit.record(
            db,
            action="ops.phone_auth_purged",
            now=now,
            entity_type="maintenance",
            entity_id="purge-phone-auth",
            details={"challenges": total_challenges, "buckets": total_buckets, "result": "success"},
        )
    db.commit()
    return {"challenges": total_challenges, "buckets": total_buckets}


def run_purge_phone_auth(*, settings: Settings | None = None, now: datetime | None = None) -> int:
    current = settings if settings is not None else get_settings()
    url = _database_url(current)
    if url is None:
        return EXIT_CONFIG
    try:
        factory = session_factory_for(url)
        with factory() as db:
            removed = purge_phone_auth(db, now=now if now is not None else get_now())
    except SQLAlchemyError:
        print("Không dọn được dữ liệu xác thực điện thoại. Kiểm tra DATABASE_URL và PostgreSQL.", file=sys.stderr)
        return EXIT_DATABASE
    print(f"Đã xóa {removed['challenges']} yêu cầu OTP và {removed['buckets']} bucket hết hạn.")
    return EXIT_OK


def run_db_check(*, settings: Settings | None = None) -> int:
    """Dùng cho healthcheck của container backend. Chỉ chạy SELECT 1, không đọc dữ liệu người dùng."""
    current = settings if settings is not None else get_settings()
    url = _database_url(current)
    if url is None:
        return EXIT_CONFIG
    try:
        factory = session_factory_for(url)
        with factory() as db:
            db.execute(select(1)).scalar_one()
    except SQLAlchemyError:
        print("Chưa kết nối được PostgreSQL.", file=sys.stderr)
        return EXIT_DATABASE
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.maintenance", description="Bảo trì ứng dụng.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("purge-sessions", help="Xóa phiên hết hạn, bị thu hồi hoặc rảnh quá lâu.")
    commands.add_parser("purge-login-attempts", help="Xóa bộ đếm đăng nhập sai không còn cần.")
    commands.add_parser("purge-phone-auth", help="Xóa yêu cầu OTP và bucket giới hạn điện thoại hết hạn.")
    commands.add_parser("db-check", help="Kiểm tra kết nối PostgreSQL (healthcheck).")
    args = parser.parse_args(argv)
    if args.command == "purge-sessions":
        return run_purge_sessions()
    if args.command == "purge-login-attempts":
        return run_purge_login_attempts()
    if args.command == "purge-phone-auth":
        return run_purge_phone_auth()
    if args.command == "db-check":
        return run_db_check()
    return EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
