#!/usr/bin/env python3
"""QĐ-9 v2 (chốt) · thời gian báo cáo toàn lịch sử với worker THƯỜNG TRỰC (tiến trình sống, không `--once`).

Khác với `qd9_http_bench.py` (mỗi lượt spawn `python -m app.worker --once`):
- Worker chạy một lần trước khi đo, `qd9_chot_worker.py` (xem đầu tệp đó), và giữ sống suốt chuỗi đo.
- Đo từ POST `/portfolios/{id}/reports` đến khi GET trạng thái trả `done`, poll mỗi `--poll` giây (mặc định 0,25 s).
  Thời gian poll cộng tối đa một chu kỳ; số đo làm tròn lên theo chu kỳ này.
- Tải tệp (GET file) đo riêng, nằm ngoài cửa sổ thời gian; băm SHA-256 của tệp tải về.
- Mỗi định dạng (pdf, xlsx): 1 lượt làm nóng không tính + 5 lượt đo. Tổng 12 báo cáo, dưới giới hạn 20/10 phút.
  Nếu gặp 429 thì chờ `retry_after_seconds` và gửi lại; thời gian chờ không tính vào lượt, lượt bị 429 không tính.
- Trạng thái máy (RAM trống, CPU, tiến trình lớn) trước và sau mỗi chuỗi định dạng; cờ `busy` theo ngưỡng
  CPU > 50 % hoặc RAM trống < 1 GB (cùng quy tắc với `qd9_http_bench.py`).
- Chạy tuần tự, không song song.

Biến môi trường (không ghi vào Git): QD9_HTTP_EMAIL, QD9_HTTP_PASSWORD.

    python ../docs/tv3/v2/qd9_chot_report_bench.py --base http://127.0.0.1:18811 --portfolio-id <uuid> \
        --period-start 2021-01-04 --period-end 2025-10-31 --out ../docs/tv3/v2/nghiem-thu/qd9-chot-report-raw.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from qd9_http_bench import BUSY_CPU_PCT, BUSY_FREE_GB, login, snapshot  # noqa: E402

BACKEND = HERE.parents[2] / "backend"

DEFAULT_EMAIL = "qd9-http-user@example.com"
RUNS = 5
POLL_S = 0.25
TIMEOUT_S = 180.0
RATE_LIMIT_MAX_RETRY = 3


def _median(values: list[float]) -> float:
    return round(statistics.median(values), 6)


def _iso(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


def one_report(client: httpx.Client, pid: str, csrf: str, body: dict, once_cmd: list[str] | None = None) -> dict:
    """Một báo cáo: POST → poll đến done (đo) → GET file (không đo). Trả về một dòng kết quả.

    `once_cmd` (chế độ đối chứng `--worker once`): sau POST, chạy `app.worker --once` và chờ tiến trình thoát, nằm trong cửa sổ đo.
    """
    waited_429 = 0
    for _ in range(RATE_LIMIT_MAX_RETRY + 1):
        t0 = time.perf_counter()
        r = client.post(f"/api/v1/portfolios/{pid}/reports", json=body, headers={"X-CSRF-Token": csrf})
        post_s = time.perf_counter() - t0
        if r.status_code == 429:
            wait = int(r.json().get("error", {}).get("retry_after_seconds", 0) or r.headers.get("Retry-After", 60))
            waited_429 += 1
            time.sleep(wait + 1)
            continue
        break
    if r.status_code != 202:
        return {"post_status": r.status_code, "error": r.text[:200], "valid": False}
    job_id = r.json()["id"]
    worker_s, worker_exit = None, None
    if once_cmd is not None:
        w0 = time.perf_counter()
        proc = subprocess.run(once_cmd, cwd=str(BACKEND), capture_output=True, text=True)
        worker_s, worker_exit = round(time.perf_counter() - w0, 6), proc.returncode
    polls = 0
    status: dict = {}
    while True:
        polls += 1
        status = client.get(f"/api/v1/portfolios/{pid}/reports/{job_id}").json()
        if status.get("status") in ("done", "failed"):
            break
        if time.perf_counter() - t0 > TIMEOUT_S:
            break
        time.sleep(POLL_S)
    t_done = time.perf_counter()
    f = client.get(f"/api/v1/portfolios/{pid}/reports/{job_id}/file")
    file_sha = hashlib.sha256(f.content).hexdigest() if f.status_code == 200 else None
    done_at, made_at = _iso(status.get("finished_at")), _iso(status.get("created_at"))
    return {
        "valid": status.get("status") == "done" and f.status_code == 200,
        "job_status": status.get("status"),
        "post_s": round(post_s, 6),
        "time_to_done_s": round(t_done - t0, 6),
        "polls": polls,
        "server_created_to_finished_s": round((done_at - made_at).total_seconds(), 6) if done_at and made_at else None,
        "file_status": f.status_code,
        "file_bytes": len(f.content),
        "file_sha256": file_sha,
        "file_sha256_api": status.get("file_sha256"),
        "sha256_matches_api": (file_sha == status.get("file_sha256")) if status.get("file_sha256") else None,
        "rate_limit_retries": waited_429,
        "worker_wall_s": worker_s,
        "worker_exit": worker_exit,
    }


def measure_format(client: httpx.Client, pid: str, csrf: str, fmt: str, args, once_cmd=None) -> dict:
    rows: list[dict] = []
    for index in range(RUNS + 1):  # lượt 0 làm nóng, không tính
        body = {
            "period_kind": "custom",
            "period_start": args.period_start,
            "period_end": args.period_end,
            "format": fmt,
            "include_ai_summary": False,
        }
        row = one_report(client, pid, csrf, body, once_cmd)
        row["index"] = index
        row["warmup"] = index == 0
        rows.append(row)
    measured = [r for r in rows if not r["warmup"] and r.get("valid")]
    summary: dict = {"runs": rows, "measured_valid": len(measured), "measured_expected": RUNS}
    if len(measured) == RUNS:
        times = [r["time_to_done_s"] for r in measured]
        summary.update({
            "runs_time_to_done_s": times,
            "median_time_to_done_s": _median(times),
            "median_post_s": _median([r["post_s"] for r in measured]),
            "median_server_created_to_finished_s": _median([r["server_created_to_finished_s"] for r in measured]),
            "file_bytes": measured[-1]["file_bytes"],
            "file_sha256_all_equal": len({r["file_sha256"] for r in measured}) == 1,
            "sha256_matches_api_all": all(r["sha256_matches_api"] for r in measured),
        })
    else:
        summary["error"] = "không đủ lượt đo hợp lệ"
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="http://127.0.0.1:18811")
    parser.add_argument("--portfolio-id", required=True)
    parser.add_argument("--period-start", required=True)
    parser.add_argument("--period-end", required=True)
    parser.add_argument("--poll", type=float, default=POLL_S)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--worker", choices=("resident", "once"), default="resident",
                        help="resident: worker sống sẵn (chính). once: spawn `app.worker --once` trong cửa sổ đo (đối chứng).")
    parser.add_argument("--formats", default="pdf,xlsx")
    args = parser.parse_args()
    once_cmd = None
    if args.worker == "once":
        once_cmd = [str(BACKEND / ".venv" / "Scripts" / "python.exe"), "-m", "app.worker", "--once", "--job", "build-reports"]

    email = os.environ.get("QD9_HTTP_EMAIL", DEFAULT_EMAIL)
    password = os.environ.get("QD9_HTTP_PASSWORD", "")
    if not password:
        raise SystemExit("Thiếu QD9_HTTP_PASSWORD trong môi trường.")

    globals()["POLL_S"] = args.poll
    states = []
    result: dict = {"scope": "qd9_v2_report_" + args.worker + "_worker",
                    "worker": "resident (qd9_chot_worker.py)" if args.worker == "resident" else "app.worker --once (đối chứng)"}
    with httpx.Client(base_url=args.base, timeout=120.0) as client:
        csrf = login(client, email, password)
        for fmt in args.formats.split(","):
            states.append(snapshot(f"trước chuỗi {fmt}"))
            result[fmt] = measure_format(client, args.portfolio_id, csrf, fmt, args, once_cmd)
            states.append(snapshot(f"sau chuỗi {fmt}"))
    busy = any(s["busy"] for s in states)
    result.update({
        "poll_s": args.poll,
        "period": {"kind": "custom", "start": args.period_start, "end": args.period_end},
        "busy_condition": busy,
        "busy_rule": f"CPU trung bình > {BUSY_CPU_PCT} % hoặc RAM trống < {BUSY_FREE_GB} GB",
        "state": states,
        "python": sys.version.split()[0],
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "pdf_median": result.get("pdf", {}).get("median_time_to_done_s"),
        "xlsx_median": result.get("xlsx", {}).get("median_time_to_done_s"),
        "busy_condition": busy,
        "out": str(args.out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
