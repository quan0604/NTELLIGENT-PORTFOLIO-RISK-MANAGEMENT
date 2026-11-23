"""TV1 · T23-02 tái kiểm: tham số ví dụ Allocation (Exchange/Currency).

Chạy:
    python docs/tv1/v2/kiem-tra/check_t23_allocation.py --openapi <openapi.yaml> --examples <v2.json>

Kiểm:
- Mọi ví dụ `getAllocation` có `response.dimension` ∈ {exchange, currency} phải có `tham_so.dimension`
  đúng bằng giá trị đó (thiếu hoặc lệch → FAIL).
- `tham_so.dimension` phải nằm trong enum query của OpenAPI (ngoài enum → FAIL).
- Ví dụ không có `tham_so` hoặc `tham_so={}` bị coi là thiếu.

Không cần dịch vụ mạng; cần PyYAML. Mã thoát 0 = PASS, 1 = FAIL.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ALLOCATION_DIMENSIONS = {"exchange", "currency"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--openapi", required=True)
    parser.add_argument("--examples", required=True)
    args = parser.parse_args()

    openapi = yaml.safe_load(Path(args.openapi).read_text(encoding="utf-8"))
    examples = json.loads(Path(args.examples).read_text(encoding="utf-8"))["examples"]

    # enum của query dimension từ OpenAPI
    path_item = openapi["paths"]["/api/v1/portfolios/{portfolio_id}/allocation"]["get"]
    query_enum: list[str] = []
    for parameter in path_item.get("parameters", []):
        if parameter.get("name") == "dimension":
            query_enum = list(parameter["schema"].get("enum", []))
    print(f"INFO  query dimension enum = {query_enum}")

    failures: list[str] = []
    checked = 0
    for example in examples:
        if example.get("operationId") != "getAllocation":
            continue
        label = example.get("name", "<không tên>")
        response = example.get("response") or {}
        response_dimension = response.get("dimension")
        tham_so = example.get("tham_so")
        query_dimension = tham_so.get("dimension") if isinstance(tham_so, dict) else None
        checked += 1
        if query_dimension is None:
            failures.append(f"{label}: thiếu tham_so.dimension")
            continue
        if query_dimension not in query_enum:
            failures.append(f"{label}: tham_so.dimension={query_dimension} ngoài enum {query_enum}")
            continue
        if response_dimension in ALLOCATION_DIMENSIONS or query_dimension in ALLOCATION_DIMENSIONS:
            if query_dimension != response_dimension:
                failures.append(
                    f"{label}: tham_so.dimension={query_dimension} lệch response.dimension={response_dimension}"
                )
                continue
        print(f"PASS  {label}: dimension={query_dimension}")

    print()
    print(f"Đã kiểm {checked} ví dụ getAllocation (exchange/currency)")
    if failures:
        for item in failures:
            print(f"FAIL  {item}")
        print("KẾT LUẬN: FAIL")
        return 1
    print("KẾT LUẬN: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
