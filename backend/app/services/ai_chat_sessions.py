"""Dịch vụ lưu trữ phiên trò chuyện AI (PostgreSQL) & tìm kiếm toàn văn nội dung tin nhắn."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
import uuid

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError, field_detail
from app.db.models import AiChatMessage, AiChatSession
from app.schemas.ai_chat import (
    AiChatChannel,
    AiChatMessageOut,
    AiChatSessionDetailOut,
    AiChatSessionListOut,
    AiChatSessionOut,
)

DEFAULT_SESSION_TITLE = "Đoạn chat mới"
_MAX_AUTO_TITLE_LEN = 72
_MAX_PREVIEW_LEN = 120


def derive_session_title(message: str) -> str:
    """Rút gọn tin nhắn đầu tiên làm tiêu đề phiên chat."""
    normalized = " ".join(message.split())
    if not normalized:
        return DEFAULT_SESSION_TITLE
    if len(normalized) <= _MAX_AUTO_TITLE_LEN:
        return normalized
    return normalized[: _MAX_AUTO_TITLE_LEN - 1].rstrip() + "…"


def escape_like(term: str) -> str:
    """Thoát ký tự wildcard LIKE (\\, %, _) để tìm kiếm chuỗi nguyên văn."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def extract_match_snippet(content: str, query: str, radius: int = 45) -> str | None:
    """Trích đoạn nội dung quanh vị trí khớp đầu tiên (không phân biệt hoa thường)."""
    q = " ".join(query.split())
    if not q:
        return None
    normalized = " ".join(content.split())
    if not normalized:
        return None
    idx = normalized.lower().find(q.lower())
    if idx < 0:
        return None
    start = max(0, idx - radius)
    end = min(len(normalized), idx + len(q) + radius)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(normalized) else ""
    return f"{prefix}{normalized[start:end].strip()}{suffix}"


def _truncate_preview(content: str | None) -> str | None:
    if not content:
        return None
    normalized = " ".join(content.split())
    if not normalized:
        return None
    if len(normalized) <= _MAX_PREVIEW_LEN:
        return normalized
    return normalized[: _MAX_PREVIEW_LEN - 1].rstrip() + "…"


