"""SEC-02: phân loại từng phát hiện gitleaks mà KHÔNG in giá trị bí mật.

Chỉ dùng các trường đã có trong báo cáo gitleaks (Match đã được gitleaks che bằng --redact),
đường dẫn, dòng, rule và entropy. Không đọc/in nội dung giá trị.

    python security/gitleaks_metadata.py --report docs/security/bang-chung/gitleaks-findings-scoped.json --out docs/security/bang-chung/gitleaks-metadata.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def proposed_class(path: str, match: str, entropy: float) -> str:
    lowered = match.lower()
    if "sha256" in lowered:
        return "hash-SHA-256 (không phải bí mật; chờ xác nhận)"
    if "/tests/" in path or path.endswith(".e2e.ts"):
        return "test-fixture (giá trị thử; đề xuất allowlist theo tệp)"
    if path.startswith("docs/"):
        return "tài-liệu-ví-dụ (đề xuất allowlist theo tệp)"
    if "twelve_data_api_key" in lowered:
        return "stub-key trong compose thử (cần chủ dự án xác nhận)"
    if entropy >= 3.5:
        return "CẦN-CHỦ-DỰ-ÁN-XEM"
    return "CẦN-XEM"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Phân loại gitleaks không lộ giá trị.")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    findings = json.loads(args.report.read_text(encoding="utf-8-sig"))
    rows = []
    for index, finding in enumerate(sorted(findings, key=lambda item: (item["File"], int(item["StartLine"]))), start=1):
        path = finding["File"].replace("/repo/", "").replace("\\", "/")
        match = str(finding.get("Match", "")).strip().replace("|", "\\|")
        entropy = float(finding.get("Entropy", 0) or 0)
        rows.append(
            {
                "id": f"GL-{index:02d}",
                "file": path,
                "line": int(finding["StartLine"]),
                "rule": finding["RuleID"],
                "match": match,
                "entropy": round(entropy, 2),
                "class": proposed_class(path, match, entropy),
            }
        )

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["class"]] = counts.get(row["class"], 0) + 1

    lines = [
        "# Phân loại phát hiện gitleaks (giá trị đã che)",
        "",
        f"Tổng: {len(rows)} mục. Nguồn: `gitleaks-findings-scoped.json`. Không có giá trị bí mật nào trong tệp này;",
        "cột Match lấy nguyên từ báo cáo gitleaks đã chạy với `--redact`.",
        "",
        "## Tổng hợp",
        "",
        "| Lớp đề xuất | Số mục |",
        "|---|---|",
    ]
    for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {name} | {count} |")
    lines += [
        "",
        "## Từng mục",
        "",
        "| ID | Tệp: dòng | Rule | Match (đã che) | Entropy | Lớp đề xuất |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} | `{row['file']}:{row['line']}` | {row['rule']} | `{row['match']}` | {row['entropy']} | {row['class']} |"
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Đã ghi {len(rows)} mục vào {args.out} (không đọc/in giá trị).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
