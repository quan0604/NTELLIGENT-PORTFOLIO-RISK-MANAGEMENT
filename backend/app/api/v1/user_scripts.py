"""API /scripts cho lưu, cập nhật và xóa script người dùng (v3 Task 44)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import CsrfAuth, CurrentAuth
from app.core.clock import get_now
from app.db.models import UserScript
from app.db.session import get_db
from app.schemas.user_scripts import (
    ScriptKind,
    UserScriptCreate,
    UserScriptList,
    UserScriptOut,
    UserScriptUpdate,
)
from app.services import user_scripts as service

router = APIRouter(tags=["scripts"])

DbSession = Annotated[Session, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]


def _out(row: UserScript) -> UserScriptOut:
    kind: ScriptKind = "strategy" if row.kind == "strategy" else "indicator"
    return UserScriptOut(
        id=str(row.id),
        name=row.name,
        code=row.code,
        kind=kind,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/scripts", response_model=UserScriptList, operation_id="listScripts")
def list_scripts(auth: CurrentAuth, db: DbSession) -> UserScriptList:
    rows = service.list_scripts(db, user_id=auth.user.id)
    return UserScriptList(items=[_out(r) for r in rows])


@router.post("/scripts", status_code=201, response_model=UserScriptOut, operation_id="createScript")
def create_script(body: UserScriptCreate, auth: CsrfAuth, db: DbSession, now: Now) -> UserScriptOut:
    row = service.create_script(
        db,
        user_id=auth.user.id,
        name=body.name,
        code=body.code,
        kind=body.kind,
        now=now,
    )
    return _out(row)


@router.put("/scripts/{script_id}", response_model=UserScriptOut, operation_id="updateScript")
def update_script(
    script_id: uuid.UUID,
    body: UserScriptUpdate,
    auth: CsrfAuth,
    db: DbSession,
    now: Now,
) -> UserScriptOut:
    row = service.update_script(
        db,
        user_id=auth.user.id,
        script_id=script_id,
        name=body.name,
        code=body.code,
        kind=body.kind,
        base_updated_at=body.base_updated_at,
        now=now,
    )
    return _out(row)


@router.delete("/scripts/{script_id}", status_code=204, operation_id="deleteScript")
def delete_script(script_id: uuid.UUID, auth: CsrfAuth, db: DbSession) -> Response:
    service.delete_script(db, user_id=auth.user.id, script_id=script_id)
    return Response(status_code=204)
