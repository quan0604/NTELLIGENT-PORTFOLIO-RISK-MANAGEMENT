#!/usr/bin/env python3
"""QĐ-9 v2 · đo HTTP (client gọi API thật qua uvicorn cục bộ) và sinh báo cáo PDF/XLSX toàn lịch sử.

Ranh giới đo (giống thiết kế của v1 ở docs/tv3/t21-thuat-toan.md mục 10.2 và 12: đo thời gian đồng hồ của client
gọi API, không tính thời gian dựng dữ liệu, không tính thời gian khởi động tiến trình):
- "Một lượt trọn" = tuần tự 7 yêu cầu GET: valuation, performance (period=ALL), risk (period=ALL),
  allocation (dimension=symbol, exchange, currency), benchmark (period=ALL). Thời gian lượt = từ trước yêu cầu đầu
  đến khi đọc xong thân yêu cầu cuối.
- Lượt làm nóng: 1 lượt, không tính. Sau đó 5 lượt đo; báo từng lượt và TRUNG VỊ, từng endpoint và tổng.
- Báo cáo: POST /reports (202, xếp hàng) → worker `python -m app.worker --once --job build-reports` (tiến trình
  con, đo wall) → GET job đến `done` → GET file (đo thời gian tải, kích thước). Lượt làm nóng + 5 lượt cho PDF và
  XLSX. Thời gian "từ yêu cầu đến tệp" = POST + worker wall + GET trạng thái; đồng thời ghi
  finished_at − created_at theo đồng hồ server.

Ghi chú: script không in email, mật khẩu, cookie hay CSRF. Các giá trị bí mật chỉ đọc từ biến môi trường:
QD9_HTTP_EMAIL (mặc định là địa chỉ mẫu của người dùng thử trong seed) và QD9_HTTP_PASSWORD.

Chạy (sau khi seed và uvicorn đã chạy):
    $env:QD9_HTTP_PASSWORD = "..."   # đặt trong phiên shell, không ghi vào tệp
    python ../docs/tv3/v2/qd9_http_bench.py --base http://127.0.0.1:18811 --portfolio-id <uuid> \
        --period-start 2021-01-04 --period-end <phiên cuối> --out <tệp.json>
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx

DEFAULT_EMAIL = "qd9-http-user@example.com"
RUNS = 5
GET_ENDPOINTS = [
    ("valuation", "valuation", {}),
    ("performance_ALL", "performance", {"period": "ALL"}),
    ("risk_ALL", "risk", {"period": "ALL"}),
    ("allocation_symbol", "allocation", {"dimension": "symbol"}),
    ("allocation_exchange", "allocation", {"dimension": "exchange"}),
    ("allocation_currency", "allocation", {"dimension": "currency"}),
    ("benchmark_ALL", "benchmark", {"period": "ALL"}),
]
BUSY_CPU_PCT = 50.0
BUSY_FREE_GB = 1.0
SNAPSHOT_PS = (
    "$os=Get-CimInstance Win32_OperatingSystem; "
    "$cpu=(Get-Counter '\\Processor(_Total)\\% Processor Time' -SampleInterval 1 -MaxSamples 3).CounterSamples "
    "| Measure-Object -Property CookedValue -Average; "
    "$top=Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 6 "
    "@{n='name';e={$_.ProcessName}},@{n='mb';e={[math]::Round($_.WorkingSet64/1MB)}}; "
    "[pscustomobject]@{free_gb=[math]::Round($os.FreePhysicalMemory/1MB,2); "
    "cpu_pct=[math]::Round($cpu.Average,1); top=$top} | ConvertTo-Json -Compress -Depth 4"
)


def snapshot(label: str) -> dict:
    """Trạng thái máy: RAM trống, CPU trung bình 3 giây, 6 tiến trình chiếm RAM nhiều nhất."""
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", SNAPSHOT_PS], capture_output=True, text=True, check=True
    )
    data = json.loads(out.stdout)
    busy = data["cpu_pct"] > BUSY_CPU_PCT or data["free_gb"] < BUSY_FREE_GB
    return {"label": label, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **data, "busy": busy}


def login(client: httpx.Client, email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    r.raise_for_status()
    return r.json()["csrf_token"]


def one_pass(client: httpx.Client, pid: str, as_of: str) -> tuple[float, dict[str, dict]]:
    """Một lượt trọn: các GET tuần tự. Trả về tổng thời gian lượt và chi tiết từng endpoint."""
    detail: dict[str, dict] = {}
    started = time.perf_counter()
    for name, path, params in GET_ENDPOINTS:
        t0 = time.perf_counter()
        r = client.get(f"/api/v1/portfolios/{pid}/{path}", params={**params, "as_of": as_of})
        seconds = time.perf_counter() - t0
        detail[name] = {"seconds": round(seconds, 6), "status": r.status_code, "bytes": len(r.content)}
    return round(time.perf_counter() - started, 6), detail


def median_of(values: list[float]) -> float:
    return round(statistics.median(values), 6)


def measure_endpoints(client: httpx.Client, pid: str, runs: int, as_of: str) -> dict:
    one_pass(client, pid, as_of)  # làm nóng, không tính
    totals: list[float] = []
    per_run: list[dict] = []
    for _ in range(runs):
        total, detail = one_pass(client, pid, as_of)
        totals.append(total)
        per_run.append({"total_s": total, "endpoints": detail})
    names = [name for name, _, _ in GET_ENDPOINTS]
    endpoints = {}
    for name in names:
        series = [run["endpoints"][name]["seconds"] for run in per_run]
        statuses = {run["endpoints"][name]["status"] for run in per_run}
        endpoints[name] = {
            "median_s": median_of(series),
            "runs_s": series,
            "statuses": sorted(statuses),
            "bytes": per_run[-1]["endpoints"][name]["bytes"],
        }
    return {
        "warmup": "1 lượt, không tính",
        "runs": per_run,
        "endpoints": endpoints,
        "total_median_s": median_of(totals),
        "total_runs_s": totals,
        "endpoint_sum_of_medians_s": round(sum(e["median_s"] for e in endpoints.values()), 6),
    }


def measure_reports(client: httpx.Client, pid: str, csrf: str, args, backend: Path, runs: int) -> dict:
    results: dict[str, list[dict]] = {}
    python = backend / ".venv" / "Scripts" / "python.exe"
    for fmt in ("pdf", "xlsx"):
        results[fmt] = []
        for index in range(runs + 1):  # lượt 0 là làm nóng
            body = {
                "period_kind": "custom",
                "period_start": args.period_start,
                "period_end": args.period_end,
                "format": fmt,
                "include_ai_summary": False,
            }
            t0 = time.perf_counter()
            r = client.post(f"/api/v1/portfolios/{pid}/reports", json=body, headers={"X-CSRF-Token": csrf})
            post_s = time.perf_counter() - t0
            if r.status_code != 202:
                results[fmt].append({"index": index, "post_status": r.status_code, "error": r.text[:200]})
                continue
            job = r.json()
            t1 = time.perf_counter()
            worker = subprocess.run(
                [str(python), "-m", "app.worker", "--once", "--job", "build-reports"],
                cwd=str(backend),
                capture_output=True,
                text=True,
            )
            worker_s = time.perf_counter() - t1
            t2 = time.perf_counter()
            status = client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}").json()
            status_s = time.perf_counter() - t2
            t3 = time.perf_counter()
            f = client.get(f"/api/v1/portfolios/{pid}/reports/{job['id']}/file")
            download_s = time.perf_counter() - t3
            row = {
                "index": index,
                "warmup": index == 0,
                "post_s": round(post_s, 6),
                "worker_wall_s": round(worker_s, 6),
                "worker_exit": worker.returncode,
                "status_get_s": round(status_s, 6),
                "download_s": round(download_s, 6),
                "time_to_file_s": round(post_s + worker_s + status_s, 6),
                "job_status": status.get("status"),
                "file_status": f.status_code,
                "file_bytes": len(f.content),
                "file_size_api": status.get("file_size"),
                "server_created_to_finished_s": None,
            }
            if status.get("finished_at") and status.get("created_at"):
                from datetime import datetime

                done = datetime.fromisoformat(status["finished_at"].replace("Z", "+00:00"))
                made = datetime.fromisoformat(status["created_at"].replace("Z", "+00:00"))
                row["server_created_to_finished_s"] = round((done - made).total_seconds(), 6)
            results[fmt].append(row)
    summary = {}
    for fmt, rows in results.items():
        measured = [row for row in rows if not row.get("warmup") and "time_to_file_s" in row]
        if not measured:
            summary[fmt] = {"runs": rows, "error": "không có lượt đo hợp lệ"}
            continue
        summary[fmt] = {
            "runs": rows,
            "median_time_to_file_s": median_of([row["time_to_file_s"] for row in measured]),
            "median_post_s": median_of([row["post_s"] for row in measured]),
            "median_worker_wall_s": median_of([row["worker_wall_s"] for row in measured]),
            "median_download_s": median_of([row["download_s"] for row in measured]),
            "median_server_created_to_finished_s": median_of(
                [row["server_created_to_finished_s"] for row in measured if row["server_created_to_finished_s"] is not None]
            )
            if any(row["server_created_to_finished_s"] is not None for row in measured)
            else None,
            "file_bytes": measured[-1]["file_bytes"],
            "all_ok": all(row["job_status"] == "done" and row["file_status"] == 200 for row in measured),
        }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="http://127.0.0.1:18811")
    parser.add_argument("--portfolio-id", required=True)
    parser.add_argument("--period-start", required=True)
    parser.add_argument("--period-end", required=True)
    parser.add_argument("--as-of", dest="as_of", default="2025-10-31", help="Ngày chốt tường minh cho mọi endpoint đọc (phiên cuối dữ liệu mô phỏng).")
    parser.add_argument("--runs", type=int, default=RUNS)
    parser.add_argument("--skip-reports", action="store_true")
    parser.add_argument("--skip-endpoints", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.runs < 5:
        parser.error("--runs phải ít nhất 5")

    email = os.environ.get("QD9_HTTP_EMAIL", DEFAULT_EMAIL)
    password = os.environ.get("QD9_HTTP_PASSWORD", "")
    if not password:
        raise SystemExit("Thiếu QD9_HTTP_PASSWORD trong môi trường.")
    backend = Path(__file__).resolve().parents[3] / "backend"

    state_before = snapshot("trước chuỗi đo")
    with httpx.Client(base_url=args.base, timeout=120.0) as client:
        csrf = login(client, email, password)
        endpoints = {} if args.skip_endpoints else measure_endpoints(client, args.portfolio_id, args.runs, args.as_of)
        state_mid = snapshot("sau đo endpoint, trước báo cáo")
        try:
            reports = {} if args.skip_reports else measure_reports(client, args.portfolio_id, csrf, args, backend, args.runs)
        except Exception as exc:  # ghi lỗi để không mất số đo endpoint
            reports = {"error": f"{type(exc).__name__}: {str(exc)[:300]}"}
    state_after = snapshot("sau chuỗi đo")

    busy = any(state["busy"] for state in (state_before, state_mid, state_after))
    result = {
        "scope": "qd9_v2_http",
        "base": args.base,
        "portfolio_id": args.portfolio_id,
        "period": {"kind": "custom", "start": args.period_start, "end": args.period_end},
        "as_of": args.as_of,
        "runs": args.runs,
        "busy_condition": busy,
        "busy_rule": f"CPU trung bình > {BUSY_CPU_PCT} % hoặc RAM trống < {BUSY_FREE_GB} GB",
        "state": [state_before, state_mid, state_after],
        "endpoints": endpoints,
        "reports": reports,
        "python": sys.version.split()[0],
        "threshold_s": 20.0,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    total = endpoints.get("total_median_s")
    print(json.dumps({"total_median_s": total, "busy_condition": busy, "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
