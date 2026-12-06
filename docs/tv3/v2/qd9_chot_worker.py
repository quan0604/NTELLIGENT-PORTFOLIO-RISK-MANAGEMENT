"""Worker thường trực cho đo QĐ-9 v2 (chốt): một tiến trình sống, lặp, xử lý báo cáo queued.

Vì sao có tệp này: `python -m app.worker` không `--once` chỉ chạy lịch APScheduler với một tác vụ `sample`
mỗi 5 phút (`build_scheduler` trong `backend/app/worker.py`); nó KHÔNG xử lý `build-reports`. Nên tệp này
giữ một tiến trình sống và gọi đúng hàm tác vụ `run_b4_job(job="build-reports")` của app.worker mỗi khi có
báo cáo queued. Không sửa mã ứng dụng; mọi đường đi (process_queued, run_job, ghi job_runs) là của app.

Vòng lặp: kiểm số báo cáo queued mỗi `--poll` giây (truy vấn đếm nhẹ); có queued thì gọi `run_b4_job`, ghi một
dòng JSONL (thời điểm bắt đầu/kết thúc, trạng thái). Dừng khi có tệp dừng (`--stop-file`) hoặc hết `--max-seconds`.

Chạy từ backend, sau khi đặt biến môi trường (DATABASE_URL, SECRET_KEY, IPRM_REPORT_DIR…):
    uv run --no-sync python ../docs/tv3/v2/qd9_chot_worker.py --log <tệp.jsonl> --stop-file <tệp> --max-seconds 1800
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import ReportJob
from app.db.session import session_factory_for
from app.worker import run_b4_job


def _log(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--poll", type=float, default=0.1)
    parser.add_argument("--max-seconds", type=float, default=1800)
    args = parser.parse_args()

    cfg = get_settings()
    factory = session_factory_for(cfg.require_database_url())
    started = time.monotonic()
    _log(args.log, {"event": "ready", "pid": __import__("os").getpid(), "at": datetime.now(UTC).isoformat()})
    while True:
        if args.stop_file.exists() or time.monotonic() - started > args.max_seconds:
            _log(args.log, {"event": "stop", "at": datetime.now(UTC).isoformat()})
            break
        try:
            with factory() as db:
                queued = db.scalar(select(func.count()).select_from(ReportJob).where(ReportJob.status == "queued")) or 0
                if queued:
                    t0 = datetime.now(UTC)
                    perf0 = time.perf_counter()
                    result = run_b4_job(db, job="build-reports", settings=cfg)
                    _log(args.log, {
                        "event": "batch",
                        "queued_seen": int(queued),
                        "started_at": t0.isoformat(),
                        "elapsed_s": round(time.perf_counter() - perf0, 6),
                        "status": result["status"],
                        "processed": result["detail"].get("processed"),
                        "done": result["detail"].get("done"),
                        "failed": result["detail"].get("failed"),
                    })
        except Exception as exc:  # noqa: BLE001 - tiến trình thường trực không được chết vì một lượt lỗi
            _log(args.log, {"event": "error", "error": type(exc).__name__, "at": datetime.now(UTC).isoformat()})
        time.sleep(args.poll)
    return 0


if __name__ == "__main__":
    sys.exit(main())
