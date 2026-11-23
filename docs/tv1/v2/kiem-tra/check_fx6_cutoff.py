"""T22-IMP-13: kiểm ba ca cutoff FX-6 (T24 86d91de và ví dụ T23-IMP-7).

Chạy:
    python docs/tv1/v2/kiem-tra/check_fx6_cutoff.py \
        --t24-fixture <fx6_paper.json> --t23-examples <v2.json>

Kỳ vọng ngày 2026-11-03 (XSTC, Asia/Ho_Chi_Minh, cutoff 14:45):
14:44 → phiên 03/11 giá 10100 (current_session);
14:45 và 14:46 → phiên 04/11 giá 10200 (next_session).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

EXPECTED = {
    "14:44": ("2026-11-03", "10100", "current_session"),
    "14:45": ("2026-11-04", "10200", "next_session"),
    "14:46": ("2026-11-04", "10200", "next_session"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--t24-fixture", required=True)
    parser.add_argument("--t23-examples", required=True)
    args = parser.parse_args()

    failures: list[str] = []
    checks = 0

    def check(ok: bool, message: str) -> None:
        nonlocal checks
        checks += 1
        if ok:
            print(f"PASS  {message}")
        else:
            failures.append(message)
            print(f"FAIL  {message}")

    fixture = json.loads(Path(args.t24_fixture).read_text(encoding="utf-8"))
    for case in fixture.get("boundary_cases", []):
        time = case.get("time")
        expected = EXPECTED.get(time)
        check(expected is not None, f"T24 có ca {time}")
        if not expected:
            continue
        session, price, rule = expected
        got = case.get("expected", {})
        check(got.get("fill_session") == session, f"T24 {time} · fill_session={session}")
        check(str(got.get("fill_price")) == price, f"T24 {time} · fill_price={price}")
        check(got.get("rule") == rule, f"T24 {time} · rule={rule}")

    examples = json.loads(Path(args.t23_examples).read_text(encoding="utf-8"))["examples"]
    paper = {}
    for example in examples:
        name = example.get("name", "")
        if example.get("operationId") == "createPaperOrder" and "FX-6" in name:
            for time in EXPECTED:
                if time in name:
                    paper[time] = example.get("response", {})
    for time, (session, price, rule) in EXPECTED.items():
        response = paper.get(time)
        check(response is not None, f"T23 có ví dụ cutoff {time}")
        if not response:
            continue
        check(response.get("fill_session") == session, f"T23 {time} · fill_session={session}")
        check(str(response.get("fill_price")) == price, f"T23 {time} · fill_price={price}")
        check(response.get("cutoff_rule") == rule, f"T23 {time} · cutoff_rule={rule}")
        check(response.get("timezone") == "Asia/Ho_Chi_Minh", f"T23 {time} · timezone")
        check(response.get("close_time") == "14:45", f"T23 {time} · close_time=14:45")
        order_time = str(response.get("order_time", ""))
        check(order_time.endswith("+07:00") and f"T{time}:00" in order_time, f"T23 {time} · order_time có offset +07:00")

    print()
    print(f"Đã kiểm {checks} mục · {len(failures)} lỗi")
    print("KẾT LUẬN: PASS" if not failures else "KẾT LUẬN: FAIL")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
