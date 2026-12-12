from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import ChartDrawing, Instrument


def get_document(db: Session, user_id: Any, instrument: Instrument) -> tuple[int, list[dict[str, Any]]]:
    row = db.get(ChartDrawing, (user_id, instrument.id))
    if row is None:
        return 0, []
    return row.version, list(row.document["drawings"])


def put_document(db: Session, user_id: Any, instrument: Instrument, base_version: int, drawings: list[dict[str, Any]]) -> tuple[int, list[dict[str, Any]]]:
    """Conditional upsert makes version zero safe against simultaneous first writes."""
    now = datetime.now(UTC)
    stmt = insert(ChartDrawing).values(
        user_id=user_id, instrument_id=instrument.id, document={"drawings": drawings}, version=1, updated_at=now
    ).on_conflict_do_update(
        index_elements=[ChartDrawing.user_id, ChartDrawing.instrument_id],
        set_={"document": {"drawings": drawings}, "version": ChartDrawing.version + 1, "updated_at": now},
        where=ChartDrawing.version == base_version,
    ).returning(ChartDrawing.version, ChartDrawing.document)
    result = db.execute(stmt).first()
    if result is None:
        db.rollback()
        raise ApiError(409, "drawings_conflict", "Bản vẽ đã được cập nhật ở nơi khác. Hãy tải lại rồi thử lại.")
    db.commit()
    return result.version, list(result.document["drawings"])
