"""Lệnh quản trị từ dòng lệnh (D18).

    uv run --locked python -m app.cli create-admin --email <email>

Mật khẩu đọc từ biến môi trường ADMIN_PASSWORD, nếu không có thì nhắc nhập (không hiển thị).
Không nhận mật khẩu qua tham số dòng lệnh và không in mật khẩu ra màn hình.
Không có tài khoản hay mật khẩu quản trị mặc định.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.clock import get_now
from app.core.config import ConfigurationError, get_settings
from app.core.security import hash_password
from app.db.models import User
from app.db.session import session_factory_for
from app.services import assets as assets_service
from app.services.auth import default_display_name, normalize_email, password_policy_details


def create_admin(email: str) -> int:
    normalized = normalize_email(email)
    password = os.environ.get("ADMIN_PASSWORD")
    if password is None:
        password = getpass.getpass("Mật khẩu quản trị viên (không hiển thị): ")

    details = password_policy_details(password, normalized)
    if details:
        for item in details:
            print(f"Mật khẩu không hợp lệ: {item['message']}", file=sys.stderr)
        return 1

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        factory = session_factory_for(url)
        with factory() as db:
            exists = db.scalar(select(User.id).where(func.lower(User.email) == normalized))
            if exists is not None:
                print("Email này đã có tài khoản. Không thay đổi tài khoản hiện có.", file=sys.stderr)
                return 1
            now = get_now()
            db.add(
                User(
                    id=uuid.uuid4(),
                    email=normalized,
                    password_hash=hash_password(password),
                    display_name=default_display_name(normalized),
                    role="admin",
                    is_active=True,
                    failed_login_count=0,
                    locked_until=None,
                    last_login_at=None,
                    created_at=now,
                    updated_at=now,
                )
            )
            db.commit()
    except SQLAlchemyError:
        # Không in lỗi SQLAlchemy: thông điệp có thể chứa tham số câu lệnh (QA-202).
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(f"Đã tạo tài khoản quản trị viên: {normalized}")
    return 0


def seed_assets(path: Path) -> int:
    try:
        items = assets_service.load_seed_file(path)
    except assets_service.SeedError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        url = get_settings().require_database_url()
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        with session_factory_for(url)() as db:
            count = assets_service.upsert_assets(db, items)
            db.commit()
    except SQLAlchemyError:
        # Không in lỗi SQLAlchemy: thông điệp có thể chứa tham số câu lệnh (QA-202).
        print("Không ghi được cơ sở dữ liệu. Kiểm tra DATABASE_URL và trạng thái PostgreSQL.", file=sys.stderr)
        return 3
    print(f"Đã nạp {count} mã vào danh mục tài sản.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Lệnh quản trị ứng dụng.")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="Tạo tài khoản quản trị viên.")
    admin.add_argument("--email", required=True, help="Email đăng nhập của quản trị viên.")
    seed = commands.add_parser("seed-assets", help="Nạp danh mục mã từ tệp JSON (idempotent).")
    seed.add_argument("--file", required=True, help="Đường dẫn tệp JSON có khóa assets[].")
    args = parser.parse_args(argv)
    if args.command == "create-admin":
        return create_admin(args.email)
    if args.command == "seed-assets":
        return seed_assets(Path(args.file))
    return 2


if __name__ == "__main__":
    sys.exit(main())
