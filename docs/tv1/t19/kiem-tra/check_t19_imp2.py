"""Rà bộ hồ sơ T19 sau khi điền bằng chứng G4/T18/T21 (T19-IMP-2).

Kiểm: liên kết tương đối, khối Mermaid, không còn nhãn chờ, số liệu bắt buộc,
bảng Markdown và ảnh được dẫn có tồn tại.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DOCS = ROOT / "docs/tv1/t19"
FILES = [
    DOCS / "srs-va-so-do.md",
    DOCS / "phu-luc-so-do-ky-thuat.md",
    DOCS / "khung-bao-cao-va-slide.md",
    DOCS / "kich-ban-bao-ve.md",
]
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)]+)\)")
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
FENCE = re.compile(r"^```", re.MULTILINE)
REQUIRED_NUMBERS = {
    "1.018,00": "NAV Dashboard 19/10",
    "+1,80%": "TWR Dashboard 19/10",
    "51,08%": "AAPL 19/10",
    "48,92%": "tiền mặt 19/10",
    "1.003,00": "NAV 15/10",
    "0,30%": "TWR 15/10",
    "50,35%": "AAPL 15/10",
    "49,65%": "tiền mặt 15/10",
    "104/104": "T18 IMP",
    "219/219": "QA S2 engine/API",
    "63/63": "QA S2 ô UI",
    "11/11": "QA S3 engine/API",
    "18/18": "QA S3 ô UI",
    "7,158995": "QĐ-9 IMP engine",
    "18,586347": "QĐ-9 IMP HTTP",
    "6,346352": "QĐ-9 QA engine",
    "17,319476": "QĐ-9 QA HTTP",
    "f73f1aef": "SHA-256 G4",
}

errors: list[str] = []
notes: list[str] = []


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def check_links(path: Path, text: str) -> None:
    for pattern in (LINK, IMAGE):
        for match in pattern.finditer(text):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            line = text[: match.start()].count("\n") + 1
            if not resolved.exists():
                errors.append(f"{rel(path)}:{line}: liên kết/ảnh hỏng -> {target}")
            elif pattern is IMAGE:
                notes.append(f"ảnh {target}")


def check_pending(path: Path, text: str) -> None:
    for index, line in enumerate(text.splitlines(), start=1):
        if "<chờ" in line or "[CHỜ" in line:
            errors.append(f"{rel(path)}:{index}: còn nhãn chờ -> {line.strip()[:80]}")


def check_mermaid(path: Path, text: str) -> None:
    if len(FENCE.findall(text)) % 2 != 0:
        errors.append(f"{rel(path)}: hàng rào ``` lẻ")
        return
    for block in re.findall(r"```mermaid\n(.*?)```", text, re.DOTALL):
        first = block.strip().splitlines()[0].strip()
        if first.split()[0] not in {"flowchart", "sequenceDiagram", "classDiagram", "erDiagram"}:
            errors.append(f"{rel(path)}: khối Mermaid lạ -> {first!r}")
        if first.startswith(("sequenceDiagram",)):
            opens = len(re.findall(r"^\s*(?:alt|opt|loop|par|critical|break|rect)\b", block, re.M))
            ends = len(re.findall(r"^\s*end\s*$", block, re.M))
            if opens != ends:
                errors.append(f"{rel(path)}: sequenceDiagram mở {opens} nhưng end {ends}")
        if first.startswith("flowchart"):
            if block.count('"') % 2 != 0:
                errors.append(f"{rel(path)}: flowchart có số dấu nháy kép lẻ")


def check_tables(path: Path, text: str) -> None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("|"):
            continue
        previous = lines[index - 1] if index > 0 else ""
        if previous.startswith("|") and "---" not in line:
            if line.count("|") != previous.count("|"):
                errors.append(f"{rel(path)}:{index + 1}: số cột bảng lệch")
                break


def main() -> int:
    joined = ""
    for path in FILES:
        if not path.exists():
            errors.append(f"thiếu tệp {rel(path)}")
            continue
        text = path.read_text(encoding="utf-8")
        joined += text
        check_links(path, text)
        check_pending(path, text)
        check_mermaid(path, text)
        check_tables(path, text)

    for number, label in REQUIRED_NUMBERS.items():
        if number not in joined:
            errors.append(f"thiếu số liệu bắt buộc: {number} ({label})")

    manifest = ROOT / "docs/tv1/hinh-anh"
    # Danh sách ảnh được duyệt = mọi ảnh mà bốn tài liệu T19 dẫn tới.
    approved: dict[str, list[str]] = {}
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        for match in IMAGE.finditer(text):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://")):
                continue
            name = Path(target.split("#", 1)[0]).name
            approved.setdefault(name, []).append(rel(path))

    if not approved:
        errors.append("không tìm thấy ảnh nào được dẫn trong bốn tài liệu T19")
    missing = sorted(n for n in approved if not (manifest / n).exists())
    for name in missing:
        errors.append(f"thiếu tệp ảnh được dẫn: docs/tv1/hinh-anh/{name} (dẫn từ {', '.join(approved[name])})")
    broken = sorted(n for n in approved if (manifest / n).exists() and (
        (manifest / n).stat().st_size == 0 or (manifest / n).read_bytes()[:4] != b"\x89PNG"))
    for name in broken:
        errors.append(f"tệp ảnh hỏng hoặc không phải PNG: {name}")
    unused = sorted(p.name for p in manifest.glob("g4-*.png") if p.name not in approved)
    if unused:
        notes.append("ảnh G4 giữ để truy vết, không dẫn trong tài liệu: " + ", ".join(unused))

    # Hai mốc T21 phải có trong cả bốn tài liệu (đồng bộ Markdown).
    t21_source = "326265dac9c0e3f7a8587090cb8570a950cbce6c"
    t21_qa = "c53b20fda39c3604eff403772ff39a0bacc26f8b"
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        for label, sha in (("T21 nguồn", t21_source), ("T21-QAC-1 PASS", t21_qa)):
            if sha not in text:
                errors.append(f"{rel(path)}: thiếu mốc {label} {sha[:12]}…")

    print(f"Tệp: {len(FILES)} · ảnh được dẫn: {len(approved)} · liên kết tương đối: {len(notes)}")
    if errors:
        print(f"\nLỖI ({len(errors)}):")
        for error in errors:
            print("  -", error)
        return 1
    print("\nKhông lỗi: liên kết/ảnh tồn tại, không còn nhãn chờ, Mermaid và bảng hợp lệ, đủ số liệu bắt buộc.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
