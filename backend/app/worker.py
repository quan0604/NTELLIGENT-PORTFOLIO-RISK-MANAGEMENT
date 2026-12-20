"""Khung worker v2: APScheduler, CLI chạy một lượt và bảng job_runs cho QA.

Bảng sản phẩm ``job_runs`` thuộc migration 0008 của T32. Trong T23, worker tự tạo
bảng trong schema QA được chỉ định (mặc định ``qa``) để CLI chạy được trên DB QA
riêng. Không tạo migration sản phẩm ở lượt này.

Chạy một lượt::

    python -m app.worker --once --job sample --as-of 2026-10-15 --schema qa

Chạy lịch (dùng trong service worker)::

    python -m app.worker

Tác vụ sản phẩm (V2B3, ghi bảng job_runs của migration 0008, không dùng schema QA)::

    python -m app.worker --once --job match-paper-orders --as-of 2026-11-02
    python -m app.worker --once --job evaluate-alerts --as-of 2026-11-02 --observations <tệp json>

Tác vụ V2B4 (ghi job_runs, idempotent theo as_of)::

    python -m app.worker --once --job build-reports
    python -m app.worker --once --job summarize-news --as-of 2026-11-02
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.clock import get_now
from app.core.config import ConfigurationError, Settings, get_settings
from app.core.version import API_VERSION
from app.db.models import JobRun
from app.db.session import session_factory_for
from app.services import alert_evaluation, paper_trading

DEFAULT_SCHEMA = "qa"
DEFAULT_JOB = "sample"
PRODUCT_JOBS = ("match-paper-orders", "evaluate-alerts")
# V2B4: build-reports xử lý báo cáo đang queued (tệp ghi vào volume dùng chung); summarize-news gửi lô tóm tắt tin.
B4_JOBS = ("build-reports", "summarize-news")
_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]*$")


def _schema(schema: str) -> str:
    if not _SCHEMA_RE.fullmatch(schema):
        raise ValueError(f"Tên schema QA không hợp lệ: {schema!r}")
    return schema


def ensure_job_runs(session: Any, schema: str = DEFAULT_SCHEMA) -> None:
    """Tạo schema QA và bảng job_runs nếu chưa có. Chỉ dùng cho QA/T23."""
    name = _schema(schema)
    session.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{name}"'))
    session.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS "{name}".job_runs (
                id UUID PRIMARY KEY,
                job TEXT NOT NULL,
                as_of DATE,
                started_at TIMESTAMPTZ NOT NULL,
                finished_at TIMESTAMPTZ,
                status TEXT NOT NULL CHECK (status IN ('running', 'success', 'failed')),
                detail JSONB NOT NULL DEFAULT '{{}}'::jsonb
            )
            """
        )
    )
    session.commit()


