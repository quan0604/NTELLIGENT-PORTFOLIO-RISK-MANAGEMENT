"""Cổng đánh giá kết quả dependency scan theo ngoại lệ đã duyệt (SEC-02).

    pip-audit --format json --output pip-audit.json || true
    python security/audit_gate.py --tool pip-audit --input pip-audit.json

    npm audit --json > npm-audit.json || true
    python security/audit_gate.py --tool npm-audit --input npm-audit.json

Chỉ ngoại lệ còn hạn, khớp đúng tool + package + mã finding (+ version nếu khác "*") mới bỏ qua.
Mọi phát hiện khác làm lệnh thoát 1 liệt kê package/finding để người phụ trách xử lý.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from check_exceptions import DEFAULT_PATH, load, validate


def findings(tool: str, document: dict) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    if tool == "pip-audit":
        for dependency in document.get("dependencies", []):
            for vuln in dependency.get("vulns", []):
                result.append(
                    {
                        "package": str(dependency.get("name", "")),
                        "version": str(dependency.get("version", "")),
                        "finding": str(vuln.get("id", "")),
                        "severity": "unknown",
                    }
                )
    elif tool == "npm-audit":
        for package, entry in (document.get("vulnerabilities") or {}).items():
            if entry.get("severity") not in {"high", "critical"}:
                continue
            ids = []
            for via in entry.get("via", []):
                if isinstance(via, dict):
                    url = str(via.get("url", ""))
                    ids.append(url.rstrip("/").rsplit("/", 1)[-1] if url else str(via.get("title", "")))
            for finding in ids or [f"npm:{package}"]:
                result.append(
                    {
                        "package": str(package),
                        "version": str(entry.get("range", "")),
                        "finding": finding,
                        "severity": str(entry.get("severity", "")),
                    }
                )
    else:
        raise ValueError(f"tool không hỗ trợ: {tool}")
    return result


def allowed(item: dict[str, str], exceptions: list[dict[str, str]], *, today: date) -> bool:
    for exception in exceptions:
        if exception.get("tool") != item["tool"]:
            continue
        if exception.get("package") != item["package"]:
            continue
        if exception.get("finding") != item["finding"]:
            continue
        version = str(exception.get("version", "*"))
        if version not in {"*", item["version"]}:
            continue
        try:
            if date.fromisoformat(str(exception.get("expires", ""))) < today:
                continue
        except ValueError:
            continue
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Cổng dependency scan theo ngoại lệ.")
    parser.add_argument("--tool", required=True, choices=["pip-audit", "npm-audit"])
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--exceptions", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args(argv)

    today = date.today()
    try:
        exceptions = load(args.exceptions)
        errors = validate(exceptions, today=today)
        if errors:
            for error in errors:
                print(f"LỖI ngoại lệ: {error}", file=sys.stderr)
            return 1
        document = json.loads(args.input.read_text(encoding="utf-8-sig"))
        items = findings(args.tool, document)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Không đọc được dữ liệu scan: {exc}", file=sys.stderr)
        return 1

    blocked = [
        item
        for item in items
        if not allowed({**item, "tool": args.tool}, exceptions, today=today)
    ]
    accepted = len(items) - len(blocked)
    if accepted:
        print(f"{accepted} phát hiện nằm trong ngoại lệ còn hạn.")
    if blocked:
        for item in blocked:
            print(
                f"CHẶN {args.tool}: {item['package']} {item['version']} {item['finding']} ({item['severity']})",
                file=sys.stderr,
            )
        print("Thêm ngoại lệ có người duyệt/lý do/người phụ trách/ngày hết hạn hoặc nâng cấp dependency.", file=sys.stderr)
        return 1
    print(f"Đạt: {len(items)} phát hiện, {accepted} được miễn theo ngoại lệ, 0 bị chặn.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
