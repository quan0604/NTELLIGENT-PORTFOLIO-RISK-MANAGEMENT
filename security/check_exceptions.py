"""Kiểm danh mục ngoại lệ bảo mật (SEC-02).

Mỗi ngoại lệ phải có người duyệt, lý do, người phụ trách và ngày hết hạn. Ngoại lệ hết hạn làm CI đỏ;
không có cơ chế gia hạn tự động.

    python security/check_exceptions.py
    python security/check_exceptions.py --print-ignore-args   # cho pip-audit --ignore-vuln
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

DEFAULT_PATH = Path(__file__).with_name("exceptions.json")
REQUIRED = ("id", "tool", "finding", "package", "version", "scope", "approver", "reason", "owner", "expires")


def load(path: Path) -> list[dict[str, str]]:
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    if document.get("schema_version") != 1:
        raise ValueError("schema_version phải là 1")
    items = document.get("exceptions")
    if not isinstance(items, list):
        raise ValueError("exceptions phải là danh sách")
    return items


def validate(items: list[dict[str, str]], *, today: date) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_keys: set[tuple[str, str, str, str]] = set()
    for index, item in enumerate(items, start=1):
        label = item.get("id") or f"#{index}"
        for field in REQUIRED:
            if not str(item.get(field, "")).strip():
                errors.append(f"{label}: thiếu {field}")
        if item.get("id") in seen_ids:
            errors.append(f"{label}: id trùng")
        seen_ids.add(str(item.get("id")))
        key = (str(item.get("tool")), str(item.get("finding")), str(item.get("package")), str(item.get("version")))
        if key in seen_keys:
            errors.append(f"{label}: ngoại lệ trùng {key}")
        seen_keys.add(key)
        if len(str(item.get("reason", "")).strip()) < 10:
            errors.append(f"{label}: lý do quá ngắn (cần >= 10 ký tự)")
        expires = str(item.get("expires", ""))
        try:
            expiry = date.fromisoformat(expires)
        except ValueError:
            errors.append(f"{label}: expires phải là YYYY-MM-DD")
            continue
        if expiry < today:
            errors.append(f"{label}: ngoại lệ đã hết hạn ngày {expires} - gỡ hoặc trình duyệt lại")
    return errors


def ignore_args(items: list[dict[str, str]], *, today: date) -> list[str]:
    args: list[str] = []
    for item in items:
        if item.get("tool") != "pip-audit":
            continue
        if date.fromisoformat(str(item["expires"])) < today:
            continue
        args.extend(["--ignore-vuln", str(item["finding"])])
    return args


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kiểm ngoại lệ bảo mật.")
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--print-ignore-args", action="store_true")
    args = parser.parse_args(argv)
    try:
        items = load(args.path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Không đọc được {args.path}: {exc}", file=sys.stderr)
        return 1
    errors = validate(items, today=date.today())
    if errors:
        for error in errors:
            print(f"LỖI ngoại lệ: {error}", file=sys.stderr)
        return 1
    if args.print_ignore_args:
        print(" ".join(ignore_args(items, today=date.today())))
        return 0
    print(f"Ngoại lệ bảo mật hợp lệ: {len(items)} mục, không mục nào hết hạn.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
