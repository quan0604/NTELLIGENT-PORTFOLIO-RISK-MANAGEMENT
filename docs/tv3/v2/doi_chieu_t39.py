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
# Chế độ backend (--backend): cột ui do TV1 đo sau nên được phép trống; mỗi hàng ghi ui "cho TV1".
# Ô không đo được ghi "chua_do" kèm lý do. Ở chế độ backend ô đó không tính đạt cũng không tính trượt.
UI_CHO_TV1 = "cho TV1"
CHUA_DO = "chua_do"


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


def reconcile(records: list[dict[str, Any]], *, backend: bool = False) -> list[dict[str, Any]]:
    seen = set()
    result = []
    for row in records:
        key = (row["case"], row["check"])
        if key in seen or row["case"] not in CASES:
            raise ValueError(f"Mã kiểm trùng hoặc không thuộc FX-1…7: {key}")
        seen.add(key)
        expected = row["expected"]
        numeric = row.get("numeric") is True
        checks: dict[str, bool | None] = {}
        for layer in LAYERS:
            if backend and layer == "ui":
                checks[layer] = None  # TV1 đo UI sau; backend không kiểm cột này
            elif backend and row.get(layer) == CHUA_DO:
                checks[layer] = None  # không đo được: ghi rõ, không coi là đạt hay trượt
            else:
                checks[layer] = layer in row and same_value(expected, row[layer], numeric=numeric)
        if any(value is False for value in checks.values()):
            status = "fail"
        elif any(checks[layer] is None for layer in LAYERS if not (backend and layer == "ui")):
            status = CHUA_DO
        else:
            status = "pass"
        result.append({**row, "checks": checks, "status": status, "passed": status == "pass"})
    if missing := CASES - {case for case, _ in seen}:
        raise ValueError("Thiếu fixture: " + ", ".join(sorted(missing)))
    return sorted(result, key=lambda row: (row["case"], row["check"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=Path, required=True, help="JSON với expected, engine, api và ui trên mỗi dòng.")
    parser.add_argument("--package", type=Path, required=True, help="Tệp gói v2.0 ứng viên đã bàn giao.")
    parser.add_argument("--sha", required=True, help="SHA Git 40 ký tự dùng để dựng đúng tệp gói.")
    parser.add_argument("--out", type=Path, required=True, help="Thư mục đích bằng chứng.")
    parser.add_argument(
        "--backend",
        action="store_true",
        help="Chế độ backend: cột ui được phép trống (TV1 đo sau); ô chua_do không tính là trượt. "
        "Không có cờ thì giữ nguyên hành vi cũ: thiếu ui là trượt.",
    )
    args = parser.parse_args()
    if len(args.sha) != 40 or any(character not in "0123456789abcdef" for character in args.sha):
        parser.error("--sha phải là SHA đầy đủ ở dạng hex chữ thường")

    raw = json.loads(args.rows.read_text(encoding="utf-8"))
    if raw.get("package_git_sha") != args.sha:
        parser.error("SHA ở dữ liệu đối chiếu khác SHA bản dựng")
    package_digest = sha256(args.package)
    if raw.get("package_sha256") != package_digest:
        parser.error("SHA-256 gói khác SHA-256 đã ghi trong bằng chứng đối chiếu")
    result = reconcile(raw["rows"], backend=args.backend)
    args.out.mkdir(parents=True, exist_ok=True)
    output = args.out / "doi-chieu-t39.json"
    write_json(output, result)
    failures = [row for row in result if row["status"] == "fail"]
    passed = [row for row in result if row["status"] == "pass"]
    pending = [row for row in result if row["status"] == CHUA_DO]
    write_json(args.out / "manifest-t39.json", {
        "mode": "backend" if args.backend else "mac-dinh",
        "package_git_sha": args.sha, "package_sha256": package_digest,
        "input_sha256": sha256(args.rows), "result_sha256": sha256(output),
        "checks": len(result), "pass": len(passed), "chua_do": len(pending), "failed": len(failures),
    })
    if args.backend:
        print(f"{len(passed)}/{len(result)} PASS engine/API; {len(pending)} chua_do; {len(failures)} FAIL; ui: {UI_CHO_TV1}")
    else:
        print(f"{len(passed)}/{len(result)} PASS engine/API/UI")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