def run_sample_job(
    session: Any,
    *,
    job: str = DEFAULT_JOB,
    as_of: date | None = None,
    schema: str = DEFAULT_SCHEMA,
    fail: bool = False,
    sql_error: bool = False,
) -> dict[str, Any]:
    """Ghi một lượt chạy mẫu vào job_runs và trả bản ghi tóm tắt.

    ``fail=True`` mô phỏng tác vụ lỗi để kiểm exit code và trạng thái ``failed``.
    """
    name = _schema(schema)
    ensure_job_runs(session, name)
    run_id = uuid.uuid4()
    started = get_now()
    effective_as_of = as_of or started.date()
    session.execute(
        text(
            f"""
            INSERT INTO "{name}".job_runs
                (id, job, as_of, started_at, status, detail)
            VALUES (:id, :job, :as_of, :started, 'running', '{{}}'::jsonb)
            """
        ),
        {"id": run_id, "job": job, "as_of": effective_as_of, "started": started},
    )
    session.commit()

    status = "success"
    detail: dict[str, Any] = {
        "message": "sample task completed",
        "as_of": effective_as_of.isoformat(),
        "schema": name,
    }
    try:
        if fail:
            raise RuntimeError("sample task failure")
        if sql_error:
            # Cố ý gây lỗi SQL để kiểm transaction rollback và ghi failed.
            session.execute(text("SELECT * FROM t23_missing_table_for_failure"))
        # Tác vụ mẫu: kiểm tra kết nối DB, không ghi dữ liệu sản phẩm.
        session.execute(text("SELECT 1")).scalar_one()
    except Exception as exc:  # noqa: BLE001 - ghi đúng trạng thái lỗi vào job_runs
        # SQL lỗi làm transaction aborted; rollback trước khi UPDATE job_runs.
        session.rollback()
        status = "failed"
        detail = {
            "message": "sample task failed",
            "error": type(exc).__name__,
            "as_of": effective_as_of.isoformat(),
            "schema": name,
        }
    finished = get_now()
    session.execute(
        text(
            f"""
            UPDATE "{name}".job_runs
            SET finished_at = :finished, status = :status, detail = CAST(:detail AS JSONB)
            WHERE id = :id
            """
        ),
        {
            "id": run_id,
            "finished": finished,
            "status": status,
            "detail": json.dumps(detail, ensure_ascii=False),
        },
    )
    session.commit()
    return {
        "run_id": str(run_id),
        "job": job,
        "as_of": effective_as_of.isoformat(),
        "status": status,
        "schema": name,
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "detail": detail,
    }


