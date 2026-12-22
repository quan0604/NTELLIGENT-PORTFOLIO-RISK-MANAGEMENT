"""Cổng đánh giá kết quả dependency scan theo ngoại lệ đã duyệt (SEC-02, fail-closed).

    uv export --locked --all-groups --no-emit-project --no-hashes --format requirements-txt -o req.txt
    uvx --from pip-audit==2.9.0 pip-audit -r req.txt --no-deps --disable-pip --strict --format json --output pip-audit.json
    python security/audit_gate.py --tool pip-audit --input pip-audit.json --tool-exit "$code" \
        --require-package fastapi --require-package sqlalchemy --require-package uvicorn --require-package psycopg

    npm audit --json > npm-audit.json
    python security/audit_gate.py --tool npm-audit --input npm-audit.json --tool-exit "$code"

Mọi báo cáo rỗng, `{}` thiếu schema, lỗi JSON, lỗi công cụ hoặc phát hiện chưa được duyệt đều làm lệnh thoát 1.
Chỉ ngoại lệ còn hạn, khớp đúng tool + package + mã finding (+ version nếu khác "*") mới bỏ qua.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

from check_exceptions import DEFAULT_PATH, load, validate


def _normalize_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def validate_and_extract(
    tool: str,
    document: object,
    *,
    tool_exit: int | None = None,
    require_packages: list[str] | None = None,
) -> tuple[list[dict[str, str]], list[str]]:
    if not isinstance(document, dict) or not document:
        raise ValueError("báo cáo scan rỗng hoặc không phải JSON object")

    result: list[dict[str, str]] = []
    scanned_packages: list[str] = []

    if tool == "pip-audit":
        if tool_exit is not None and tool_exit not in (0, 1):
            raise ValueError(f"pip-audit thoát mã lỗi công cụ {tool_exit}")
        deps = document.get("dependencies")
        if not isinstance(deps, list) or not deps:
            raise ValueError("báo cáo pip-audit thiếu trường 'dependencies' hoặc danh sách rỗng")
        for idx, dependency in enumerate(deps):
            if not isinstance(dependency, dict):
                raise ValueError(f"dependencies[{idx}] không phải object")
            skip_reason = dependency.get("skip_reason")
            if skip_reason:
                raise ValueError(f"gói {dependency.get('name', idx)} bị bỏ qua khi quét: {skip_reason}")
            name = dependency.get("name")
            version = dependency.get("version")
            vulns = dependency.get("vulns")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"dependencies[{idx}] thiếu 'name'")
            if not isinstance(version, str) or not version.strip():
                raise ValueError(f"dependencies[{idx}] ({name}) thiếu 'version'")
            if not isinstance(vulns, list):
                raise ValueError(f"dependencies[{idx}] ({name}) thiếu danh sách 'vulns'")
            scanned_packages.append(name.strip())
            for v_idx, vuln in enumerate(vulns):
                if not isinstance(vuln, dict) or not isinstance(vuln.get("id"), str) or not vuln["id"].strip():
                    raise ValueError(f"dependencies[{idx}].vulns[{v_idx}] ({name}) sai định dạng")
                result.append(
                    {
                        "package": name.strip(),
                        "version": version.strip(),
                        "finding": vuln["id"].strip(),
                        "severity": "unknown",
                    }
                )
        if tool_exit == 0 and result:
            raise ValueError("mâu thuẫn: pip-audit exit 0 nhưng báo cáo có lỗ hổng")
        if tool_exit == 1 and not result:
            raise ValueError("pip-audit exit 1 nhưng báo cáo không có lỗ hổng (lỗi công cụ)")
        if require_packages:
            scanned_norm = {_normalize_pkg(pkg) for pkg in scanned_packages}
            missing = [pkg for pkg in require_packages if _normalize_pkg(pkg) not in scanned_norm]
            if missing:
                raise ValueError(f"danh sách quét thiếu gói bắt buộc: {', '.join(missing)}")

    elif tool == "npm-audit":
        if "error" in document:
            raise ValueError(f"npm audit báo lỗi công cụ: {document.get('error')}")
        report_ver = document.get("auditReportVersion")
        if not isinstance(report_ver, int) or isinstance(report_ver, bool) or report_ver < 2:
            raise ValueError("báo cáo npm-audit thiếu hoặc sai 'auditReportVersion' (>= 2)")
        vulns_map = document.get("vulnerabilities")
        if not isinstance(vulns_map, dict):
            raise ValueError("báo cáo npm-audit thiếu object 'vulnerabilities'")
        metadata = document.get("metadata")
        if not isinstance(metadata, dict):
            raise ValueError("báo cáo npm-audit thiếu object 'metadata'")
        meta_vulns = metadata.get("vulnerabilities")
        meta_deps = metadata.get("dependencies")
        if not isinstance(meta_vulns, dict) or not isinstance(meta_deps, dict):
            raise ValueError("báo cáo npm-audit thiếu 'metadata.vulnerabilities' hoặc 'metadata.dependencies'")
        total_deps = meta_deps.get("total")
        if not isinstance(total_deps, int) or isinstance(total_deps, bool) or total_deps <= 0:
            raise ValueError("báo cáo npm-audit có 'metadata.dependencies.total' <= 0 hoặc không hợp lệ")
        total_meta_vulns = 0
        for key, count in meta_vulns.items():
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise ValueError(f"metadata.vulnerabilities.{key} không hợp lệ")
            total_meta_vulns += count
        if tool_exit is not None:
            if tool_exit < 0:
                raise ValueError(f"npm audit thoát mã âm {tool_exit}")
            if tool_exit == 0 and total_meta_vulns > 0:
                raise ValueError("mâu thuẫn: npm audit exit 0 nhưng metadata báo có lỗ hổng")
            if tool_exit != 0 and total_meta_vulns == 0:
                raise ValueError(f"npm audit thoát mã {tool_exit} nhưng không có lỗ hổng trong metadata (lỗi công cụ)")

        for package, entry in vulns_map.items():
            if not isinstance(entry, dict) or not isinstance(entry.get("severity"), str):
                raise ValueError(f"vulnerabilities[{package}] sai định dạng")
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
        if require_packages:
            raise ValueError("--require-package chỉ hỗ trợ cho pip-audit")
        scanned_packages = [f"total:{total_deps}"]
    else:
        raise ValueError(f"tool không hỗ trợ: {tool}")

    return result, scanned_packages


def findings(tool: str, document: dict) -> list[dict[str, str]]:
    items, _ = validate_and_extract(tool, document)
    return items


def allowed(item: dict[str, str], exceptions: list[dict[str, str]], *, today: date) -> bool:
    for exception in exceptions:
        if exception.get("tool") != item["tool"]:
            continue
        if _normalize_pkg(str(exception.get("package", ""))) != _normalize_pkg(item["package"]):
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
    parser.add_argument("--tool-exit", type=int, default=None)
    parser.add_argument("--require-package", action="append", default=[])
    args = parser.parse_args(argv)

    today = date.today()
    try:
        exceptions = load(args.exceptions)
        errors = validate(exceptions, today=today)
        if errors:
            for error in errors:
                print(f"LỖI ngoại lệ: {error}", file=sys.stderr)
            return 1
        raw_text = args.input.read_text(encoding="utf-8-sig")
        if not raw_text.strip():
            raise ValueError("tệp báo cáo rỗng")
        document = json.loads(raw_text)
        items, scanned = validate_and_extract(
            args.tool,
            document,
            tool_exit=args.tool_exit,
            require_packages=args.require_package,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"LỖI cổng {args.tool}: {exc}", file=sys.stderr)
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
    scope_desc = f"{len(scanned)} gói" if args.tool == "pip-audit" else scanned[0]
    print(f"Đạt ({scope_desc}): {len(items)} phát hiện, {accepted} được miễn theo ngoại lệ, 0 bị chặn.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
