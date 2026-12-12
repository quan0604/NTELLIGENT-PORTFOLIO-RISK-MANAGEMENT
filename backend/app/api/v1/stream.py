"""Luồng SSE trực tiếp của bàn biểu đồ (v3 Task 21): GET /api/v1/stream?bar=<id>:<khung>&watch=<id,id,…>.

Route không dùng CurrentAuth hay get_db: phiên sống suốt luồng nên mỗi lần đọc tự mở và đóng phiên ngắn.
Thứ tự kiểm: phiên (401), tham số (422), mã của khung (404).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.api.deps import SESSION_COOKIE_NAME
from app.core.clock import get_now
from app.core.config import Settings, get_settings
from app.core.errors import ApiError, field_detail
from app.db.session import session_factory_for
from app.services.auth import UNAUTHENTICATED_MESSAGE
from app.services.stream import StreamTiming, open_check, sse_frames

router = APIRouter(tags=["stream"])

INTERVALS = ("1m", "5m", "15m", "1h", "4h", "1d")
WATCH_MAX = 50
_BAR_PATTERN = re.compile(r"([1-9][0-9]{0,17}):(1m|5m|15m|1h|4h|1d)")
_ID_PATTERN = re.compile(r"[1-9][0-9]{0,17}")
_VALIDATION_MESSAGE = "Dữ liệu không hợp lệ."
_STREAM_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def get_session_factory(settings: Annotated[Settings, Depends(get_settings)]) -> sessionmaker[Session]:
    """Nguồn phiên ngắn cho luồng. Test thay bằng factory của schema thử."""
    return session_factory_for(settings.require_database_url())


def get_stream_timing() -> StreamTiming:
    """Thời lượng mặc định: poll 1 giây, ping 15 giây, đóng sau 600 giây. Test thay bằng giá trị ngắn."""
    return StreamTiming()


def get_stream_clock() -> Callable[[], datetime]:
    """Đồng hồ cho từng vòng đọc. Trả get_now để test có thể thay đồng hồ giả qua dependency này."""
    return get_now


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", _VALIDATION_MESSAGE, details=[field_detail(field, code, message)])


def _parse_bar(raw: str | None) -> tuple[int, str] | None:
    if raw is None:
        return None
    match = _BAR_PATTERN.fullmatch(raw)
    if match is None:
        raise _invalid("bar", "invalid_format", "Tham số bar có dạng <id>:<khung>, khung là 1m, 5m, 15m, 1h, 4h hoặc 1d.")
    return int(match.group(1)), match.group(2)


def _parse_watch(raw: str | None) -> list[int]:
    if raw is None or raw == "":
        return []
    parts = raw.split(",")
    if len(parts) > WATCH_MAX:
        raise _invalid("watch", "out_of_range", f"Tham số watch tối đa {WATCH_MAX} mã.")
    ids: list[int] = []
    for part in parts:
        if not _ID_PATTERN.fullmatch(part):
            raise _invalid("watch", "invalid_format", "Tham số watch là danh sách id cách nhau bằng dấu phẩy.")
        ids.append(int(part))
    return ids


@router.get("/stream", operation_id="streamEvents")
async def stream_events(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    clock: Annotated[Callable[[], datetime], Depends(get_stream_clock)],
    timing: Annotated[StreamTiming, Depends(get_stream_timing)],
    bar: str | None = None,
    watch: str | None = None,
) -> StreamingResponse:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise ApiError(401, "unauthenticated", UNAUTHENTICATED_MESSAGE)
    bar_pair = _parse_bar(bar)
    watch_ids = _parse_watch(watch)

    def check() -> None:
        with factory() as db:
            open_check(db, settings=settings, token=token, now=clock(), bar=bar_pair)

    await run_in_threadpool(check)
    frames = sse_frames(
        factory=factory,
        settings=settings,
        token=token,
        bar=bar_pair,
        watch_ids=watch_ids,
        now=clock,
        is_disconnected=request.is_disconnected,
        timing=timing,
    )
    return StreamingResponse(frames, media_type="text/event-stream; charset=utf-8", headers=_STREAM_HEADERS)
