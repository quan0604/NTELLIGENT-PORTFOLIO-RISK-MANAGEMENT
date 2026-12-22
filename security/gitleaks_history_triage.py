"""SEC-02: phân loại gitleaks trên toàn bộ lịch sử mà KHÔNG in giá trị bí mật.

Đọc báo cáo gitleaks đã chạy với `--redact`, đọc lại dòng tại đúng commit bằng `git show`
trong clone đầy đủ refs, che mọi giá trị (chỉ gán UID), phân loại theo ngữ cảnh và đối chiếu
env container/tệp env hiện tại (chỉ báo tên biến/container, không báo giá trị).

    python security/gitleaks_history_triage.py --report gitleaks-history.json \
        --git-dir <clone> --worktree . --head-ref sec/sec-02-fix2 \
        --out docs/security/bang-chung/gitleaks-history-metadata.md

Không được coi việc giá trị không trùng env hiện tại là bằng chứng giá trị đó an toàn.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROVIDER_PREFIXES = ("sk-", "sk_live", "sk_test", "AKIA", "ghp_", "gho_", "xox", "eyJ", "stub-", "pk_")
DUMMY_WORDS = (
    "test",
    "dummy",
    "demo",
    "example",
    "fake",
    "stub",
    "wrong",
    "sai",
    "mat-khau",
    "password",
    "vidu",
    "sample",
    "placeholder",
    "changeme",
    "change-me",
)


def git_show(repo: str, commit: str, path: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", repo, "show", f"{commit}:{path}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def candidate_value(line: str) -> str | None:
    tokens = re.findall(r'"([^"]{8,})"|\'([^\']{8,})\'|`([^`]{8,})`', line)
    flattened = [left or right or tick for left, right, tick in tokens]
    if flattened:
        return max(flattened, key=len)
    match = re.search(r"[:=]\s*([A-Za-z0-9_./+-]{8,})", line)
    return match.group(1) if match else None


def extract_finding_value(line: str, finding: dict) -> str:
    """Trích giá trị khớp theo mẫu Match đã che (`...REDACTED...`) và StartColumn.

    Tránh lỗi cũ của `candidate_value` khi chọn chuỗi dài nhất trên cùng dòng (có thể lấy nhầm email
    thay vì giá trị mật khẩu). Chỉ fallback về `candidate_value` nếu mẫu Match không khớp dòng gốc.
    """
    match_tpl = str(finding.get("Match", ""))
    sc = int(finding.get("StartColumn") or 1)
    if "REDACTED" in match_tpl and line:
        prefix, suffix = match_tpl.split("REDACTED", 1)
        idx = line.find(prefix, max(0, sc - 2))
        if idx == -1:
            idx = line.find(prefix)
        if idx != -1:
            start = idx + len(prefix)
            if suffix:
                end = line.find(suffix, start)
                if end != -1:
                    return line[start:end]
            else:
                m = re.match(r"[^\s'\"`,;)\]}]+", line[start:])
                if m:
                    return m.group(0)
    return candidate_value(line) or ""


def container_env() -> dict[str, list[tuple[str, str]]]:
    result: dict[str, list[tuple[str, str]]] = {}
    try:
        ids = subprocess.run(
            ["docker", "ps", "-q"], capture_output=True, text=True, check=False, timeout=30
        ).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return result
    for cid in ids:
        name = subprocess.run(
            ["docker", "inspect", cid, "--format", "{{.Name}}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        ).stdout.strip().lstrip("/")
        raw = subprocess.run(
            ["docker", "inspect", cid, "--format", "{{range .Config.Env}}{{println .}}{{end}}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        ).stdout
        pairs = []
        for line in raw.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                pairs.append((key, value))
        result[name] = pairs
    return result


def env_file_values(roots: list[Path]) -> dict[str, list[tuple[str, str]]]:
    result: dict[str, list[tuple[str, str]]] = {}
    for root in roots:
        if not root.exists():
            continue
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


def is_hex(value: str, length: int) -> bool:
    return len(value) == length and all(ch in "0123456789abcdefABCDEF" for ch in value)


def classify(path: str, value: str, entropy: float, *, in_head_at_path: bool) -> str:
    if not value:
        return "KHONG-DOC-DUOC"
    if is_hex(value, 64):
        return "hash-sha256"
    if is_hex(value, 40):
        return "git-commit-ref"
    lowered = value.lower()
    if lowered.startswith("stub-"):
        return "stub-key"
    if any(lowered.startswith(prefix.lower()) for prefix in PROVIDER_PREFIXES):
        return "PREFIX-NHA-CUNG-CAP (CAN XAC MINH/THU HOI)"
    if path == "deploy/qa/e1-e9-api.ps1" and not in_head_at_path:
        return "removed-qa-default-password"
    if "/tests/" in path or path.endswith(".e2e.ts"):
        if not in_head_at_path:
            return "test-fixture-history-only"
        return "test-fixture"
    if path.startswith("docs/tv2/"):
        if not in_head_at_path:
            return "docs-example-history-only"
        return "docs-example"
    if any(word in lowered for word in DUMMY_WORDS):
        return "gia-tri-gia-theo-tu-khoa"
    if entropy >= 3.5:
        return "CAN-XAC-MINH (entropy cao)"
    return "CAN-XEM"


def category(cls: str) -> str:
    if cls == "hash-sha256":
        return "G1 - hash SHA-256"
    if cls == "git-commit-ref":
        return "G1b - tham chieu commit Git"
    if cls.startswith("test-fixture"):
        return "G2 - test fixture"
    if cls.startswith("docs-example"):
        return "G3 - tai lieu vi du"
    if cls == "stub-key":
        return "G4 - stub T18"
    if cls == "removed-qa-default-password":
        return "G5 - mat khau mac dinh QA da xoa khoi cay hien tai (van trong lich su)"
    return "CAN-CHU-DU-AN-XEM"


def refs_summary(repo: str) -> tuple[dict[str, int], int, dict[str, str]]:
    refs = subprocess.run(
        ["git", "-C", repo, "for-each-ref", "--format=%(refname)"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout.splitlines()
    counts: dict[str, int] = Counter()
    for ref in refs:
        if ref.startswith("refs/remotes/origin/"):
            counts["refs/remotes/origin"] += 1
        elif ref.startswith("refs/heads/"):
            counts["refs/heads"] += 1
        elif ref.startswith("refs/tags/"):
            counts["refs/tags"] += 1
        else:
            counts["khac"] += 1
    commits = subprocess.run(
        ["git", "-C", repo, "rev-list", "--all", "--count"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout.strip()
    head_refs: dict[str, str] = {}
    for line in subprocess.run(
        ["git", "-C", repo, "for-each-ref", "--format=%(refname) %(objectname)"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout.splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2 and parts[0].startswith("refs/heads/"):
            head_refs[parts[0]] = parts[1]
    return dict(counts), int(commits or 0), head_refs


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Triage lịch sử gitleaks (đã che).")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--git-dir", required=True)
    parser.add_argument("--worktree", default=Path("."), type=Path)
    parser.add_argument("--head-ref", default="HEAD")
    parser.add_argument("--env-root", action="append", type=Path, default=[])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    findings = json.loads(args.report.read_text(encoding="utf-8-sig"))
    containers = container_env()
    env_files = env_file_values([args.worktree, *args.env_root])
    ref_counts, _commit_count, _head_refs = refs_summary(args.git_dir)
    head_sha = subprocess.run(
        ["git", "-C", args.git_dir, "rev-parse", args.head_ref],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()

    value_ids: dict[str, str] = {}
    value_stats: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "paths": set(), "commits": set(), "class": "", "in_head": False}
    )
    rows = []
    ordered = sorted(
        findings,
        key=lambda item: (
            item.get("Date", ""),
            item["File"],
            int(item["StartLine"]),
            item.get("RuleID", ""),
        ),
    )
    for index, finding in enumerate(ordered, start=1):
        path = finding["File"].replace("/repo/", "").lstrip("/").replace("\\", "/")
        text = git_show(args.git_dir, finding["Commit"], path)
        line = ""
        if text:
            lines = text.splitlines()
            if 0 < int(finding["StartLine"]) <= len(lines):
                line = lines[int(finding["StartLine"]) - 1]
        value = extract_finding_value(line, finding)
        if value and value not in value_ids:
            value_ids[value] = f"U-{len(value_ids) + 1:03d}"
        uid = value_ids.get(value, "-")
        entropy = float(finding.get("Entropy", 0) or 0)
        head_text = git_show(args.git_dir, head_sha, path) if head_sha else None
        in_head = bool(value and head_text is not None and value in head_text)
        cls = classify(path, value, entropy, in_head_at_path=in_head)
        if value:
            stats = value_stats[value]
            stats["count"] += 1
            stats["paths"].add(path)
            stats["commits"].add(finding["Commit"][:12])
            stats["class"] = cls
            stats["in_head"] = stats["in_head"] or in_head
        rows.append(
            {
                "id": f"GH-{index:03d}",
                "uid": uid,
                "commit": finding["Commit"][:12],
                "path": path,
                "line": int(finding["StartLine"]),
                "rule": finding["RuleID"],
                "match": str(finding.get("Match", "")).replace("|", "\\|").replace("`", "'"),
                "entropy": round(entropy, 2),
                "class": cls,
                "category": category(cls),
                "still": "yes" if in_head else "no",
            }
        )

    overlaps: dict[str, list[str]] = {}
    for value, uid in value_ids.items():
        names: list[str] = []
        if value:
            for container, pairs in containers.items():
                for key, env_value in pairs:
                    if value == env_value or (len(value) >= 12 and value in env_value):
                        names.append(f"container:{container}:{key}")
            for env_path, pairs in env_files.items():
                for key, env_value in pairs:
                    if value == env_value or (len(value) >= 12 and value in env_value):
                        names.append(f"env:{Path(env_path).name}:{key}")
        if names:
            overlaps[uid] = sorted(set(names))

    class_counts = Counter(row["class"] for row in rows)
    category_counts = Counter(row["category"] for row in rows)
    unique_categories: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        if row["uid"] != "-":
            unique_categories[row["category"]].add(row["uid"])
    shared_uids = sorted(
        uid
        for uid in set(value_ids.values())
        if sum(1 for cats in unique_categories.values() if uid in cats) > 1
    )
    lines = [
        "# Gitleaks lịch sử - metadata đã che",
        "",
        f"- Báo cáo nguồn: `{args.report.name}` (gitleaks v8.28.0, `--log-opts=\"--all\"`, `--redact`, `--exit-code 1`).",
        "- Phạm vi quét: tập ref thực tế hiện có trong repo/clone tại thời điểm quét (`--all`); **không** coi là kết quả CI chính thức nếu chưa có CI run tương ứng.",
        f"- Tham chiếu quét: tổng {sum(ref_counts.values())} refs ("
        + ", ".join(f"{name}: {count}" for name, count in sorted(ref_counts.items()))
        + ").",
        f"- Tổng phát hiện: {len(rows)}; giá trị duy nhất (theo mẫu Match + StartColumn): {len(value_ids)}.",
        f"- Trùng env container/tệp env hiện tại: {len(overlaps)} giá trị.",
        f"- Container đối chiếu: {len(containers)}; tệp env: {len(env_files)}.",
        "- Không có giá trị bí mật nào trong tệp này. Cột Match lấy nguyên từ báo cáo đã `--redact`.",
        "- Không trùng env hiện tại **không** phải bằng chứng giá trị an toàn; mọi mục vẫn chờ chủ dự án duyệt.",
        "",
        "## Theo lớp (số phát hiện / số giá trị duy nhất)",
        "",
        "| Lớp | Phát hiện | Giá trị duy nhất |",
        "|---|---|---|",
    ]
    for name, count in sorted(class_counts.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {name} | {count} | {len({r['uid'] for r in rows if r['class'] == name and r['uid'] != '-'})} |")
    lines += [
        "",
        "## Theo nhóm đề xuất (số phát hiện / số giá trị duy nhất)",
        "",
        "| Nhóm | Phát hiện | Giá trị duy nhất |",
        "|---|---|---|",
    ]
    for name, count in sorted(category_counts.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {name} | {count} | {len(unique_categories.get(name, set()))} |")
    if shared_uids:
        lines += [
            "",
            f"_Lưu ý: {len(shared_uids)} giá trị dùng chung giữa nhiều nhóm ({', '.join(shared_uids)}), "
            f"nên tổng cột \"Giá trị duy nhất\" theo nhóm lớn hơn tổng giá trị duy nhất toàn báo cáo ({len(value_ids)})._",
        ]
    lines += [
        "",
        "## Từng phát hiện (đã che)",
        "",
        "| ID | UID | Commit | Tệp: dòng | Rule | Match (đã che) | Entropy | Lớp | Còn trong HEAD |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} | {row['uid']} | `{row['commit']}` | `{row['path']}:{row['line']}` | {row['rule']} | "
            f"`{row['match']}` | {row['entropy']} | {row['class']} | {row['still']} |"
        )
    if overlaps:
        lines += ["", "## Giá trị trùng env hiện tại (chỉ tên biến/container)", ""]
        for uid, names in sorted(overlaps.items()):
            lines.append(f"- {uid}: {', '.join(names)}")
    lines += [
        "",
        "## Giá trị duy nhất (không in giá trị)",
        "",
        "| UID | Số lần | Lớp | Nhóm | Dài | 64-hex | Tiền tố | Từ khóa giả | Còn trong HEAD | Trùng env | Tệp (tối đa 5) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for value, uid in sorted(value_ids.items(), key=lambda item: item[1]):
        stats = value_stats[value]
        hex64 = is_hex(value, 64)
        prefixes = [name for name in PROVIDER_PREFIXES if value.lower().startswith(name.lower())]
        dummy = any(word in value.lower() for word in DUMMY_WORDS)
        paths = sorted(stats["paths"])
        shown = ", ".join(f"`{item}`" for item in paths[:5]) + (f" (+{len(paths) - 5})" if len(paths) > 5 else "")
        lines.append(
            f"| {uid} | {stats['count']} | {stats['class']} | {category(stats['class'])} | {len(value)} | "
            f"{'yes' if hex64 else 'no'} | {', '.join(prefixes) or '-'} | {'yes' if dummy else 'no'} | "
            f"{'yes' if stats['in_head'] else 'no'} | {'yes' if uid in overlaps else 'no'} | {shown} |"
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Đã ghi {len(rows)} phát hiện ({len(value_ids)} giá trị duy nhất) vào {args.out}.")
    print(f"Trùng env hiện tại: {len(overlaps)} giá trị. Lớp: {dict(class_counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
