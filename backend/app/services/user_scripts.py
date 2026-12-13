"""Dịch vụ lưu và quản lý script người dùng (v3 Task 44). Server chỉ lưu, không thực thi."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import User, UserScript

MAX_SCRIPTS_PER_USER = 20
LIMIT_MESSAGE = "Bạn đã lưu tối đa 20 script. Xóa bớt trước khi lưu thêm."
NOT_FOUND_MESSAGE = "Không tìm thấy script này."
CONFLICT_MESSAGE = "Script đã được cập nhật ở nơi khác. Hãy tải lại rồi thử lại."


def list_scripts(db: Session, *, user_id: uuid.UUID) -> list[UserScript]:
    stmt = (
        select(UserScript)
        .where(UserScript.user_id == user_id)
        .order_by(UserScript.updated_at.desc(), UserScript.created_at.desc(), UserScript.id.desc())
    )
    return list(db.scalars(stmt).all())


def _script_count(db: Session, user_id: uuid.UUID) -> int:
    return int(
        db.scalar(select(func.count()).select_from(UserScript).where(UserScript.user_id == user_id)) or 0
    )


def create_script(
    db: Session,
    *,
    user_id: uuid.UUID,
    name: str,
    code: str,
    kind: str,
    now: datetime,
) -> UserScript:
    """Tạo script mới. Khóa dòng User để hai request đồng thời không vượt giới hạn 20."""
    db.execute(select(User.id).where(User.id == user_id).with_for_update()).scalar_one()
    if _script_count(db, user_id) >= MAX_SCRIPTS_PER_USER:
        db.rollback()
        raise ApiError(409, "script_limit", LIMIT_MESSAGE)
    ts = now.astimezone(UTC)
    row = UserScript(
        user_id=user_id,
        name=name,
        code=code,
        kind=kind,
        created_at=ts,
        updated_at=ts,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _owned_locked(db: Session, user_id: uuid.UUID, script_id: uuid.UUID) -> UserScript:
    row = db.scalar(
        select(UserScript)
        .where(UserScript.id == script_id, UserScript.user_id == user_id)
        .with_for_update()
    )
    if row is None:
        db.rollback()
        raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
    return row


def update_script(
    db: Session,
    *,
    user_id: uuid.UUID,
    script_id: uuid.UUID,
    name: str,
    code: str,
    kind: str,
    base_updated_at: datetime,
    now: datetime,
) -> UserScript:
    """Cập nhật script với khóa dòng và kiểm tra base_updated_at chống ghi đè xung đột."""
    row = _owned_locked(db, user_id, script_id)
    current = row.updated_at.astimezone(UTC)
    expected = base_updated_at.astimezone(UTC)
    if current != expected:
        db.rollback()
        raise ApiError(409, "script_conflict", CONFLICT_MESSAGE)

    ts = now.astimezone(UTC)
    if ts <= current:
        ts = current + timedelta(microseconds=1)
    row.name = name
    row.code = code
    row.kind = kind
    row.updated_at = ts
    db.commit()
    db.refresh(row)
    return row


def delete_script(db: Session, *, user_id: uuid.UUID, script_id: uuid.UUID) -> None:
    row = _owned_locked(db, user_id, script_id)
    db.delete(row)
    db.commit()