def upstream_session_id_for(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    """Sinh session_id an toàn URL và cô lập theo (user_id, session_id) cho upstream AI."""
    return f"u-{user_id.hex}-{session_id.hex}"


class StreamTextAccumulator:
    """Gom văn bản assistant đã làm sạch qua các sự kiện SSE `delta` và `replace`."""

    def __init__(self) -> None:
        self._parts: list[str] = []

    def add_delta(self, text: str) -> None:
        if text:
            self._parts.append(text)

    def replace(self, text: str) -> None:
        self._parts = [text] if text else []

    def value(self) -> str:
        return "".join(self._parts)


def _get_owned_session(db: Session, *, user_id: uuid.UUID, session_id: uuid.UUID) -> AiChatSession:
    session = db.execute(
        select(AiChatSession).where(
            AiChatSession.id == session_id,
            AiChatSession.user_id == user_id,
        )
    ).scalar_one_or_none()
    if session is None:
        raise ApiError(404, "not_found", "Không tìm thấy phiên trò chuyện.")
    return session


def ensure_owned_session(db: Session, *, user_id: uuid.UUID, session_id: uuid.UUID) -> AiChatSession:
    """Xác thực quyền sở hữu phiên (404 nếu không tồn tại hoặc thuộc user khác) mà chưa ghi DB."""
    return _get_owned_session(db, user_id=user_id, session_id=session_id)


def _to_session_out(
    session: AiChatSession,
    *,
    message_count: int = 0,
    preview: str | None = None,
    match_snippet: str | None = None,
) -> AiChatSessionOut:
    return AiChatSessionOut(
        id=session.id,
        channel=session.channel,  # type: ignore[arg-type]
        title=session.title,
        message_count=message_count,
        preview=preview,
        match_snippet=match_snippet,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def _session_stats(db: Session, session_id: uuid.UUID) -> tuple[int, str | None]:
    count = int(
        db.execute(select(func.count(AiChatMessage.id)).where(AiChatMessage.session_id == session_id)).scalar_one()
        or 0
    )
    last_content = db.execute(
        select(AiChatMessage.content)
        .where(AiChatMessage.session_id == session_id)
        .order_by(AiChatMessage.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return count, _truncate_preview(last_content)


def list_sessions(
    db: Session,
    *,
    user_id: uuid.UUID,
    channel: AiChatChannel = "drawer",
    query: str | None = None,
    limit: int = 30,
) -> AiChatSessionListOut:
    safe_limit = max(1, min(limit, 100))
    clean_query = (query or "").strip()

    stmt = select(AiChatSession).where(
        AiChatSession.user_id == user_id,
        AiChatSession.channel == channel,
    )
    pattern: str | None = None
    if clean_query:
        pattern = f"%{escape_like(clean_query)}%"
        msg_match = exists(
            select(1).where(
                AiChatMessage.session_id == AiChatSession.id,
                AiChatMessage.content.ilike(pattern, escape="\\"),
            )
        )
        stmt = stmt.where(or_(AiChatSession.title.ilike(pattern, escape="\\"), msg_match))

    sessions = list(
        db.execute(stmt.order_by(AiChatSession.updated_at.desc()).limit(safe_limit)).scalars().all()
    )
    if not sessions:
        return AiChatSessionListOut(items=[])

    session_ids = [s.id for s in sessions]

    # Batch message counts
    count_rows = db.execute(
        select(AiChatMessage.session_id, func.count(AiChatMessage.id))
        .where(AiChatMessage.session_id.in_(session_ids))
        .group_by(AiChatMessage.session_id)
    ).all()
    counts: dict[uuid.UUID, int] = {sid: int(cnt) for sid, cnt in count_rows}

    # Batch latest message preview per session
    latest_id_subq = (
        select(AiChatMessage.session_id, func.max(AiChatMessage.id).label("max_id"))
        .where(AiChatMessage.session_id.in_(session_ids))
        .group_by(AiChatMessage.session_id)
        .subquery()
    )
    latest_rows = db.execute(
        select(AiChatMessage.session_id, AiChatMessage.content).join(
            latest_id_subq, AiChatMessage.id == latest_id_subq.c.max_id
        )
    ).all()
    previews: dict[uuid.UUID, str | None] = {sid: _truncate_preview(content) for sid, content in latest_rows}

    # Batch matching message snippets when searching
    snippets: dict[uuid.UUID, str | None] = {}
    if clean_query and pattern is not None:
        matched_rows = db.execute(
            select(AiChatMessage.session_id, AiChatMessage.content)
            .where(
                AiChatMessage.session_id.in_(session_ids),
                AiChatMessage.content.ilike(pattern, escape="\\"),
            )
            .order_by(AiChatMessage.id.desc())
        ).all()
        for sid, content in matched_rows:
            if sid not in snippets:
                snippets[sid] = extract_match_snippet(content, clean_query)

    items = [
        _to_session_out(
            s,
            message_count=counts.get(s.id, 0),
            preview=previews.get(s.id),
            match_snippet=snippets.get(s.id),
        )
        for s in sessions
    ]
    return AiChatSessionListOut(items=items)


def create_session(
    db: Session,
    *,
    user_id: uuid.UUID,
    channel: AiChatChannel,
    title: str | None,
    now: datetime,
) -> AiChatSessionOut:
    normalized = " ".join(title.split()) if title else ""
    clean_title = normalized[:160] if normalized else DEFAULT_SESSION_TITLE
    session = AiChatSession(
        id=uuid.uuid4(),
        user_id=user_id,
        channel=channel,
        title=clean_title,
        created_at=now,
        updated_at=now,
    )
    db.add(session)
    db.commit()
    return _to_session_out(session, message_count=0, preview=None, match_snippet=None)


def get_session_detail(
    db: Session,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
) -> AiChatSessionDetailOut:
    session = _get_owned_session(db, user_id=user_id, session_id=session_id)
    rows = list(
        db.execute(
            select(AiChatMessage)
            .where(AiChatMessage.session_id == session.id)
            .order_by(AiChatMessage.id.asc())
        )
        .scalars()
        .all()
    )
    messages = [
        AiChatMessageOut(
            id=row.id,
            role=row.role,  # type: ignore[arg-type]
            content=row.content,
            created_at=row.created_at,
        )
        for row in rows
    ]
    preview = _truncate_preview(rows[-1].content) if rows else None
    return AiChatSessionDetailOut(
        session=_to_session_out(session, message_count=len(messages), preview=preview),
        messages=messages,
    )


def rename_session(
    db: Session,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    title: str,
    now: datetime,
) -> AiChatSessionOut:
    clean_title = " ".join(title.split())
    if not clean_title:
        raise ApiError(
            422,
            "validation_error",
            "Dữ liệu không hợp lệ.",
            details=[field_detail("title", "required", "Tiêu đề phiên trò chuyện không được để trống.")],
        )
    session = _get_owned_session(db, user_id=user_id, session_id=session_id)
    session.title = clean_title[:160]
    session.updated_at = now
    db.commit()
    count, preview = _session_stats(db, session.id)
    return _to_session_out(session, message_count=count, preview=preview)


def delete_session(
    db: Session,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
) -> str:
    session = _get_owned_session(db, user_id=user_id, session_id=session_id)
    upstream_id = upstream_session_id_for(user_id, session.id)
    db.delete(session)
    db.commit()
    return upstream_id


def recent_user_messages(db: Session, *, session_id: uuid.UUID) -> list[str]:
    """Read recent prompts after the caller verifies session ownership."""
    return list(db.scalars(
        select(AiChatMessage.content)
        .where(AiChatMessage.session_id == session_id, AiChatMessage.role == "user")
        .order_by(AiChatMessage.id.desc())
        .limit(5)
    ))


def resolve_or_create_stream_session(
    db: Session,
    *,
    user_id: uuid.UUID,
    channel: AiChatChannel,
    session_id: uuid.UUID | None,
    message: str,
    now: datetime,
    assistant_reply: str | None = None,
) -> AiChatSession:
    if session_id is not None:
        session = _get_owned_session(db, user_id=user_id, session_id=session_id)
        if session.title == DEFAULT_SESSION_TITLE:
            existing_count = int(
                db.execute(
                    select(func.count(AiChatMessage.id)).where(AiChatMessage.session_id == session.id)
                ).scalar_one()
                or 0
            )
            if existing_count == 0:
                session.title = derive_session_title(message)
    else:
        session = AiChatSession(
            id=uuid.uuid4(),
            user_id=user_id,
            channel=channel,
            title=derive_session_title(message),
            created_at=now,
            updated_at=now,
        )
        db.add(session)
        db.flush()

    db.add(
        AiChatMessage(
            session_id=session.id,
            role="user",
            content=message,
            created_at=now,
        )
    )
    if assistant_reply is not None:
        db.add(
            AiChatMessage(
                session_id=session.id, role="assistant", content=assistant_reply, created_at=now,
            )
        )
    session.updated_at = now
    db.commit()
    return session


def append_assistant_message(
    session_factory: Callable[[], Session],
    *,
    session_id: uuid.UUID,
    content: str,
    now: datetime,
) -> None:
    if not content or not content.strip():
        return
    with session_factory() as db:
        session = db.get(AiChatSession, session_id)
        if session is None:
            return
        db.add(
            AiChatMessage(
                session_id=session.id,
                role="assistant",
                content=content,
                created_at=now,
            )
        )
        session.updated_at = now
        db.commit()