def run_product_job(
    session: Session,
    *,
    job: str,
    as_of: date | None = None,
    feed_path: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Chạy tác vụ sản phẩm. Mọi tác vụ đều idempotent: chạy lại cùng `as_of` không ghi trùng lệnh khớp, sổ hay thư.

    Nhật ký job_runs: dịch vụ ghi dòng `success` kèm chi tiết khi kết thúc (V2B3); lượt lỗi không tới được bước đó
    nên worker ghi dòng `failed` (chỉ mã lỗi, không thông điệp) rồi ném lại lỗi cho CLI đổi thành mã thoát.
    """
    if job not in PRODUCT_JOBS:
        raise ValueError(f"Tác vụ không hỗ trợ: {job}")
    clock = now or get_now()
    day = as_of or paper_trading.local_today(session, clock)
    try:
        if job == "match-paper-orders":
            detail = paper_trading.match_pending_orders(session, as_of=day, now=clock)
        else:
            feed = alert_evaluation.load_simulated_feed(feed_path) if feed_path is not None else None
            settings = get_settings()
            detail = alert_evaluation.evaluate_alerts(
                session,
                as_of=day,
                now=clock,
                feed=feed,
                smtp_url=settings.smtp_url,
                smtp_from=settings.smtp_from,
                smtp_username=settings.smtp_user or None,
                smtp_password=settings.smtp_password.get_secret_value() or None,
                smtp_starttls=settings.smtp_starttls,
            )
    except Exception as exc:
        session.rollback()
        session.add(
            JobRun(job=job, as_of=day, started_at=clock, finished_at=clock, status="failed",
                   detail={"error": type(exc).__name__})
        )
        session.commit()
        raise
    run_id = session.scalar(select(JobRun.id).where(JobRun.job == job).order_by(JobRun.id.desc()).limit(1))
    return {"job": job, "as_of": day.isoformat(), "status": "success", "run_id": run_id, "detail": detail}


def run_b4_job(
    session: Session,
    *,
    job: str,
    as_of: date | None = None,
    now: datetime | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Tác vụ V2B4. `build-reports`: tạo tệp cho báo cáo đang queued; `summarize-news`: tóm tắt tin theo lô.

    Ghi một dòng job_runs khi xong: `success`, hoặc `failed` (chỉ mã lỗi) rồi ném lại lỗi cho CLI. Có báo cáo
    failed thì build-reports ghi `failed` để CLI thoát 1, còn tin bị từ chối là kết quả bình thường.
    `build-reports` không có báo cáo queued thì trả `success` với `run_id` None và không ghi dòng nào (worker chạy
    mỗi 10 giây; xem deploy/compose.yaml).
    """
    from app.services import assistant as assistant_service
    from app.services import news_batch
    from app.services import reports as report_service

    if job not in B4_JOBS:
        raise ValueError(f"Tác vụ không hỗ trợ: {job}")
    cfg = settings or get_settings()
    clock = now or get_now()
    day = as_of or paper_trading.local_today(session, clock)
    try:
        if job == "build-reports":
            detail: dict[str, Any] = report_service.process_queued(
                session.get_bind(),
                report_dir=cfg.report_dir,
                now=clock,
                iprm_version=API_VERSION,
                provider=assistant_service.get_provider(cfg),
                daily_limit=cfg.ai_daily_limit,
            )
            status = "failed" if detail["failed"] else "success"
        else:
            detail = news_batch.summarize_news(
                session,
                as_of=day,
                client=news_batch.get_batch_client(cfg),
                now=clock,
            )
            status = "success"
    except Exception as exc:
        session.rollback()
        session.add(
            JobRun(job=job, as_of=day, started_at=clock, finished_at=clock, status="failed",
                   detail={"error": type(exc).__name__})
        )
        session.commit()
        raise
    if job == "build-reports" and detail["processed"] == 0:
        # Hàng đợi rỗng là lượt không có việc: không ghi job_runs, để worker chạy mỗi vài giây không làm phình bảng.
        return {"job": job, "as_of": day.isoformat(), "status": status, "run_id": None, "detail": detail}
    session.add(JobRun(job=job, as_of=day, started_at=clock, finished_at=get_now(), status=status, detail=detail))
    session.commit()
    run_id = session.scalar(select(JobRun.id).where(JobRun.job == job).order_by(JobRun.id.desc()).limit(1))
    return {"job": job, "as_of": day.isoformat(), "status": status, "run_id": run_id, "detail": detail}


def run_once(
    *,
    job: str = DEFAULT_JOB,
    as_of: date | None = None,
    schema: str = DEFAULT_SCHEMA,
    fail: bool = False,
    sql_error: bool = False,
    database_url: str | None = None,
    feed_path: Path | None = None,
) -> dict[str, Any]:
    url = database_url or get_settings().require_database_url()
    factory = session_factory_for(url)
    with factory() as session:
        if job in B4_JOBS:
            return run_b4_job(session, job=job, as_of=as_of)
        if job in PRODUCT_JOBS:
            return run_product_job(session, job=job, as_of=as_of, feed_path=feed_path)
        return run_sample_job(session, job=job, as_of=as_of, schema=schema, fail=fail, sql_error=sql_error)


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        lambda: run_once(job="sample"),
        "interval",
        minutes=5,
        id="sample",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.worker", description="Worker APScheduler v2 (khung T23).")
    parser.add_argument("--once", action="store_true", help="Chạy một lượt rồi thoát.")
    parser.add_argument("--job", default=DEFAULT_JOB, help="Tên tác vụ mẫu.")
    parser.add_argument("--as-of", type=date.fromisoformat, default=None, help="Ngày chốt YYYY-MM-DD.")
    parser.add_argument("--schema", default=DEFAULT_SCHEMA, help="Schema QA cho job_runs (mặc định qa).")
    parser.add_argument("--fail", action="store_true", help="Mô phỏng tác vụ lỗi.")
    parser.add_argument("--sql-error", action="store_true", help="Mô phỏng lỗi SQL để kiểm rollback.")
    parser.add_argument("--observations", type=Path, default=None, help="Tệp JSON quan sát mô phỏng cho evaluate-alerts.")
    args = parser.parse_args(argv)

    try:
        if args.once:
            result = run_once(
                job=args.job,
                as_of=args.as_of,
                schema=args.schema,
                fail=args.fail,
                sql_error=args.sql_error,
                feed_path=args.observations,
            )
            print(json.dumps(result, ensure_ascii=False, default=str))
            return 0 if result["status"] == "success" else 1
        build_scheduler().start()
        return 0
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - CLI báo lỗi ngắn, không in tham số DB
        print(f"Worker lỗi: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
