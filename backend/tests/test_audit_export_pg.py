"""SEC-02: xuất audit bằng DSN riêng, manifest SHA-256 và chế độ chỉ-đọc."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.audit_export import export_audit, verify_export
from app.services import audit
from tests.conftest import PG_URL, START

pytestmark = pytest.mark.postgres


def _schema(db_session: Session) -> str:
    return str(db_session.execute(text("select current_schema()")).scalar_one())


def test_export_audit_writes_jsonl_and_manifest(db_session: Session, tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert PG_URL is not None
    audit.record(
        db_session,
        action="auth.login_failed",
        now=START,
        request_id="req_export00001",
        details={"reason": "wrong_password", "result": "denied"},
    )
    audit.record(
        db_session,
        action="auth.sessions_revoked",
        now=datetime.fromisoformat("2026-11-16T09:05:00+00:00"),
        request_id="req_export00002",
        details={"count": 2, "reason": "password_reset", "result": "revoked"},
    )
    db_session.commit()

    out = tmp_path / "audit.jsonl"
    result = export_audit(
        database_url=PG_URL,
        out_path=out,
        actor="ops.audit.sec02",
        search_path=_schema(db_session),
    )

    lines = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [row["action"] for row in lines] == ["auth.login_failed", "auth.sessions_revoked"]
    assert all(row["request_id"].startswith("req_export") for row in lines)
    assert result.rows == 2
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["actor"] == "ops.audit.sec02"
    assert manifest["rows"] == 2
    assert manifest["sha256"] == result.sha256
    # Không có mật khẩu DSN trong manifest.
    assert "pg-secret" not in json.dumps(manifest)
    assert verify_export(file_path=out, manifest_path=result.manifest_path)["rows"] == 2


def test_export_refuses_app_dsn_by_default(db_session: Session, tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert PG_URL is not None
    with pytest.raises(ValueError, match="trùng DATABASE_URL"):
        export_audit(
            database_url=PG_URL,
            out_path=tmp_path / "audit.jsonl",
            actor="ops.audit.sec02",
            app_database_url=PG_URL,
            search_path=_schema(db_session),
        )
    assert not (tmp_path / "audit.jsonl").exists()


def test_verify_detects_tampering(db_session: Session, tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert PG_URL is not None
    audit.record(db_session, action="auth.logout", now=START, details={"result": "revoked"})
    db_session.commit()
    out = tmp_path / "audit.jsonl"
    result = export_audit(
        database_url=PG_URL,
        out_path=out,
        actor="ops.audit.sec02",
        search_path=_schema(db_session),
    )
    out.write_text(
        out.read_text(encoding="utf-8").replace('"action":"auth.logout"', '"action":"auth.logout" '),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="không khớp"):
        verify_export(file_path=out, manifest_path=result.manifest_path)


def test_export_since_until_filters(db_session: Session, tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert PG_URL is not None
    audit.record(db_session, action="auth.logout", now=START, request_id="req_before0001")
    db_session.commit()
    from datetime import UTC

    out = tmp_path / "audit.jsonl"
    result = export_audit(
        database_url=PG_URL,
        out_path=out,
        actor="ops.audit.sec02",
        since=datetime(2026, 11, 16, 9, 1, tzinfo=UTC),
        search_path=_schema(db_session),
    )
    assert result.rows == 0
