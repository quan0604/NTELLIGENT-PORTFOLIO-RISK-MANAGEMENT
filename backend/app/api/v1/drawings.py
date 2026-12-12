from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.core.errors import ApiError
from app.db.session import get_db
from app.schemas.drawings import DrawingsOut, DrawingsPut
from app.services import drawings as service
from app.services.instruments import get_instrument

router = APIRouter(tags=["drawings"])
DbSession = Annotated[Session, Depends(get_db)]
MAX_BODY_BYTES = 48 * 1024


async def _read_limited(request: Request) -> bytes:
    length = request.headers.get("content-length")
    if length is not None and length.isdecimal() and int(length) > MAX_BODY_BYTES:
        raise ApiError(413, "drawings_too_large", "Thân yêu cầu bản vẽ tối đa 48 KiB.")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_BODY_BYTES:
            raise ApiError(413, "drawings_too_large", "Thân yêu cầu bản vẽ tối đa 48 KiB.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/instruments/{instrument_id}/drawings", response_model=DrawingsOut, response_model_exclude_none=True, operation_id="getInstrumentDrawings")
def get_drawings(instrument_id: str, auth: CurrentAuth, db: DbSession) -> DrawingsOut:
    instrument = get_instrument(db, instrument_id)
    version, items = service.get_document(db, auth.user.id, instrument)
    return DrawingsOut(version=version, drawings=items)


@router.put("/instruments/{instrument_id}/drawings", response_model=DrawingsOut, response_model_exclude_none=True, operation_id="putInstrumentDrawings")
async def put_drawings(instrument_id: str, request: Request, auth: CsrfAuth, db: DbSession) -> DrawingsOut:
    raw = await _read_limited(request)
    try:
        payload = DrawingsPut.model_validate(json.loads(raw))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.") from None
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    instrument = get_instrument(db, instrument_id)
    version, items = service.put_document(
        db, auth.user.id, instrument, payload.base_version,
        [item.model_dump(mode="json", exclude_none=True) for item in payload.drawings],
    )
    return DrawingsOut(version=version, drawings=items)
