"""Kiểm bản ghi đối chiếu T39 và tạo manifest bằng chứng của đúng bản dựng."""

from __future__ import annotations

import argparse
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

CASES = {f"FX-{index}" for index in range(1, 8)}
LAYERS = ("engine", "api", "ui")


def sha256(file: Path) -> str:
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, body: Any) -> None:
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def same_value(expected: Any, actual: Any, *, numeric: bool) -> bool:
    if not numeric or expected is None or actual is None:
        return type(actual) is type(expected) and actual == expected
    try:
        # Các adapter xuất số đúng định dạng hợp đồng rồi chuẩn hóa dấu hiển thị của UI.
        left, right = Decimal(str(expected)), Decimal(str(actual))
    except InvalidOperation:
        return False
    return left.is_finite() and right.is_finite() and left == right


def reconcile(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    result = []
    for row in records:
        key = (row["case"], row["check"])
        if key in seen or row["case"] not in CASES:
            raise ValueError(f"Mã kiểm trùng hoặc không thuộc FX-1…7: {key}")
        seen.add(key)
        expected = row["expected"]
        checks = {
            layer: layer in row and same_value(expected, row[layer], numeric=row.get("numeric") is True)
            for layer in LAYERS
        }
        result.append({**row, "checks": checks, "passed": all(checks.values())})
    if missing := CASES - {case for case, _ in seen}:
        raise ValueError("Thiếu fixture: " + ", ".join(sorted(missing)))
    return sorted(result, key=lambda row: (row["case"], row["check"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=Path, required=True, help="JSON với expected, engine, api và ui trên mỗi dòng.")
    parser.add_argument("--package", type=Path, required=True, help="Tệp gói v2.0 ứng viên đã bàn giao.")
    parser.add_argument("--sha", required=True, help="SHA Git 40 ký tự dùng để dựng đúng tệp gói.")
    parser.add_argument("--out", type=Path, required=True, help="Thư mục đích bằng chứng.")
    args = parser.parse_args()
    if len(args.sha) != 40 or any(character not in "0123456789abcdef" for character in args.sha):
        parser.error("--sha phải là SHA đầy đủ ở dạng hex chữ thường")

    raw = json.loads(args.rows.read_text(encoding="utf-8"))
    if raw.get("package_git_sha") != args.sha:
        parser.error("SHA ở dữ liệu đối chiếu khác SHA bản dựng")
    package_digest = sha256(args.package)
    if raw.get("package_sha256") != package_digest:
        parser.error("SHA-256 gói khác SHA-256 đã ghi trong bằng chứng đối chiếu")
    result = reconcile(raw["rows"])
    args.out.mkdir(parents=True, exist_ok=True)
    output = args.out / "doi-chieu-t39.json"
    write_json(output, result)
    failures = [row for row in result if not row["passed"]]
    write_json(args.out / "manifest-t39.json", {
        "package_git_sha": args.sha, "package_sha256": package_digest,
        "input_sha256": sha256(args.rows), "result_sha256": sha256(output),
        "checks": len(result), "failed": len(failures),
    })
    print(f"{len(result) - len(failures)}/{len(result)} PASS engine/API/UI")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
