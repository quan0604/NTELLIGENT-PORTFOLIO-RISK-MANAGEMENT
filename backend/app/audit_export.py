"""SEC-02: xuất audit bằng credential chỉ-đọc và kiểm lại bản xuất.

    IPRM_AUDIT_EXPORT_DATABASE_URL=... IPRM_AUDIT_EXPORT_ACTOR=ops.audit \
        python -m app.audit_export export --out backup/audit-20261221.jsonl
    python -m app.audit_export verify --file backup/audit-20261221.jsonl \
        --manifest backup/audit-20261221.jsonl.manifest.json

Nguyên tắc:
- Đường xuất dùng DSN vận hành riêng (role SELECT-only, xem deploy/sql/audit-roles.sql), không dùng
  DATABASE_URL của ứng dụng. Hàm từ chối DSN trùng DATABASE_URL trừ khi --allow-app-dsn (chỉ cho test).
- Kết nối đặt chế độ READ ONLY ở mức phiên, nên không thể ghi audit từ đường xuất.
- JSONL chỉ có trường audit đã khai báo; manifest ghi SHA-256, số dòng, bộ lọc, actor, thời điểm và nguồn
  (không có mật khẩu). Không in DSN ra stdout/stderr.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.db.models import AuditLog
from app.db.session import make_engine

EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_DATABASE = 3
EXIT_INTEGRITY = 4

SCHEMA_VERSION = 1
TOOL = "iprm-audit-export/1"
REQUIRED_FIELDS = (
    "occurred_at",
    "actor_user_id",
    "action",
    "entity_type",
    "entity_id",
    "ip_address",
    "request_id",
    "details",
)


@dataclass(frozen=True)
class ExportResult:
    path: Path
    manifest_path: Path
    rows: int
    sha256: str
    first_occurred_at: str | None
    last_occurred_at: str | None


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def _parse_when(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return _utc(parsed)


def _safe_source(database_url: str) -> str:
    url = make_url(database_url)
    host = url.host or "local"
    port = f":{url.port}" if url.port else ""
    return f"{url.get_backend_name()}://{host}{port}/{url.database or ''}"


def _same_dsn(left: str, right: str) -> bool:
    return make_url(left).render_as_string(hide_password=True) == make_url(right).render_as_string(hide_password=True)


def _sanitize_actor(actor: str) -> str:
    cleaned = actor.strip()
    if not cleaned or len(cleaned) > 100 or any(ord(ch) < 32 or ch in '"\\' for ch in cleaned):
        raise ValueError("actor không hợp lệ (rỗng, quá dài hoặc chứa ký tự điều khiển)")
    return cleaned


def _audit_row(row: Any) -> dict[str, Any]:
    return {
        "occurred_at": _utc(row.occurred_at).isoformat() if row.occurred_at else None,
        "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
        "action": row.action,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "ip_address": str(row.ip_address) if row.ip_address else None,
        "request_id": row.request_id,
        "details": row.details,
    }


def _iter_rows(conn, *, since: datetime | None, until: datetime | None) -> Iterator[Any]:
    stmt = select(
        AuditLog.occurred_at,
        AuditLog.actor_user_id,
        AuditLog.action,
        AuditLog.entity_type,
        AuditLog.entity_id,
        AuditLog.ip_address,
        AuditLog.request_id,
        AuditLog.details,
    ).order_by(AuditLog.occurred_at.asc(), AuditLog.id.asc())
    if since is not None:
        stmt = stmt.where(AuditLog.occurred_at >= since)
    if until is not None:
        stmt = stmt.where(AuditLog.occurred_at < until)
    # stream_results: không nạp toàn bộ audit vào bộ nhớ.
    for row in conn.execution_options(stream_results=True).execute(stmt):
        yield row


def export_audit(
    *,
    database_url: str,
    out_path: str | Path,
    actor: str,
    since: datetime | None = None,
    until: datetime | None = None,
    app_database_url: str | None = None,
    allow_app_dsn: bool = False,
    search_path: str | None = None,
    now: datetime | None = None,
) -> ExportResult:
    actor = _sanitize_actor(actor)
    if app_database_url and _same_dsn(database_url, app_database_url) and not allow_app_dsn:
        raise ValueError("DSN xuất trùng DATABASE_URL của ứng dụng; dùng credential vận hành chỉ-đọc")
    since, until = _utc(since), _utc(until)
    if since and until and since >= until:
        raise ValueError("khoảng thời gian rỗng: since phải trước until")

    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = path.with_name(path.name + ".manifest.json")
    exported_at = (now or datetime.now(UTC)).astimezone(UTC)

    digest = hashlib.sha256()
    rows = 0
    first: str | None = None
    last: str | None = None
    engine = make_engine(database_url, search_path=search_path)
    try:
        with engine.connect() as conn:
            # READ ONLY ở mức phiên: kể cả role lỡ có quyền ghi cũng không ghi được từ đường xuất.
            conn.exec_driver_sql("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
            conn.commit()
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                for row in _iter_rows(conn, since=since, until=until):
                    payload = _audit_row(row)
                    line = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
                    handle.write(line)
                    digest.update(line.encode("utf-8"))
                    rows += 1
                    first = first or payload["occurred_at"]
                    last = payload["occurred_at"]
    finally:
        engine.dispose()

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "tool": TOOL,
        "exported_at": exported_at.isoformat(),
        "actor": actor,
        "source": _safe_source(database_url),
        "filters": {
            "since": since.isoformat() if since else None,
            "until": until.isoformat() if until else None,
        },
        "rows": rows,
        "first_occurred_at": first,
        "last_occurred_at": last,
        "sha256": digest.hexdigest(),
        "file": path.name,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ExportResult(
        path=path,
        manifest_path=manifest_path,
        rows=rows,
        sha256=manifest["sha256"],
        first_occurred_at=first,
        last_occurred_at=last,
    )


def verify_export(*, file_path: str | Path, manifest_path: str | Path) -> dict[str, Any]:
    """Kiểm SHA-256, số dòng và trường bắt buộc; trả manifest khi hợp lệ."""
    path = Path(file_path)
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    digest = hashlib.sha256()
    rows = 0
    with path.open("rb") as handle:
        for raw in handle:
            digest.update(raw)
            if not raw.strip():
                continue
            item = json.loads(raw.decode("utf-8"))
            missing = [field for field in REQUIRED_FIELDS if field not in item]
            if missing:
                raise ValueError(f"dòng {rows + 1} thiếu trường: {missing}")
            rows += 1
    if digest.hexdigest() != manifest.get("sha256"):
        raise ValueError("SHA-256 không khớp manifest")
    if rows != manifest.get("rows"):
        raise ValueError(f"số dòng không khớp manifest ({rows} != {manifest.get('rows')})")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.audit_export", description="Xuất/kiểm audit SEC-02.")
    commands = parser.add_subparsers(dest="command", required=True)

    export_cmd = commands.add_parser("export", help="Xuất audit ra JSONL + manifest.")
    export_cmd.add_argument("--out", required=True, help="Đường dẫn tệp JSONL.")
    export_cmd.add_argument("--actor", default=os.environ.get("IPRM_AUDIT_EXPORT_ACTOR", ""))
    export_cmd.add_argument("--since", default=None, help="ISO-8601, bao gồm.")
    export_cmd.add_argument("--until", default=None, help="ISO-8601, loại trừ.")
    export_cmd.add_argument(
        "--allow-app-dsn",
        action="store_true",
        help="Chỉ dùng cho test: cho phép DSN trùng DATABASE_URL.",
    )

    verify_cmd = commands.add_parser("verify", help="Kiểm SHA-256/số dòng của bản xuất.")
    verify_cmd.add_argument("--file", required=True)
    verify_cmd.add_argument("--manifest", required=True)

    args = parser.parse_args(argv)
    if args.command == "verify":
        try:
            manifest = verify_export(file_path=args.file, manifest_path=args.manifest)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Bản xuất KHÔNG hợp lệ: {exc}", file=sys.stderr)
            return EXIT_INTEGRITY
        print(f"Bản xuất hợp lệ: {manifest.get('rows')} dòng, SHA-256 {manifest.get('sha256')}.")
        return EXIT_OK

    database_url = os.environ.get("IPRM_AUDIT_EXPORT_DATABASE_URL", "")
    if not database_url:
        print("Thiếu IPRM_AUDIT_EXPORT_DATABASE_URL (credential vận hành chỉ-đọc).", file=sys.stderr)
        return EXIT_CONFIG
    if not args.actor:
        print("Thiếu --actor hoặc IPRM_AUDIT_EXPORT_ACTOR.", file=sys.stderr)
        return EXIT_CONFIG
    try:
        result = export_audit(
            database_url=database_url,
            out_path=args.out,
            actor=args.actor,
            since=_parse_when(args.since),
            until=_parse_when(args.until),
            app_database_url=os.environ.get("DATABASE_URL"),
            allow_app_dsn=args.allow_app_dsn,
        )
    except ValueError as exc:
        print(f"Không xuất được: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except Exception as exc:  # noqa: BLE001 - không in DSN hay chi tiết kết nối
        print(f"Lỗi cơ sở dữ liệu khi xuất audit: {type(exc).__name__}", file=sys.stderr)
        return EXIT_DATABASE
    print(
        f"Đã xuất {result.rows} dòng audit -> {result.path} "
        f"(manifest {result.manifest_path.name}, SHA-256 {result.sha256})."
    )
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
