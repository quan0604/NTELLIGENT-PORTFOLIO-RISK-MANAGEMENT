"""SEC-02: triage phát hiện gitleaks mà không in giá trị.

So khớp giá trị nghi vấn với biến môi trường của container đang chạy và các tệp env cục bộ,
chỉ báo boolean/tên biến/tên container. Không in giá trị.

    python security/exposure_triage.py --report docs/security/bang-chung/gitleaks-findings-scoped.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

PROVIDER_PREFIXES = ("sk-", "sk_live", "sk_test", "AKIA", "ghp_", "gho_", "xox", "eyJ", "stub-", "pk_")


def container_env() -> dict[str, list[tuple[str, str]]]:
    ids = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True, check=False).stdout.split()
    result: dict[str, list[tuple[str, str]]] = {}
    for cid in ids:
        name = subprocess.run(
            ["docker", "inspect", cid, "--format", "{{.Name}}"], capture_output=True, text=True, check=False
        ).stdout.strip().lstrip("/")
        raw = subprocess.run(
            ["docker", "inspect", cid, "--format", "{{range .Config.Env}}{{println .}}{{end}}"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        pairs = []
        for line in raw.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                pairs.append((key, value))
        result[name] = pairs
    return result


def env_file_values(root: Path) -> dict[str, list[tuple[str, str]]]:
    result: dict[str, list[tuple[str, str]]] = {}
    for path in root.rglob(".env*"):
        if any(part in {".venv", "node_modules", "dist", ".git"} for part in path.parts):
            continue
        if path.name.endswith(".example"):
            continue
        pairs = []
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                pairs.append((key.strip(), value.strip().strip('"').strip("'")))
        except OSError:
            continue
        if pairs:
            result[str(path)] = pairs
    return result


def candidate_value(line: str) -> str | None:
    tokens = re.findall(r'"([^"]{8,})"|\'([^\']{8,})\'', line)
    flattened = [left or right for left, right in tokens]
    if flattened:
        return max(flattened, key=len)
    match = re.search(r"[:=]\s*([A-Za-z0-9_./+-]{8,})", line)
    return match.group(1) if match else None


DUMMY_WORDS = ("test", "dummy", "demo", "example", "fake", "stub", "wrong", "sai", "mat-khau", "vidu", "sample")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Triage gitleaks không lộ giá trị.")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--root", default=Path("."), type=Path)
    args = parser.parse_args(argv)

    findings = json.loads(args.report.read_text(encoding="utf-8-sig"))
    containers = container_env()
    env_files = env_file_values(args.root)
    overlaps: dict[str, set[str]] = {}
    signals: list[str] = []
    for index, finding in enumerate(sorted(findings, key=lambda item: (item["File"], int(item["StartLine"]))), start=1):
        path = finding["File"].replace("/repo/", "").replace("\\", "/")
        try:
            line = (args.root / path).read_text(encoding="utf-8", errors="replace").splitlines()[int(finding["StartLine"]) - 1]
        except (OSError, IndexError):
            continue
        value = candidate_value(line)
        if not value or len(value) < 8:
            continue
        hex64 = len(value) == 64 and all(ch in "0123456789abcdefABCDEF" for ch in value)
        prefix = next((p for p in PROVIDER_PREFIXES if value.lower().startswith(p.lower())), "-")
        dummy = any(word in value.lower() for word in DUMMY_WORDS)
        signals.append(
            f"| GL-{index:02d} | `{path}:{finding['StartLine']}` | {'yes' if hex64 else 'no'} | `{prefix}` | "
            f"{'yes' if dummy else 'no'} |"
        )
        names: set[str] = set()
        for container, pairs in containers.items():
            for key, env_value in pairs:
                if value == env_value or (len(value) >= 12 and value in env_value):
                    names.add(f"container:{container}:{key}")
        for env_path, pairs in env_files.items():
            for key, env_value in pairs:
                if value == env_value or (len(value) >= 12 and value in env_value):
                    names.add(f"env:{env_path}:{key}")
        if names:
            overlaps[f"{path}:{finding['StartLine']}"] = names

    print(f"Tổng phát hiện: {len(findings)}")
    print(f"Số mục trùng với env container/tệp env cục bộ: {len(overlaps)}")
    for location, names in sorted(overlaps.items()):
        print(f"- {location}: {', '.join(sorted(names))}")
    print("\nDanh sách container đã đối chiếu: " + ", ".join(sorted(containers)))
    print("Danh sách tệp env đã đối chiếu: " + (", ".join(sorted(env_files)) or "(không có)"))
    if signals:
        print("\n| ID | Vị trí | 64-hex | Tiền tố | Từ khóa giả |")
        print("|---|---|---|---|---|")
        for row in signals:
            print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
